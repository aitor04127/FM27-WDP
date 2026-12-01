import unittest, copy
from wdp_menu_adapter import validate
from motor_equilibrio import stats
from contrastar_previa import BUILD
class Adapter(unittest.TestCase):
    def setUp(self):
        self.flags=dict(write_authorized=False,native_save_identity_verified=False,season_closure_verified=False)
        self.row=dict(uid=1,competition=51,ca_before=90,pa_before=130,new_pa=134,new_ca=90,delta_pa=4,delta_ca=0,birth='2006-01-01',write_authorized=False)
        self.state=dict(checkpoint='b',date=20280621,count=1)
        self.res=dict(schema=1,version='0.9.69',mode='exact_girona_experimental',scope={'51':{}},extraction=dict(baseline='a',checkpoint='b',end='2028-06-21',players=1,**self.flags),annual=dict(rows=[self.row],summary=dict(delta_pa=stats([self.row])['delta_pa'],evaluated=1),write_authorized=False),**self.flags)
        self.native=dict(schema=1,build=BUILD,game_date=20280621,players=[dict(uid=1,dateOfBirth=dict(year=2006,month=1,day=1),currentAbility=90,potentialAbility=130)])
    def test_happy(self):self.assertEqual(validate(self.res,self.state,'a',self.native)['evaluated'],1)
    def test_wrong_checkpoint(self):
        with self.assertRaises(ValueError):validate(self.res,dict(self.state,checkpoint='x'),'a',self.native)
    def test_native_mismatch(self):
        self.native['players'][0]['potentialAbility']=131
        with self.assertRaises(ValueError):validate(self.res,self.state,'a',self.native)
    def test_write_flag(self):
        self.res['write_authorized']=True
        with self.assertRaises(ValueError):validate(self.res,self.state,'a',self.native)
    def test_duplicate(self):
        self.res['annual']['rows'].append(self.row)
        with self.assertRaises(ValueError):validate(self.res,self.state,'a',self.native)
    def test_ca_change(self):
        self.row['new_ca']=91
        with self.assertRaises(ValueError):validate(self.res,self.state,'a',self.native)
    def test_scope(self):
        self.res['scope']={}
        with self.assertRaises(ValueError):validate(self.res,self.state,'a',self.native)
    def test_limit(self):
        self.row.update(new_pa=140,delta_pa=10)
        with self.assertRaises(ValueError):validate(self.res,self.state,'a',self.native)
    def test_partial_scope_visible(self):
        cov=dict(status='SCOPE_PARTIAL_OR_UNAVAILABLE',selected=2,available=1,held=1,division_scope_verified=False,rolling_period_verified=False,write_authorized=False)
        self.res['scope_coverage']=cov;self.assertEqual(validate(self.res,self.state,'a',self.native)['scope_coverage'],cov)
    def test_scope_claim_rejected(self):
        self.res['scope_coverage']=dict(status='SCOPE_CANDIDATES_COVER_CONFIRMED_PROFILE',selected=1,available=1,held=0,division_scope_verified=True,rolling_period_verified=False,write_authorized=False)
        with self.assertRaises(ValueError):validate(self.res,self.state,'a',self.native)
    def test_scope_count_rejected(self):
        self.res['scope_coverage']=dict(status='SCOPE_PARTIAL_OR_UNAVAILABLE',selected=1,available=1,held=1,division_scope_verified=False,rolling_period_verified=False,write_authorized=False)
        with self.assertRaises(ValueError):validate(self.res,self.state,'a',self.native)
    def test_summary(self):
        self.res['annual']['summary']['evaluated']=0
        with self.assertRaises(ValueError):validate(self.res,self.state,'a',self.native)

class EngineFailure(unittest.TestCase):
    def test_worker_preserves_complete_child_traceback(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import Mock, patch
        from wdp_menu_adapter import BASE, CURRENT, Worker

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'integrado_0969.py').write_text(
                "def fail():\n    raise TypeError('marker-' + 'x' * 400)\nfail()\n",
                encoding='utf-8')
            chain = [{}, {'sha': BASE, 'career': 'test'}]
            with patch('wdp_menu_adapter.ancestors', return_value=chain), \
                 patch('wdp_menu_adapter.registered_path', return_value=root / 'input.fm'), \
                 patch('wdp_menu_adapter.check_hash'), self.assertRaises(ValueError) as caught:
                Worker(root)(None, root, Mock(), None, dict(checkpoint=CURRENT, career='test'))
        detail = str(caught.exception)
        self.assertIn('exit=1', detail)
        self.assertIn('Traceback (most recent call last)', detail)
        self.assertIn('TypeError: marker-' + 'x' * 400, detail)

class ProfilePaths(unittest.TestCase):
    def test_shared_precedence_and_no_foreign_path(self):
        import tempfile,uuid
        from pathlib import Path
        from wdp_menu_adapter import profile_for
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);local=root/'local';local.mkdir();cid=str(uuid.uuid4());name='alcance_perfil_'+cid+'.json'
            self.assertIsNone(profile_for(cid,root,local));(root/name).write_text('{}');self.assertEqual(profile_for(cid,root,local),root/name)
            (local/name).write_text('{}');self.assertEqual(profile_for(cid,root,local),local/name)
            with self.assertRaises(ValueError):profile_for('../escape',root,local)
