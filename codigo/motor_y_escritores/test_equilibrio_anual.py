import unittest
from equilibrio_anual import guard, annual_preview, distribution, EXCEPTION

def pair(uid=1,ca=90,pa=130,delta=4,dc=0,**kw):
    row=dict(uid=uid,ca=ca,pa=pa,competition=51,age_start=21,**kw)
    proposal=dict(uid=uid,competition=51,delta_pa=delta,delta_ca=dc,new_pa=pa+delta,new_ca=ca+dc,reasons=[])
    return row,proposal
class TestAnnualGuard(unittest.TestCase):
    def test_normal(self):
        r,p=pair(dc=2);v=guard(r,p);self.assertEqual((v['delta_pa'],v['delta_ca'],v['diagnostic_delta_ca']),(4,0,2));self.assertFalse(v['write_authorized'])
    def test_upper(self):self.assertEqual(guard(*pair(delta=20))['delta_pa'],8)
    def test_lower(self):self.assertEqual(guard(*pair(delta=-10))['delta_pa'],-6)
    def test_elite(self):self.assertEqual(guard(*pair(pa=180,delta=10))['delta_pa'],3)
    def test_top(self):self.assertEqual(guard(*pair(pa=190,delta=10))['delta_pa'],1)
    def test_unverified_exception(self):
        r,p=pair(delta=20);p['reasons']=[EXCEPTION];self.assertEqual(guard(r,p)['delta_pa'],8)
    def test_verified_exception(self):
        r,p=pair(delta=20,identity_verified=True,season_closed=True,competition_confirmed=True);p['reasons']=[EXCEPTION];self.assertEqual(guard(r,p)['delta_pa'],12)
    def test_no_reason_exception(self):
        r,p=pair(delta=20,identity_verified=True,season_closed=True,competition_confirmed=True);self.assertEqual(guard(r,p)['delta_pa'],8)
    def test_bad_values(self):
        r,p=pair();p['new_pa']+=1
        with self.assertRaises(ValueError):guard(r,p)
    def test_duplicate(self):
        r,p=pair()
        with self.assertRaises(ValueError):annual_preview([r],[p,p],{51})
    def test_outside(self):
        r,p=pair()
        with self.assertRaises(ValueError):annual_preview([r],[p],{52})
    def test_alert_does_not_change_players(self):
        pairs=[pair(uid=i,pa=179,delta=3) for i in range(40)];r,p=zip(*pairs);v=annual_preview(r,p,{51});self.assertTrue(v['summary']['alerts']);self.assertTrue(all(x['delta_pa']==3 for x in v['rows']));self.assertEqual(v['summary']['bands']['180']['after'],40)
    def test_empty(self):self.assertEqual(distribution([])['alerts'],[])
    def test_mismatch(self):
        r,p=pair();p['uid']=3
        with self.assertRaises(ValueError):guard(r,p)
    def test_no_mutation(self):
        r,p=pair(delta=10);a,b=r.copy(),p.copy();guard(r,p);self.assertEqual((r,p),(a,b))
if __name__=='__main__':unittest.main()
