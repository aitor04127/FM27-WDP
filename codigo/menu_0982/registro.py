"""0.9.28 offline career/checkpoint registry. No game memory writes or UI authorization."""
import argparse, datetime as dt, hashlib, json, sqlite3, uuid
from pathlib import Path
from verificar_partida import identity_digest, BUILD
ROOT=Path(__file__).resolve().parent
DB=ROOT/'carreras.sqlite3'
SCHEMA='''
PRAGMA foreign_keys=ON;
CREATE TABLE career(id TEXT PRIMARY KEY, label TEXT NOT NULL, enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN(0,1)));
CREATE TABLE checkpoint(sha TEXT PRIMARY KEY, career TEXT NOT NULL REFERENCES career(id), parent TEXT REFERENCES checkpoint(sha), date INTEGER NOT NULL, build TEXT NOT NULL, name TEXT NOT NULL, provenance TEXT NOT NULL, population TEXT NOT NULL, count INTEGER NOT NULL CHECK(count>0), UNIQUE(sha,career));
CREATE INDEX state_lookup ON checkpoint(population,date,build);
CREATE TABLE history(checkpoint TEXT NOT NULL REFERENCES checkpoint(sha),season TEXT NOT NULL,uid INTEGER NOT NULL,birth INTEGER NOT NULL,name TEXT NOT NULL,ca_before INTEGER NOT NULL,pa_before INTEGER NOT NULL,ca_after INTEGER NOT NULL,pa_after INTEGER NOT NULL,delta_ca INTEGER NOT NULL CHECK(delta_ca BETWEEN -3 AND 3),delta_pa INTEGER NOT NULL CHECK(delta_pa BETWEEN -5 AND 20),evidence TEXT NOT NULL,PRIMARY KEY(checkpoint,season,uid),CHECK(ca_after-ca_before=delta_ca),CHECK(pa_after-pa_before=delta_pa),CHECK(ca_before BETWEEN 1 AND 200 AND ca_after BETWEEN 1 AND 200 AND pa_before BETWEEN ca_before AND 200 AND pa_after BETWEEN ca_after AND 200));
CREATE TABLE preview(checkpoint TEXT NOT NULL REFERENCES checkpoint(sha),season TEXT NOT NULL,motor TEXT NOT NULL,input_sha TEXT NOT NULL,result_sha TEXT NOT NULL,result_json TEXT NOT NULL,PRIMARY KEY(checkpoint,season,motor));
CREATE TABLE observed_file(path TEXT PRIMARY KEY,sha TEXT NOT NULL,size INTEGER NOT NULL,mtime INTEGER NOT NULL);
'''
def connect(path=DB):
 c=sqlite3.connect(path);c.row_factory=sqlite3.Row;c.execute('PRAGMA foreign_keys=ON');return c

def create(path):
 if path.exists():raise ValueError('Database already exists')
 c=connect(path);c.executescript(SCHEMA);return c

