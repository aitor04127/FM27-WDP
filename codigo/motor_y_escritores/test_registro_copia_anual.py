import copy,json,sqlite3,tempfile,unittest,hashlib
from pathlib import Path
from test_registro_diario_nativo import data
from test_transaccion_anual import OTHER
from transaccion_anual import native_digest
from registro_copia_anual import CopyCycleLedger
from persistencia_anual import SAVE_BUILD

class CopyLedger(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        self.ledger=CopyCycleLedger(self.root/'registered_copy_cycles.sqlite3')
        self.reg=sqlite3.connect(':memory:');self.reg.executescript("CREATE TABLE career(id,enabled); CREATE TABLE checkpoint(sha,career,parent,date,build,count,provenance DEFAULT 'explicit_descendant');")
    def tearDown(self): self.ledger.close();self.reg.close();self.tmp.cleanup()
    def setup_plan(self,year=2031,cid=None,parent=None,name='origin'):
        p,r,j=data(year=year);a=self.root/(name+'.fm');a.write_bytes(name.encode());h=hashlib.sha256(a.read_bytes()).hexdigest()
        p['checkpoint']=h
        if cid:p['career']=cid
        p.pop('plan_sha');p['plan_sha']=native_digest(p);r['plan_sha']=p['plan_sha'];j[0].update(plan_sha=p['plan_sha'],checkpoint=h,career=p['career']);j[-1]['plan_sha']=p['plan_sha']
        if not self.reg.execute('SELECT 1 FROM career WHERE id=?',(p['career'],)).fetchone(): self.reg.execute('INSERT INTO career VALUES(?,1)',(p['career'],))
        self.reg.execute('INSERT INTO checkpoint(sha,career,parent,date,build,count) VALUES(?,?,?,?,?,?)',(h,p['career'],parent,p['date'],p['build'],len(p['baseline'])))
        return p,r,j,a
    def verified(self,p,r,j,a):
        self.ledger.reserve(p,r,self.reg);self.ledger.record_journal(p,j)
        b=self.root/'result.fm';b.write_bytes(b'result');h=hashlib.sha256(b.read_bytes()).hexdigest()
        post=dict(schema=1,build=p['build'],game_date=p['date'],saves_loaded=p['loads']+1,players=copy.deepcopy(p['baseline']))
        for x in post['players']:x['potentialAbility']=151
        def reader(path,full):return dict(sha=hashlib.sha256(path.read_bytes()).hexdigest(),build=SAVE_BUILD,game_date=f'{p["cycle_year"]}-06-25',warnings={},players=[dict(uid=i,birth='2000-01-01',ca=100,pa=150 if path==a else 151,reader=i) for i in range(1,4)])
        result=self.ledger.verify_copy(p,j,a,b,post,readback_confirmed=True,reader=reader)
        self.assertEqual(result['status'],'COPY_VERIFIED');self.assertFalse(result['applied']);return h
    def test_pending_blocks_future(self):
        p,r,j,a=self.setup_plan();self.ledger.reserve(p,r,self.reg);p2,r2,_,_=self.setup_plan(2032,parent=p['checkpoint'],name='next');self.assertEqual(self.ledger.reserve(p2,r2,self.reg)['status'],'BLOCKED_EXISTING_UNRESOLVED_TRANSACTION')
    def test_verified_blocks_same_and_old_cycle(self):
        p,r,j,a=self.setup_plan();self.verified(p,r,j,a);self.assertEqual(self.ledger.reserve(p,r,self.reg)['status'],'BLOCKED_CYCLE_ALREADY_VERIFIED');p2,r2,_,_=self.setup_plan(2030,name='old');self.assertEqual(self.ledger.reserve(p2,r2,self.reg)['status'],'BLOCKED_CYCLE_ALREADY_VERIFIED')
    def test_next_cycle_requires_verified_result_ancestor(self):
        p,r,j,a=self.setup_plan();h=self.verified(p,r,j,a);p2,r2,_,_=self.setup_plan(2032,parent=p['checkpoint'],name='next');self.assertEqual(self.ledger.reserve(p2,r2,self.reg)['status'],'BLOCKED_RESULT_NOT_IN_LINEAGE')
        self.reg.execute('INSERT INTO checkpoint(sha,career,parent,date,build,count) VALUES(?,?,?,?,?,?)',(h,p['career'],p['checkpoint'],p['date'],p['build'],3));self.reg.execute('UPDATE checkpoint SET parent=? WHERE sha=?',(h,p2['checkpoint']));self.assertEqual(self.ledger.reserve(p2,r2,self.reg)['status'],'BLOCKED_COPY_LINK_REQUIRED')
        receipt=json.loads(self.ledger.db.execute('SELECT receipt FROM registered_copy_cycles').fetchone()[0]);e=dict(schema=1,status='VERIFIED_COPY_LINKED_READ_ONLY',career=p['career'],cycle_year=p['cycle_year'],checkpoint=p['checkpoint'],result_sha=h,plan_sha=p['plan_sha'],receipt_sha=native_digest(receipt),user_declared=True,applied=False,production_eligible=False,write_authorized=False,permanent_write_authorized=False,native_save_identity_verified=False,native_lineage_verified=False,game_writes=0)
        self.reg.execute('CREATE TABLE verified_copy_link(career,cycle_year,checkpoint,result_sha,plan_sha,evidence_json)');self.reg.execute('INSERT INTO verified_copy_link VALUES(?,?,?,?,?,?)',(p['career'],p['cycle_year'],p['checkpoint'],h,p['plan_sha'],json.dumps(e)))
        self.assertEqual(self.ledger.reserve(p2,r2,self.reg)['status'],'BLOCKED_PREVIOUS_PA_MISMATCH')
        from transaccion_anual import apply_expected,population,ordered
        for x in p2['baseline']:x['potentialAbility']=151
        for t in p2['changes']:t.update(pa=151,new_pa=152)
        p2['expected_sha']=native_digest(ordered(apply_expected(population(dict(schema=1,build=p2['build'],game_date=p2['date'],saves_loaded=p2['loads'],players=p2['baseline'])),p2['changes'])))
        p2.pop('plan_sha');p2['plan_sha']=native_digest(p2);r2['plan_sha']=p2['plan_sha'];self.assertEqual(self.ledger.reserve(p2,r2,self.reg)['status'],'RESERVED_STAGING_ONLY')
    def test_separate_career(self):
        p,r,j,a=self.setup_plan();self.ledger.reserve(p,r,self.reg);p2,r2,_,_=self.setup_plan(cid=OTHER,name='other');self.assertEqual(self.ledger.reserve(p2,r2,self.reg)['status'],'RESERVED_STAGING_ONLY')
    def test_persistence_requires_confirmed_reload(self):
        p,r,j,a=self.setup_plan();self.ledger.reserve(p,r,self.reg);self.ledger.record_journal(p,j)
        with self.assertRaises(ValueError):self.ledger.verify_copy(p,j,a,a,{},readback_confirmed=False)
        self.assertEqual(self.ledger.db.execute('SELECT state FROM registered_copy_cycles').fetchone()[0],'HELD_PENDING_PERSISTENCE')
    def test_disabled_career(self):
        p,r,j,a=self.setup_plan();self.reg.execute('UPDATE career SET enabled=0')
        with self.assertRaises(ValueError):self.ledger.reserve(p,r,self.reg)
    def test_unregistered_checkpoint(self):
        p,r,j,a=self.setup_plan();self.reg.execute('DELETE FROM checkpoint')
        with self.assertRaises(ValueError):self.ledger.reserve(p,r,self.reg)
    def test_persists_reopen(self):
        p,r,j,a=self.setup_plan();self.verified(p,r,j,a);self.ledger.close();self.ledger=CopyCycleLedger(self.root/'registered_copy_cycles.sqlite3');self.assertEqual(self.ledger.reserve(p,r,self.reg)['status'],'BLOCKED_CYCLE_ALREADY_VERIFIED')
if __name__=='__main__':unittest.main()
