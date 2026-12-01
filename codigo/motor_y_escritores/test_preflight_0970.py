import copy,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from preflight_0970 import plan,check_journal,BUILD,snapshot_index
from motor_equilibrio import stats

class Preflight(unittest.TestCase):
    def setUp(self):
        self.flags=dict(write_authorized=False,native_save_identity_verified=False,season_closure_verified=False)
        self.snap=dict(schema=1,build=BUILD,game_date=20280621,saves_loaded=1,players=[dict(uid=i,currentAbility=90,potentialAbility=130,dateOfBirth=dict(year=2006,month=1,day=1)) for i in (1,2,3)])
        rows=[dict(uid=i,ca_before=90,pa_before=130,new_pa=130+d,delta_pa=d,new_ca=90,delta_ca=0,birth='2006-01-01',competition=51,season_start=2027,source='active',write_authorized=False) for i,d in ((1,4),(2,-2),(3,0))]
        self.result=dict(schema=1,version='0.9.69',mode='exact_girona_experimental',extraction=dict(baseline='a',checkpoint='b',end='2028-06-21',players=3,**self.flags),scope={'51':dict(status='round_robin_and_table')},annual=dict(rows=rows,summary=dict(evaluated=3,delta_pa=stats(rows)['delta_pa']),write_authorized=False),**self.flags)
        self.state=dict(status='KNOWN_STATE_READ_ONLY',local_enabled=True,ui_authorized=False,checkpoint='b',date=20280621,count=3,loads=1,evaluation=dict(status='PREVIEW_CACHED',motor='0.9.69',mode='exact_girona_experimental',evaluated=3,crosschecked=3,metrics=stats(rows),**self.flags),**self.flags)
        self.refs=patch('preflight_0970.SAVES',[('a','a','2027-06-21',3),None,('b','b','2028-06-21',3)]);self.refs.start();self.addCleanup(self.refs.stop)
    def runplan(self):return plan(self.result,self.state,self.snap)
    def test_valid(self):
        m,s=self.runplan();self.assertEqual((s['evaluated'],s['targets'],s['native_targets']),(3,2,2));self.assertTrue(all(r['ca']==r['new_ca'] for r in m['changes']));self.assertFalse(m['write_authorized']);self.assertEqual(len(m['plan_sha']),64)
    def test_deterministic(self):self.assertEqual(self.runplan()[0],self.runplan()[0])
    def test_live_mismatch(self):
        self.snap['players'][0]['potentialAbility']=131
        with self.assertRaises(ValueError):self.runplan()
    def test_birth_mismatch(self):
        self.snap['players'][0]['dateOfBirth']['year']=2005
        with self.assertRaises(ValueError):self.runplan()
    def test_no_write_flag(self):
        self.state['write_authorized']=True
        with self.assertRaises(ValueError):self.runplan()
    def test_closure_flag(self):
        self.result['season_closure_verified']=True
        with self.assertRaises(ValueError):self.runplan()
    def test_ca_change(self):
        self.result['annual']['rows'][0]['new_ca']=91
        with self.assertRaises(ValueError):self.runplan()
    def test_duplicate(self):
        self.result['annual']['rows'][1]['uid']=1
        with self.assertRaises(ValueError):self.runplan()
    def test_wrong_scope(self):
        self.result['annual']['rows'][1]['competition']=99
        with self.assertRaises(ValueError):self.runplan()
    def test_wrong_session(self):
        self.state['loads']=2
        with self.assertRaises(ValueError):self.runplan()
    def test_wrong_menu_counts(self):
        self.state['evaluation']['crosschecked']=2
        with self.assertRaises(ValueError):self.runplan()
    def test_native_limit_explicit(self):
        rows=self.result['annual']['rows'];rows[1].update(new_pa=124,delta_pa=-6);self.state['evaluation']['metrics']=stats(rows);self.result['annual']['summary']['delta_pa']=stats(rows)['delta_pa']
        m,s=self.runplan();self.assertEqual(s['held_native_delta_limit'],[2]);self.assertEqual(len(m['changes']),1)
    def test_duplicate_population(self):
        self.snap['players'][1]['uid']=1
        with self.assertRaises(ValueError):snapshot_index(self.snap)
    def test_native_journal(self):
        m,s=self.runplan();j=dict(status='PREFLIGHT_MATCH',players=3,targets=2,writes=0,plan_sha=m['plan_sha'],native_save_identity_verified=False,season_closure_verified=False,permanent_write_authorized=False)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'j';p.write_text(json.dumps(j)+'\n');self.assertEqual(check_journal(p,m),j)
            j['writes']=1;p.write_text(json.dumps(j)+'\n')
            with self.assertRaises(ValueError):check_journal(p,m)
    def test_wrong_journal_hash(self):
        m,s=self.runplan();j=dict(status='PREFLIGHT_MATCH',players=3,targets=2,writes=0,plan_sha='x',native_save_identity_verified=False,season_closure_verified=False,permanent_write_authorized=False)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'j';p.write_text(json.dumps(j)+'\n')
            with self.assertRaises(ValueError):check_journal(p,m)
if __name__=='__main__':unittest.main()