def date_valid(v):
 if type(v) is not int:raise ValueError('Invalid date')
 dt.date(v//10000,(v//100)%100,v%100)
 return v

def hex_valid(v):
 if not isinstance(v,str) or len(v)!=64 or any(x not in '0123456789abcdef' for x in v):raise ValueError('Invalid hash')
 return v

def sha_file(path):
 before=path.stat();h=hashlib.sha256()
 with path.open('rb') as f:
  for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
 after=path.stat()
 if (before.st_size,before.st_mtime_ns,before.st_ino)!=(after.st_size,after.st_mtime_ns,after.st_ino):raise ValueError('File changed during read')
 return h.hexdigest(),after

def population(rows):
 # Order independent, whole population hash. No native file/career identity assertion.
 pairs=[];seen=set()
 for u,signature,ca,pa in rows:
  if type(u) is not int or u<=0 or u in seen:raise ValueError('Invalid or duplicate UID')
  if type(ca) is not int or type(pa) is not int or not 1<=ca<=pa<=200:raise ValueError('Invalid CA/PA')
  seen.add(u);pairs.append((u,hex_valid(signature),ca,pa))
 if not pairs:raise ValueError('Empty population')
 return hashlib.sha256(json.dumps(sorted(pairs),separators=(',',':')).encode()).hexdigest(),len(pairs)

def snapshot_state(s):
 if s.get('schema')!=1 or s.get('build')!=BUILD or type(s.get('saves_loaded')) is not int or s['saves_loaded']<1:raise ValueError('Unsupported snapshot')
 date=date_valid(s['game_date']);p,n=population((x['uid'],identity_digest(x),x['currentAbility'],x['potentialAbility']) for x in s['players'])
 return date,s['build'],p,n

def new_career(c,label,cid=None):
 cid=cid or str(uuid.uuid4());uuid.UUID(cid)
 with c:c.execute('INSERT INTO career VALUES(?,?,0)',(cid,label))
 return cid

def register(c,sha,cid,parent,date,build,name,provenance,pop,count):
 hex_valid(sha);hex_valid(pop);date_valid(date)
 if build!=BUILD or type(count) is not int or count<1:raise ValueError('Unsupported build or count')
 if provenance not in ('known_original_test','verified_test_write','user_declared_test_descendant','explicit_new_root','explicit_descendant'):raise ValueError('Invalid provenance')
 with c:
  if parent:
   p=c.execute('SELECT * FROM checkpoint WHERE sha=?',(parent,)).fetchone()
   if not p or p['career']!=cid or date<p['date'] or p['build']!=build:raise ValueError('Invalid parent, foreign career or rollback')
  elif c.execute('SELECT 1 FROM checkpoint WHERE career=?',(cid,)).fetchone():raise ValueError('Career already has root')
  c.execute('INSERT INTO checkpoint VALUES(?,?,?,?,?,?,?,?,?)',(sha,cid,parent,date,build,name,provenance,pop,count))

def ancestors(c,sha):
 seen=set();r=[]
 while sha:
  if sha in seen:raise ValueError('Checkpoint cycle')
  seen.add(sha);p=c.execute('SELECT * FROM checkpoint WHERE sha=?',(sha,)).fetchone()
  if not p:raise ValueError('Unknown checkpoint')
  r.append(p);sha=p['parent']
 return r

def identify(c,s):
 d,b,p,n=snapshot_state(s)
 rows=c.execute('SELECT sha,career,provenance FROM checkpoint WHERE population=? AND date=? AND build=? AND count=?',(p,d,b,n)).fetchall()
 return dict(status='KNOWN_POPULATION_STATE' if len(rows)==1 else 'AMBIGUOUS' if rows else 'UNKNOWN_STATE',matches=[dict(x) for x in rows],date=d,count=n,native_save_identity_verified=False,write_authorized=False,ui_authorized=False)

def event_registered_history(c,gate,hint):
 """Resolve one exact registered checkpoint for diagnostic display only.
 The caller must recompute the hint from fresh correlated events; do not
 use this projection to select a parent, schedule or authorize the writer.
 """
 if gate.get('status')!='AMBIGUOUS_SAVED_POPULATION' or gate.get('uncertain')!=[] or not isinstance(hint,dict):return None
 if hint.get('status')!='EVENT_NAME_POPULATION_CANDIDATE_ONLY' or hint.get('event_cursor_correlated') is not True or hint.get('loads')!=gate.get('loads'):return None
 if any(hint.get(k) is not False for k in ('registration_authorized','native_save_identity_verified','native_lineage_verified','write_authorized')):return None
 sha=hex_valid(hint['checkpoint_candidate'])
 matches=[x for x in gate['candidates'] if x['sha']==sha and x.get('registered') is True and x.get('undecoded')==0 and x.get('matched')==gate['players']]
 if len(matches)!=1:return None
 ck=c.execute('SELECT * FROM checkpoint WHERE sha=?',(sha,)).fetchone()
 if not ck or (ck['career'],ck['date'],ck['build'],ck['population'],ck['count'])!=(matches[0].get('career'),gate['date'],BUILD,gate['population'],gate['players']):return None
 chain=ancestors(c,sha)
 if any(x['career']!=ck['career'] or x['build']!=BUILD for x in chain):return None
 rows=history(c,sha)
 return dict(status='REGISTERED_HISTORY_CANDIDATE_ONLY',checkpoint_candidate=sha,career_candidate=ck['career'],parent_candidate=ck['parent'],history_count=len(rows),history_seasons=sorted({x['season'] for x in rows}),registration_authorized=False,native_save_identity_verified=False,native_lineage_verified=False,ui_authorized=False,write_authorized=False)

def history(c,sha,uid=None,birth=None):
 chain=ancestors(c,sha);ids=[r['sha'] for r in chain];q='SELECT * FROM history WHERE checkpoint IN ('+','.join('?'*len(ids))+')';args=ids[:]
 if (uid is None)!=(birth is None):raise ValueError('UID and birthday required together')
 if uid is not None:q+=' AND uid=? AND birth=?';args.extend([uid,birth])
 # Closest ancestor wins if the same season appears in later branch checkpoints.
 rows=sorted((dict(x) for x in c.execute(q,args)),key=lambda x:ids.index(x['checkpoint']))
 out={}
 for x in rows:out.setdefault((x['season'],x['uid'],x['birth']),x)
 return sorted(out.values(),key=lambda x:(x['season'],x['uid']),reverse=True)

def set_enabled(c,cid,value):
 if type(value) is not bool:raise ValueError('Expected boolean')
 with c:
  if c.execute('UPDATE career SET enabled=? WHERE id=?',(int(value),cid)).rowcount!=1:raise ValueError('Unknown career')

def readiness(c,sha,season):
 ck=ancestors(c,sha)[0];enabled=c.execute('SELECT enabled FROM career WHERE id=?',(ck['career'],)).fetchone()[0]
 already=any(x['season']==season for x in history(c,sha))
 # Closure is not proven by a date or fixture count. No live authorization path yet.
 return dict(career=ck['career'],checkpoint=sha,season=season,enabled=bool(enabled),historical_evaluation_present=already,status='DISABLED' if not enabled else 'ALREADY_EVALUATED_TEST_HISTORY' if already else 'WAITING_VERIFIED_CLOSURE_AND_NATIVE_SESSION',native_save_identity_verified=False,season_closure_verified=False,write_authorized=False)

def record_preview(c,sha,season,motor,input_sha,result):
 ancestors(c,sha);hex_valid(input_sha)
 if result.get('write_authorized') is not False:raise ValueError('Preview only')
 raw=json.dumps(result,sort_keys=True,separators=(',',':'),ensure_ascii=False);digest=hashlib.sha256(raw.encode()).hexdigest()
 with c:
  old=c.execute('SELECT input_sha,result_sha FROM preview WHERE checkpoint=? AND season=? AND motor=?',(sha,season,motor)).fetchone()
  if old:
   if tuple(old)!=(input_sha,digest):raise ValueError('Conflicting preview; use new motor version')
   return 'ALREADY_RECORDED'
  c.execute('INSERT INTO preview VALUES(?,?,?,?,?,?)',(sha,season,motor,input_sha,digest,raw));return 'RECORDED'

def catalog(c,directory):
 # Read-only file scan; no guess based on name, date, manager or club.
 out=[]
 for path in sorted(directory.glob('*.fm')):
  try:
   sha,st=sha_file(path);r=c.execute('SELECT career,date FROM checkpoint WHERE sha=?',(sha,)).fetchone()
   out.append(dict(file=path.name,sha=sha,status='REGISTERED_FILE' if r else 'UNREGISTERED_FILE',career=r['career'] if r else None,date=r['date'] if r else None))
   with c:c.execute('INSERT INTO observed_file VALUES(?,?,?,?) ON CONFLICT(path) DO UPDATE SET sha=excluded.sha,size=excluded.size,mtime=excluded.mtime',(str(path.resolve()),sha,st.st_size,st.st_mtime_ns))
  except (OSError,ValueError) as e:out.append(dict(file=path.name,status='UNREADABLE_OR_CHANGING',error=str(e)))
 return out

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--db',type=Path,default=DB);sub=p.add_subparsers(dest='cmd',required=True)
 sub.add_parser('list');a=sub.add_parser('identify');a.add_argument('snapshot',type=Path);a=sub.add_parser('catalog');a.add_argument('directory',type=Path);a=sub.add_parser('history');a.add_argument('sha');a.add_argument('uid',type=int);a.add_argument('birth',type=int);a=sub.add_parser('readiness');a.add_argument('sha');a.add_argument('season');a=sub.add_parser('enable');a.add_argument('career');a.add_argument('value',choices=['on','off']);args=p.parse_args()
 with connect(args.db) as c:
  if args.cmd=='list':r={'careers':[dict(x) for x in c.execute('SELECT * FROM career')],'checkpoints':[dict(x) for x in c.execute('SELECT * FROM checkpoint ORDER BY date')]}
  elif args.cmd=='identify':r=identify(c,json.loads(args.snapshot.read_text(encoding='utf-8-sig')))
  elif args.cmd=='catalog':r=catalog(c,args.directory)
  elif args.cmd=='history':r=history(c,args.sha,args.uid,args.birth)
  elif args.cmd=='readiness':r=readiness(c,args.sha,args.season)
  else:set_enabled(c,args.career,args.value=='on');r={'local_enabled':args.value=='on','write_authorized':False}
 print(json.dumps(r,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
