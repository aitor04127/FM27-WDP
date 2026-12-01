"""Conservative annual PREVIEW reservations, not an applied-evaluation ledger.
No FM writes, native lineage assertion, or final season closure.
"""
import collections, sqlite3, datetime as dt
from registro import ancestors, date_valid, hex_valid
from cierre_competiciones import classify_preview
from registro_previa import canonical, digest

SCHEMA='''CREATE TABLE IF NOT EXISTS annual_preview (
 career TEXT NOT NULL, season_start INTEGER NOT NULL, uid INTEGER NOT NULL,
 birth INTEGER NOT NULL, checkpoint TEXT NOT NULL, competition INTEGER NOT NULL,
 decision TEXT NOT NULL, PRIMARY KEY(career,season_start,uid,birth));'''

def open_ledger(path):
 c=sqlite3.connect(path,timeout=20);c.row_factory=sqlite3.Row;c.execute(SCHEMA);return c

def history_year(s):
 # Existing history uses 2026/27 or 2026/2027. Single-year calendar supported.
 p=s.split('/');y=int(p[0]);
 if len(p)>2 or not 1900<=y<=9998 or (len(p)==2 and p[1] not in (str(y+1),f'{(y+1)%100:02d}')):raise ValueError('Temporada historica ambigua')
 return y

def reserve(reg,ledger,state,payload):
 if state.get('status') not in ('PREVIEW_READY','PREVIEW_CACHED') or state.get('write_authorized') is not False:raise ValueError('Previa no valida')
 h=hex_valid(state['checkpoint']);chain=ancestors(reg,h);ck=chain[0];cid=ck['career'];ids={r['sha'] for r in chain}
 if cid!=state['career'] or ck['date']!=state['date'] or ck['count']!=state['players'] or any(r['career']!=cid for r in chain):raise ValueError('Cadena incompatible')
 if not reg.execute('SELECT enabled FROM career WHERE id=?',(cid,)).fetchone()[0]:raise ValueError('Carrera desactivada')
 r,p,cal=payload['report'],payload['proposal'],payload['calendar']
 if r['checkpoint']!=h or r['baseline']!=state['baseline'] or r['baseline'] not in ids or int(r['end'].replace('-',''))!=ck['date'] or r['players']!=ck['count']:raise ValueError('Previa de otro estado')
 if any(x.get('season_closure_verified') is not False or x.get('write_authorized') is not False for x in (r,cal)):raise ValueError('Previa no segura')
 result=classify_preview(cal,r,p);data={}
 for x in payload['data']['rows']:
  if x['uid'] in data:raise ValueError('UID duplicado')
  data[x['uid']]=x
 history=collections.defaultdict(list)
 for x in reg.execute('SELECT h.* FROM history h JOIN checkpoint c ON c.sha=h.checkpoint WHERE c.career=?',(cid,)):
  history[(history_year(x['season']),x['uid'],x['birth'])].append(x['checkpoint'])
 rows=[];seen=set();counts=collections.Counter();fields=0
 # Only calendar-crosschecked records may reserve a preview. No reservation on insufficient evidence.
 with ledger:
  ledger.execute('BEGIN IMMEDIATE')
  for x in result['rows']:
   u=x['uid']; y=x['season_start']; d=data[u]; birth=date_valid(int(d['birth'].replace('-','')))
   if type(y) is not int or not 1900<=y<=ck['date']//10000 or type(u) is not int or u<=0 or type(x['competition']) is not int:raise ValueError('Identidad anual invalida')
   key=(y,u,birth)
   if key in seen:raise ValueError('Evaluacion anual duplicada en propuesta')
   seen.add(key)
   if key in history: status='HISTORY_ON_CHAIN' if any(a in ids for a in history[key]) else 'HISTORY_ON_OTHER_BRANCH'
   elif x['evidence']!='ROUND_ROBIN_CROSSCHECKED_UNVERIFIED':status='WAITING_CALENDAR'
   else:
    old=ledger.execute('SELECT * FROM annual_preview WHERE career=? AND season_start=? AND uid=? AND birth=?',(cid,*key)).fetchone()
    decision=canonical(dict(competition=x['competition'],delta_ca=x['delta_ca'],delta_pa=x['delta_pa'],ca=d['ca'],pa=d['pa']))
    if old is None:
     ledger.execute('INSERT INTO annual_preview VALUES(?,?,?,?,?,?,?)',(cid,*key,h,x['competition'],decision));status='NEW_PREVIEW_RESERVATION';fields+=int(x['delta_ca']!=0)+int(x['delta_pa']!=0)
    elif old['checkpoint'] not in ids:status='OTHER_BRANCH_REVIEW'
    elif old['checkpoint']==h and old['decision']==decision:status='SAME_PREVIEW'
    else:status='EXISTING_ANNUAL_PREVIEW_REVIEW'
   counts[status]+=1;rows.append(dict(uid=u,birth=birth,season_start=y,status=status))
 return dict(status='ANNUAL_PREVIEW_ONLY',checkpoint=h,career=cid,date=ck['date'],evaluated=len(rows),counts=dict(counts),new_proposed_fields=fields,write_authorized=False,season_closure_verified=False,native_save_identity_verified=False)
