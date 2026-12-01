import copy
import tempfile
import unittest
import sys
from pathlib import Path
from registro import create, new_career, register, snapshot_state, set_enabled, sha_file
from test_alta_carrera import example
from motor_equilibrio import stats
from puente_preflight_anual import prepare
sys.path.append(str(Path(__file__).resolve().parents[1]/'motor_y_escritores'))
from contrato_nativo_anual import compact_plan

class Bridge(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name)
        self.reg=create(self.root/'careers.sqlite3'); self.cid=new_career(self.reg,'test')
        self.base=self.root/'base.fm';self.base.write_bytes(b'baseline fixture')
        self.cur=self.root/'new.fm';self.cur.write_bytes(b'current fixture')
        self.b=sha_file(self.base)[0];self.h=sha_file(self.cur)[0]
        _,self.snap=example(n=3,date=20280621)
        d,b,p,n=snapshot_state(self.snap)
        register(self.reg,self.b,self.cid,None,20270621,b,'base','explicit_new_root',p,n)
        register(self.reg,self.h,self.cid,self.b,d,b,'current','explicit_descendant',p,n)
        set_enabled(self.reg,self.cid,True)
        flags=dict(write_authorized=False,native_save_identity_verified=False,season_closure_verified=False)
        self.state=dict(status='KNOWN_STATE_READ_ONLY',career=self.cid,checkpoint=self.h,date=d,count=n,loads=1,local_enabled=True,**flags)
        self.row=dict(uid=1,birth='2000-01-01',competition=1,source='active',ca_before=100,pa_before=130,new_pa=132,new_ca=100,delta_pa=2,delta_ca=0,write_authorized=False)
        self.result=dict(schema=1,version='0.9.69',mode='explicit_selection',scope={'1':{}},extraction=dict(baseline=self.b,checkpoint=self.h,end='2028-06-21',players=n,**flags),annual=dict(rows=[self.row],summary=dict(delta_pa=stats([self.row])['delta_pa'],evaluated=1),write_authorized=False),**flags)
    def tearDown(self): self.reg.close();self.tmp.cleanup()
    def run_bridge(self,second=None):
        return prepare(self.reg,self.state,self.snap,second if second is not None else copy.deepcopy(self.snap),self.result,self.root/'settings.json',self.cur,self.base,make_plan=compact_plan)
    def test_registered_plan(self):
        before=self.reg.total_changes; r=self.run_bridge();self.assertEqual(r['status'],'PREFLIGHT_PLAN_ONLY');self.assertEqual(r['plan']['changes'][0]['new_pa'],132);self.assertEqual(r['schedule']['cycle_year'],2028);self.assertEqual(self.reg.total_changes,before);self.assertFalse(r['native_save_identity_verified']);self.assertFalse(r['write_authorized'])
    def test_changed_filename_same_bytes(self):
        new=self.root/'renamed.fm';self.cur.rename(new);self.cur=new;self.assertEqual(self.run_bridge()['checkpoint'],self.h)
    def test_disabled_actual_registry(self):
        set_enabled(self.reg,self.cid,False)
        with self.assertRaises(ValueError): self.run_bridge()
    def test_wrong_career(self):
        self.state['career']=new_career(self.reg,'other')
        with self.assertRaises(ValueError):self.run_bridge()
    def test_wrong_load(self):
        self.state['loads']=2
        with self.assertRaises(ValueError):self.run_bridge()
    def test_snapshot_changed(self):
        s=copy.deepcopy(self.snap);s['players'][0]['potentialAbility']=131
        with self.assertRaises(ValueError):self.run_bridge(s)
    def test_file_changed(self):
        self.cur.write_bytes(b'different')
        with self.assertRaises(ValueError):self.run_bridge()
    def test_base_outside_chain(self):
        self.result['extraction']['baseline']='f'*64
        with self.assertRaises(ValueError):self.run_bridge()
    def test_no_targets_not_applied(self):
        self.row.update(new_pa=130,delta_pa=0);self.result['annual']['summary']['delta_pa']=stats([self.row])['delta_pa'];r=self.run_bridge();self.assertIsNone(r['plan']);self.assertEqual(r['status'],'NO_PREFLIGHT_TARGETS_NOT_APPLIED');self.assertFalse(r['applied_ledger_verified'])
    def test_archived_deferred(self):
        self.row['source']='archive';r=self.run_bridge();self.assertEqual(r['excluded'],{'NON_ACTIVE_STATISTICS':1});self.assertIsNone(r['plan'])
    def test_woman_unknown_requires_native_check(self):
        r=self.run_bridge();self.assertEqual(r['targets_requiring_native_sex_check'],1);self.assertFalse(r['native_male_status_verified']);self.assertFalse(r['write_authorized'])
    def test_known_female_excluded(self):
        self.snap['players'][0]['woman']=True;r=self.run_bridge();self.assertEqual(r['excluded'],{'CONFIRMED_FEMALE':1});self.assertIsNone(r['plan'])
    def test_wrong_ca(self):
        self.row['new_ca']=101
        with self.assertRaises(ValueError):self.run_bridge()
    def test_changed_schedule_uses_latest_due_cycle(self):
        (self.root/'settings.json').write_text('{"schema":1,"month":7,"day":1}')
        r=self.run_bridge();self.assertEqual(r['schedule']['cycle_year'],2027);self.assertFalse(r['applied_ledger_verified'])
    def test_invalid_date_policy(self):
        (self.root/'settings.json').write_text('{}')
        self.assertEqual(self.run_bridge()['status'],'BLOCKED_DATE_POLICY')

if __name__=='__main__':unittest.main()
