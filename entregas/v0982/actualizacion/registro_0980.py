"""Experimental duplicate guard. No FM access; no production authorization."""
import argparse, datetime as dt, hashlib, json, sqlite3
from pathlib import Path

PLAN='4fd483eacb823b2edb4fe0ec91afb8c4b61b600cd89eb405675eb9afa220e451'
RESULT='3678576bcad57755a8442948ef67d3f8676dcc50c9c88215e2042f17e05400a2'
ORIGINAL='0680bef63fb5ddf37a26504c130d0f52e1aa8811623fce4a2897f95d1c3a9af6'
EVIDENCE=('f6c2aa84b52ea8473b6ad00891f67954da7090a333f7c75b7f1ebb5700885e7f','a32b90b18b03ddbb21893e4a65a22aceaff6f9e922c459567199311f89dd30a5')
SCOPE='girona-disposable-0976-only'
FLAGS=dict(game_writes=0,permanent_write_authorized=False,native_save_identity_verified=False,season_closure_verified=False)

def require(ok,msg):
    if not ok: raise ValueError(msg)

def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False)
def sha(b):return hashlib.sha256(b).hexdigest()
def digest(v):return sha(canonical(v).encode())
def hex_ok(v):return isinstance(v,str) and len(v)==64 and all(c in '0123456789abcdef' for c in v)

