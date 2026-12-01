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
    def test_summary(self):
        self.res['annual']['summary']['evaluated']=0
        with self.assertRaises(ValueError):validate(self.res,self.state,'a',self.native)
