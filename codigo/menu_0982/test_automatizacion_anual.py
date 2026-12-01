import copy,json,sqlite3,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import test_puente_preflight_anual as fixtures
from estado_ciclo_copia import inspect_cycle
from preflight_nativo_auto import NativePreflight
from fecha_anual import assess_date
from registro import sha_file
from contextlib import closing

class Ledger(unittest.TestCase):
    def setUp(self):
        self.f=fixtures.Bridge('test_registered_plan');self.f.setUp();self.addCleanup(self.f.tearDown)
        self.path=self.f.root/'registered_copy_cycles.sqlite3'
        self.sch=assess_date(self.f.reg,self.f.state,self.f.root/'settings.json')
    def read(self):return inspect_cycle(self.path,self.f.reg,self.f.state,self.sch)
    def create(self):
        with closing(sqlite3.connect(self.path)) as db, db:db.execute('CREATE TABLE registered_copy_cycles(career,cycle_year,state,plan_sha,checkpoint,result_sha,receipt)')
    def add(self,st='RESERVED',year=2028,cid=None,result=None):
        cid=cid or self.f.cid;ph='f'*64;ck=self.f.h
        receipt=json.dumps(dict(status='COPY_VERIFIED',career=cid,cycle_year=year,plan_sha=ph,checkpoint=ck,result_sha=result,applied=False,production_eligible=False,write_authorized=False,native_save_identity_verified=False)) if result else None
        with closing(sqlite3.connect(self.path)) as db, db:db.execute('INSERT INTO registered_copy_cycles VALUES(?,?,?,?,?,?,?)',(cid,year,st,ph,ck,result,receipt))
    def test_absent_no_creation(self):
        self.assertEqual(self.read()['status'],'NO_COPY_LEDGER');self.assertFalse(self.path.exists())
    def test_pending(self):
        self.create();self.add();before=self.path.read_bytes();self.assertEqual(self.read()['status'],'BLOCKED_EXISTING_UNRESOLVED_TRANSACTION');self.assertEqual(self.path.read_bytes(),before)
    def test_foreign(self):
        self.create();self.add(cid='other');self.assertEqual(self.read()['status'],'NO_COPY_CYCLE')
    def test_verified(self):
        self.create();self.add('COPY_VERIFIED',result='a'*64);r=self.read();self.assertEqual(r['status'],'BLOCKED_CYCLE_ALREADY_VERIFIED');self.assertFalse(r['applied_ledger_verified'])
    def test_branch(self):
        self.create();self.add('COPY_VERIFIED',year=2027,result='a'*64);self.assertEqual(self.read()['status'],'BLOCKED_RESULT_NOT_IN_LINEAGE')
    def test_chain_without_link(self):
        self.create();self.add('COPY_VERIFIED',year=2027,result=self.f.b);self.assertEqual(self.read()['status'],'BLOCKED_COPY_LINK_REQUIRED')
    def test_corrupt(self):
        self.path.write_bytes(b'wrong');self.assertEqual(self.read()['status'],'BLOCKED_COPY_LEDGER_ERROR')
    def test_forged_receipt(self):
        self.create();self.add('COPY_VERIFIED',result='a'*64)
        with closing(sqlite3.connect(self.path)) as db, db:db.execute("UPDATE registered_copy_cycles SET receipt='{}'")
        self.assertEqual(self.read()['status'],'BLOCKED_COPY_LEDGER_ERROR')
    def test_worker_stops_before_engine(self):
        self.create();self.add();from wdp_safety_0982 import UnifiedWorker
        from wdp_menu_adapter import Worker
        w=UnifiedWorker(self.f.root,copy_ledger=self.path)
        with patch.object(Worker,'__call__') as engine:
            r=w(self.f.reg,None,None,None,self.f.state)
        engine.assert_not_called();self.assertEqual(r['status'],'BLOCKED_EXISTING_UNRESOLVED_TRANSACTION');self.assertIsNone(w.annual_plan)