def targets(ts):
    require(isinstance(ts,list) and 0<len(ts)<=256,'Lote invalido')
    seen=set();out=[]
    for t in ts:
        fields=('uid','birth','ca','pa','new_ca','new_pa')
        require(set(t)==set(fields) and all(type(t[k]) is int for k in fields),'Campos invalidos')
        u,b,c,p,nc,np=[t[k] for k in fields];dt.date(b//10000,b//100%100,b%100)
        require(0<u<=4294967295 and u not in seen and 1<=c<=p<=200 and nc==c and c<=np<=200 and np!=p and -5<=np-p<=(1 if p>=190 else 3 if p>=180 else 8),'Identidad o delta invalido')
        seen.add(u);out.append(dict(t))
    return sorted(out,key=lambda t:t['uid'])

def make_batch(scope,season,checkpoint,plan,ts):
    require(scope==SCOPE and type(season) is int and season==2027,'Solo ensayo Girona 2027/28')
    require(hex_ok(checkpoint) and hex_ok(plan),'Huella invalida')
    rows=targets(ts)
    return dict(scope=scope,season=season,checkpoint=checkpoint,plan_sha=plan,targets=rows)

def load_evidence(p,q):
    raw=[Path(x).read_bytes() for x in (p,q)]
    require(tuple(map(sha,raw))==EVIDENCE,'Informes distintos de los verificados; no se registran')
    a,b=[json.loads(x) for x in raw];ts=targets(a['targets']);ds=[t['new_pa']-t['pa'] for t in ts]
    require(a['status']=='COPY_PA_HELD_SAVE_NOT_VERIFIED' and a['native_exit']==0 and a['writer_started'] is True and a['preflight']['plan_sha']==PLAN and a['preflight']['targets']==184,'Informe de escritura incompatible')
    require(a['native'][-1]==dict(status='PERSISTENCE_TRIAL_HELD_VERIFIED',players=64327,writes=184,permanent_write_authorized=False),'Escritura no verificada')
    require([dict(status='INTENT',uid=t['uid'],field='pa',old=t['pa'],new=t['new_pa']) for t in ts]==a['native'][2:-1],'Intenciones distintas')
    require(b['status']=='BATCH_PERSISTENCE_VERIFIED_DISPOSABLE_ONLY' and b['plan_sha']==PLAN and b['result_sha']==RESULT and b['game_writes']==0 and b['target_count']==184 and b['population']==64327 and b['disk']['matched']==63516 and b['disk']['changed']==184 and b['disk']['net_pa']==363,'Persistencia no verificada')
    require(all(b[k] is True for k in ('original_live_verified','result_live_verified','original_save_unchanged','initial_copy_unchanged')),'Recarga incompleta')
    require(all(r[k] is False for r in (a,b) for k in ('permanent_write_authorized','native_save_identity_verified','season_closure_verified')),'Flags inesperados')
    require((len(ts),sum(x>0 for x in ds),sum(x<0 for x in ds),sum(ds))==(184,144,40,363),'Distribucion incompatible')
    return make_batch(SCOPE,2027,ORIGINAL,PLAN,ts),dict(result_sha=RESULT,evidence_sha=list(EVIDENCE))

SCHEMA='''CREATE TABLE IF NOT EXISTS batches(id TEXT PRIMARY KEY, payload TEXT NOT NULL, state TEXT NOT NULL CHECK(state IN ('RESERVED','VERIFIED_DISPOSABLE')), receipt TEXT);
CREATE TABLE IF NOT EXISTS locks(scope TEXT NOT NULL, season INTEGER NOT NULL, uid INTEGER NOT NULL, birth INTEGER NOT NULL, batch_id TEXT NOT NULL REFERENCES batches(id), PRIMARY KEY(scope,season,uid));'''

class Ledger:
    def __init__(self,path):
        self.db=sqlite3.connect(path,timeout=10,isolation_level=None)
        try:
            self.db.execute('PRAGMA foreign_keys=ON');self.db.execute('PRAGMA synchronous=FULL');self.db.executescript(SCHEMA)
        except BaseException:
            self.db.close();raise
    def close(self):self.db.close()
    def _batch(self,b):
        require(b==make_batch(b['scope'],b['season'],b['checkpoint'],b['plan_sha'],b['targets']),'Lote no canonico');return digest(b)
    def _validate_existing(self,b,bid):
        row=self.db.execute('SELECT payload,state,receipt FROM batches WHERE id=?',(bid,)).fetchone()
        if row:
            require(row[0]==canonical(b),'Registro alterado')
            locks=self.db.execute('SELECT uid,birth FROM locks WHERE batch_id=? ORDER BY uid',(bid,)).fetchall()
            require(locks==[(t['uid'],t['birth']) for t in b['targets']],'Reservas incompletas; revision manual')
            require((row[1]=='RESERVED' and row[2] is None) or (row[1]=='VERIFIED_DISPOSABLE' and row[2] is not None),'Estado incoherente')
        return row
    def reserve(self,b):
        bid=self._batch(b);self.db.execute('BEGIN IMMEDIATE')
        try:
            row=self._validate_existing(b,bid)
            if row:status='BLOCKED_ALREADY_VERIFIED' if row[1]=='VERIFIED_DISPOSABLE' else 'BLOCKED_PENDING_REVIEW';overlap=len(b['targets'])
            else:
                overlap=sum(self.db.execute('SELECT 1 FROM locks WHERE scope=? AND season=? AND uid=?',(b['scope'],b['season'],t['uid'])).fetchone() is not None for t in b['targets'])
                if overlap:status='BLOCKED_OVERLAPPING_BATCH'
                else:
                    self.db.execute('INSERT INTO batches VALUES(?,?,?,NULL)',(bid,canonical(b),'RESERVED'))
                    self.db.executemany('INSERT INTO locks VALUES(?,?,?,?,?)',[(b['scope'],b['season'],t['uid'],t['birth'],bid) for t in b['targets']]);status='RESERVED_SIMULATION_ONLY'
            self.db.commit();return dict(status=status,overlap=overlap,batch_id=bid,**FLAGS)
        except BaseException:self.db.rollback();raise
    def record_verified(self,p,q):
        b,r=load_evidence(p,q);bid=self._batch(b);self.db.execute('BEGIN IMMEDIATE')
        try:
            row=self._validate_existing(b,bid)
            if row:
                if row[1]=='VERIFIED_DISPOSABLE':require(row[2]==canonical(r),'Recibo distinto');status='ALREADY_RECORDED'
                else:self.db.execute('UPDATE batches SET state=?,receipt=? WHERE id=?',('VERIFIED_DISPOSABLE',canonical(r),bid));status='RECORDED_VERIFIED_DISPOSABLE'
            else:
                self.db.execute('INSERT INTO batches VALUES(?,?,?,?)',(bid,canonical(b),'VERIFIED_DISPOSABLE',canonical(r)))
                self.db.executemany('INSERT INTO locks VALUES(?,?,?,?,?)',[(b['scope'],b['season'],t['uid'],t['birth'],bid) for t in b['targets']]);status='RECORDED_VERIFIED_DISPOSABLE'
            self.db.commit();return dict(status=status,batch_id=bid,**FLAGS)
        except BaseException:self.db.rollback();raise

def audit(p,q,db):
    b,_=load_evidence(p,q);l=Ledger(db)
    try:record=l.record_verified(p,q)
    finally:l.close()
    l=Ledger(db)
    try:
        same=l.reserve(b);changed=dict(b,checkpoint='a'*64,plan_sha='b'*64);other=l.reserve(changed)
        partial=dict(changed,targets=changed['targets'][:1]);one=l.reserve(partial)
        require(same['status']=='BLOCKED_ALREADY_VERIFIED' and other['status']=='BLOCKED_OVERLAPPING_BATCH' and other['overlap']==184 and one['overlap']==1,'Proteccion fallida')
        return dict(status='DUPLICATE_GUARD_VERIFIED_OFFLINE',record=record,repeat=same,renamed_or_other_checkpoint=other,partial_overlap=one,locked_players=l.db.execute('SELECT count(*) FROM locks').fetchone()[0],**FLAGS)
    finally:l.close()

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('write_report',type=Path);p.add_argument('reload_report',type=Path);p.add_argument('--db',type=Path,required=True);a=p.parse_args();print(json.dumps(audit(a.write_report,a.reload_report,a.db),indent=2))
