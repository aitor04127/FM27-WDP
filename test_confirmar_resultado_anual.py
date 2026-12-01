import copy,json,tempfile,unittest,sqlite3,hashlib
from pathlib import Path
from contextlib import closing
from confirmar_resultado_anual import find_verified,register_verified
from registro import create, new_career, register, set_enabled, snapshot_state, identify
from registro_copia_anual import CopyCycleLedger
from test_registro_diario_nativo import data
from test_transaccion_anual import OTHER
from transaccion_anual import native_digest,population,apply_expected,ordered
from persistencia_anual import SAVE_BUILD

class VerifiedLink(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.reg=create(self.root/'carreras.sqlite3');self.addCleanup(self.reg.close)
        self.path=self.root/'registered_copy_cycles.sqlite3';self.l=CopyCycleLedger(self.path);self.addCleanup(self.l.close)
        self.a=self.root/'original.fm';self.b=self.root/'result.fm';self.a.write_bytes(b'original');self.b.write_bytes(b'result')
        self.h=hashlib.sha256(self.a.read_bytes()).hexdigest();self.rh=hashlib.sha256(self.b.read_bytes()).hexdigest()
        p,r,j=data(year=2031);p['career']=OTHER;p['checkpoint']=self.h
        for x in p['baseline']:x.update(fullName=None,age=31,clubUid=1,nationUid=1,positions=['st'],contractExpires=None)
        self.before=dict(schema=1,build=p['build'],game_date=p['date'],saves_loaded=p['loads'],players=p['baseline'])
        self.post=copy.deepcopy(self.before);self.post['saves_loaded']+=1;self.post['players']=ordered(apply_expected(population(self.before),p['changes']))
        p['expected_sha']=native_digest(self.post['players']);p.pop('plan_sha');p['plan_sha']=native_digest(p)
        r['plan_sha']=p['plan_sha'];j[0].update(plan_sha=p['plan_sha'],career=OTHER,checkpoint=self.h,expected_sha=p['expected_sha']);j[-1].update(plan_sha=p['plan_sha'],expected_sha=p['expected_sha'])
        self.p=p;self.r=r;self.j=j
        self.d=dict(sha=self.rh,date=p['date'],build=SAVE_BUILD,name=self.b.name,rows=[dict(index=i,uid=i,birth=20000101,ca=100,pa=151,name=x['name']) for i,x in enumerate(self.post['players'],1)])
        new_career(self.reg,'Otra',OTHER);d,b,pop,n=snapshot_state(self.before)
        register(self.reg,'f'*64,OTHER,None,20300713,b,'root.fm','explicit_new_root','c'*64,n)
        register(self.reg,self.h,OTHER,'f'*64,d,b,self.a.name,'explicit_descendant',pop,n);set_enabled(self.reg,OTHER,True)
        self.l.reserve(p,r,self.reg);self.l.record_journal(p,j)
        def reader(path,full):return dict(sha=hashlib.sha256(path.read_bytes()).hexdigest(),build=SAVE_BUILD,game_date='2031-06-25',warnings={},players=[dict(uid=i,birth='2000-01-01',ca=100,pa=150 if path==self.a else 151,reader=i) for i in range(1,4)])
        self.l.verify_copy(p,j,self.a,self.b,self.post,readback_confirmed=True,reader=reader)
    def call(self,**kw):return register_verified(self.reg,self.path,self.d,self.post,self.post,**kw)
    def count(self):return self.reg.execute('SELECT count(*) FROM checkpoint').fetchone()[0]
    def test_exact_link_and_idempotence(self):
        before=self.path.read_bytes();r=self.call(confirmed=True);self.assertEqual(r['status'],'VERIFIED_COPY_LINKED_READ_ONLY');self.assertFalse(r['applied']);self.assertFalse(r['production_eligible']);self.assertEqual(self.count(),3)
        self.assertEqual(identify(self.reg,self.post)['matches'][0]['sha'],self.rh);self.assertEqual(self.reg.execute('SELECT count(*) FROM history').fetchone()[0],0)
        self.assertTrue(self.call(confirmed=True)['already_linked']);self.assertEqual(self.count(),3);self.assertEqual(self.path.read_bytes(),before)
    def test_no_consent(self):
        with self.assertRaises(ValueError):self.call()
        self.assertEqual(self.count(),2)
    def test_wrong_live(self):
        self.post['players'][0]['currentAbility']+=1
        with self.assertRaises(ValueError):self.call(confirmed=True)
        self.assertEqual(self.count(),2)
    def test_wrong_disk(self):
        self.d['rows'][0]['pa']=150
        with self.assertRaises(ValueError):self.call(confirmed=True)
    def test_guard_failure_rolls_back(self):
        def guard():raise ValueError('session')
        with self.assertRaisesRegex(ValueError,'session'):self.call(confirmed=True,guard=guard)
        self.assertEqual(self.count(),2);self.assertIsNone(self.reg.execute("SELECT 1 FROM sqlite_master WHERE name='verified_copy_link'").fetchone())
    def test_disabled(self):
        set_enabled(self.reg,OTHER,False)
        with self.assertRaises(ValueError):self.call(confirmed=True)
    def test_other_branch(self):
        register(self.reg,'a'*64,OTHER,self.h,self.p['date'],self.p['build'],'branch.fm','explicit_descendant','e'*64,3)
        with self.assertRaises(ValueError):self.call(confirmed=True)
    def test_existing_wrong_career(self):
        cid=new_career(self.reg,'Wrong');d,b,p,n=snapshot_state(self.post);register(self.reg,self.rh,cid,None,d,b,'result.fm','explicit_new_root',p,n)
        with self.assertRaises(ValueError):self.call(confirmed=True)
    def test_tampered_receipt(self):
        raw=json.loads(self.l.db.execute('SELECT receipt FROM registered_copy_cycles').fetchone()[0]);raw['disk']['ca_changes']=1;self.l.db.execute('UPDATE registered_copy_cycles SET receipt=?',(json.dumps(raw),))
        with self.assertRaises(ValueError):self.call(confirmed=True)
    def test_tampered_journal(self):
        self.l.db.execute('UPDATE registered_copy_cycles SET journal=?',('[]',))
        with self.assertRaises(ValueError):self.call(confirmed=True)
    def test_absent_ledger_does_not_create(self):
        path=self.root/'other'/'registered_copy_cycles.sqlite3';self.assertIsNone(find_verified(path,self.rh));self.assertFalse(path.exists())
    def test_wrong_result_hash(self):
        self.d['sha']='0'*64
        with self.assertRaises(ValueError):self.call(confirmed=True)
    def test_fresh_load_counter_may_reset(self):
        self.post['saves_loaded']=1;self.assertEqual(self.call(confirmed=True)['status'],'VERIFIED_COPY_LINKED_READ_ONLY')
if __name__=='__main__':unittest.main()
