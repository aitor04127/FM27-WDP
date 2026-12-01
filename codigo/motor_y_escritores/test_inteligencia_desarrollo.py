import unittest
from inteligencia_desarrollo import activity_status, growth_comparison, experimental_loss, scenario_lab, audit

class Development(unittest.TestCase):
    def test_absence(self): self.assertEqual(activity_status([]),'no_activity_rows')
    def test_zero(self): self.assertEqual(activity_status([[0,0],[0,0]]),'explicit_zero_rows_unverified')
    def test_positive(self): self.assertEqual(activity_status([[0,0],[1,0]]),'positive_activity_observed')
    def test_archive(self): self.assertEqual(activity_status([],True),'positive_activity_observed')
    def test_unknown(self): self.assertEqual(activity_status([[None,0]]),'activity_unknown')
    def test_no_self(self):
        x=dict(uid=1,age=20,start_ca=100,headroom=30,growth=0)
        self.assertIsNone(growth_comparison(x,[dict(x,uid=i) for i in range(1,13)]))
    def test_matched_peers(self):
        x=dict(uid=1,age=20,start_ca=100,headroom=30,growth=0)
        peers=[dict(x,uid=i,growth=6) for i in range(2,14)]+[dict(x,uid=99,headroom=0,growth=-20)]
        self.assertEqual(growth_comparison(x,peers),dict(peer_count=12,median_growth=6,growth_shortfall=6))
    def test_lab(self):
        rs={r['case']:r for r in scenario_lab()}
        self.assertEqual({k:v['delta_pa'] for k,v in rs.items()},{'persistent_stagnation':-3,'normal_development':0,'one_season_only':0,'two_inactive_seasons':-2,'unknown_availability':0,'major_injury':0,'fm_already_reduced_pa':-1,'existing_sporting_penalty':-3,'existing_positive_evidence':2})
        self.assertTrue(all(r['write_authorized'] is False for r in rs.values()))
    def setUp(self):
        self.x=dict(ca=110,pa=160,start_pa=160,age=22,role='MC',season=2028,identity_verified=True)
        y=dict(season=2028,closed=True,coverage_verified=True,availability_verified=True,context_verified=True,major_injury=False,minutes=1800,matches=25,growth=0,expected_growth=6)
        self.ys=[y,dict(y,season=2027)]
    def test_duplicate_season(self): self.assertEqual(experimental_loss(self.x,[self.ys[0]]*2)['delta_pa'],0)
    def test_unknown_injury(self): self.assertEqual(experimental_loss(self.x,[dict(self.ys[0],major_injury=None),self.ys[1]])['delta_pa'],0)
    def test_false_coverage(self): self.assertEqual(experimental_loss(self.x,[dict(self.ys[0],coverage_verified=False),self.ys[1]])['delta_pa'],0)
    def test_floor(self): self.assertEqual(experimental_loss(dict(self.x,ca=159),[dict(y,minutes=0,matches=0) for y in self.ys])['delta_pa'],-1)
    def test_existing_larger_loss(self): self.assertEqual(experimental_loss(self.x,self.ys,-5)['delta_pa'],-5)
    def test_young_inactive(self): self.assertEqual(experimental_loss(dict(self.x,age=19),[dict(y,minutes=0,matches=0) for y in self.ys])['delta_pa'],-1)
    def test_inconsistent_activity(self): self.assertEqual(experimental_loss(self.x,[dict(self.ys[0],matches=0),self.ys[1]])['status'],'invalid_activity')
    def test_audit_scope_and_missing(self):
        p=dict(uid=1,reader=10,birth='2007-01-01',name='Test',ca=100,pa=130,position='MC',team=4)
        q=dict(p,uid=2,reader=20,team=5)
        a=dict(game_date='2027-06-21',players=[p,q]); b=dict(game_date='2028-06-21',players=[p,q],injuries=[],activity={10:[[0,0]]})
        z=audit(a,b,{4:{51}},[])
        self.assertEqual(z['counts']['roster'],1);self.assertEqual(z['counts']['explicit_zero_rows_unverified'],1);self.assertEqual(z['actual_new_penalties'],0)