class Native(unittest.TestCase):
    def setUp(self):
        self.f=fixtures.Bridge('test_registered_plan');self.f.setUp();self.addCleanup(self.f.tearDown)
        self.plan=self.f.run_bridge()['plan'];self.f.state['pid']=22
        self.exe=self.f.root/'wdp-annual-preflight-readonly.exe';self.exe.write_bytes(b'fixture')
        self.manifest=self.f.root/'readonly_manifest.json';self.manifest.write_text(json.dumps(dict(schema=1,scope='READ_ONLY_NO_TRIAL_FEATURES',sha256=sha_file(self.exe)[0])))
        self.receipt=dict(status='ANNUAL_LIVE_PREFLIGHT_MATCH',plan_sha=self.plan['plan_sha'],players=3,targets=1,batches=1,writes=0,write_authorized=False,permanent_write_authorized=False,native_save_identity_verified=False)
        self.calls=0
    def run_native(self,cmd,**kw):
        self.calls+=1;self.assertEqual(cmd[1::2],['--pid','--input','--journal']);self.assertEqual(json.loads(Path(cmd[4]).read_text()),self.plan);Path(cmd[6]).write_text(json.dumps(self.receipt));return SimpleNamespace(returncode=0)
    def check(self,read=None):return NativePreflight(self.f.root,runner=self.run_native)(self.plan,self.f.state,read or (lambda:copy.deepcopy(self.f.snap)))
    def test_match(self):
        r=self.check();self.assertEqual(r['status'],'ANNUAL_LIVE_PREFLIGHT_MATCH');self.assertTrue(r['native_target_sex_checked']);self.assertFalse(r['write_authorized']);self.assertEqual(self.calls,1)
    def test_missing_package(self):
        self.exe.unlink();self.assertEqual(self.check()['status'],'WAITING_NATIVE_READONLY_PACKAGE');self.assertEqual(self.calls,0)
    def test_changed_binary(self):
        self.exe.write_bytes(b'changed');self.assertEqual(self.check()['status'],'BLOCKED_NATIVE_PREFLIGHT');self.assertEqual(self.calls,0)
    def test_bad_receipt(self):
        self.receipt['writes']=1;self.assertEqual(self.check()['status'],'BLOCKED_NATIVE_PREFLIGHT')
    def test_changed_live_after(self):
        def read():
            s=copy.deepcopy(self.f.snap)
            if self.calls:s['players'][0]['potentialAbility']+=1
            return s
        self.assertEqual(self.check(read)['status'],'BLOCKED_NATIVE_PREFLIGHT')
    def test_wrong_load(self):
        self.f.state['loads']=9;self.assertEqual(self.check()['status'],'BLOCKED_NATIVE_PREFLIGHT');self.assertEqual(self.calls,0)
    def test_order_independent(self):
        s=copy.deepcopy(self.f.snap);s['players'].reverse();self.assertEqual(self.check(lambda:s)['status'],'ANNUAL_LIVE_PREFLIGHT_MATCH')


    def test_write_flag_rejected(self):
        self.plan['write_authorized']=True;self.assertEqual(self.check()['status'],'BLOCKED_NATIVE_PREFLIGHT');self.assertEqual(self.calls,0)

class WorkerIntegration(unittest.TestCase):
    def setUp(self):
        import test_annual_pipeline as test
        self.f=test.Pipeline('test_prepare_from_preview');self.f.setUp();self.addCleanup(self.f.doCleanups)
    def test_native_called_and_plan_retained(self):
        self.f.w.native_runner=lambda *args:dict(status='ANNUAL_LIVE_PREFLIGHT_MATCH',write_authorized=False)
        r=self.f.tick();self.assertEqual(r['native_preflight']['status'],'ANNUAL_LIVE_PREFLIGHT_MATCH');self.assertIsNotNone(self.f.w.annual_plan)
    def test_native_failure_clears_plan(self):
        self.f.w.native_runner=lambda *args:dict(status='BLOCKED_NATIVE_PREFLIGHT',write_authorized=False)
        r=self.f.tick();self.assertEqual(r['native_preflight']['status'],'BLOCKED_NATIVE_PREFLIGHT');self.assertIsNone(self.f.w.annual_plan)
    def test_file_change_after_native_clears_receipt(self):
        def native(*args):
            self.f.f.cur.write_bytes(b'changed');return dict(status='ANNUAL_LIVE_PREFLIGHT_MATCH')
        self.f.w.native_runner=native;r=self.f.tick();self.assertEqual(r['annual_preflight']['status'],'BLOCKED_PREFLIGHT_ERROR');self.assertNotIn('native_preflight',r);self.assertIsNone(self.f.w.annual_plan)
    def test_cycle_change_after_native_clears_receipt(self):
        def native(*args):
            (self.f.f.root/'fecha_anual.json').write_text('{"schema":1,"month":8,"day":1}');return dict(status='ANNUAL_LIVE_PREFLIGHT_MATCH')
        self.f.w.native_runner=native;r=self.f.tick();self.assertEqual(r['annual_preflight']['status'],'BLOCKED_CYCLE_CHANGED');self.assertNotIn('native_preflight',r);self.assertIsNone(self.f.w.annual_plan)
