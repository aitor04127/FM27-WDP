import copy, unittest
from motor_avanzado import run,evaluate,enhanced,medical,metric
from motor_inteligencia import benchmark

def player(uid=1,position='ST',rating=6.9):
 return dict(uid=uid,competition=1,position=position,age_start=21,age=22,ca=130,pa=160,start_ca=130,start_pa=160,baseline_pa_verified=True,season=2028,league_rating=rating,league_matches=32,league_minutes=2700,fixture_count=38,goals90=.5,assists90=.2,major_injury=False,prior_comparable=[],competition_confirmed=False,season_closed=False,identity_verified=False,advanced_verified=True,advanced={'expected_goals_per_90':.5,'expected_assists_per_90':.2})
def comparison():return dict(residual=-.6,performance_percentile=1,rating_percentile=1,peer_count=30,effective_peers=25,age_range=2,ca_range=12,potential_residual=-.6)
def injury(**kwargs):return dict(verified=True,coverage_complete=True,season=2028,days_out=280,major_episodes=2,prior_major_seasons=2,post_minutes=1000,post_residual=-.5,pre_residual=.2)|kwargs
class Advanced(unittest.TestCase):
 def setUp(self):self.x=player(rating=6.3);self.b=comparison()
 def go(self):return evaluate(self.x,self.b,145)
 def test_bad_season(self):self.assertLess(self.go()['delta_pa'],0)
 def test_repeated_bad(self):
  old=self.go()['delta_pa'];self.x['prior_comparable']=[dict(season=2027,verified=True,percentile=1,residual=-.6,minutes=2700,strength=145)];self.assertLess(self.go()['delta_pa'],old)
 def test_injury_unverified(self):self.x.update(major_injury=True,medical=injury(verified=False));self.assertEqual(self.go()['delta_pa'],0)
 def test_recovered(self):self.x.update(major_injury=True,medical=injury(post_residual=.15));self.assertEqual(self.go()['delta_pa'],0)
 def test_not_enough_recovery(self):self.x.update(major_injury=True,medical=injury(post_minutes=500));self.assertEqual(self.go()['delta_pa'],0)
 def test_recurrent_decline(self):self.x.update(major_injury=True,medical=injury(),ca=126);r=self.go();self.assertEqual(r['delta_pa'],-6);self.assertEqual(r['delta_ca'],0)
 def test_no_double_count(self):self.x.update(major_injury=True,medical=injury(),ca=126,pa=157);self.assertEqual(self.go()['delta_pa'],-3)
 def test_natural_ca_decline(self):self.x['ca']=125;self.assertEqual(self.go()['delta_ca'],0)
 def test_sport_pa_already_reduced(self):self.x['pa']=155;self.assertEqual(self.go()['delta_pa'],0)
 def test_wrong_season(self):self.x.update(major_injury=True,medical=injury(season=2027));self.assertEqual(self.go()['delta_pa'],0)
 def test_missing_medical(self):self.x.update(major_injury=True,medical={'verified':True});self.assertEqual(self.go()['delta_pa'],0)
 def test_invalid_medical(self):self.x.update(major_injury=True,medical=injury(days_out=999));self.assertEqual(self.go()['delta_pa'],0)
 def test_floor(self):self.x.update(ca=130,pa=130);self.assertEqual(self.go()['new_pa'],130)
 def test_no_authorization(self):self.assertFalse(self.go()['write_authorized'])
 def test_recovered_unknown_cohort(self):self.x.update(major_injury=True,medical=injury(post_residual=.1));self.assertEqual(medical(self.x)['status'],'medical_recovered')
 def test_position_metrics(self):
  x=player(position='GK');group=[player(i,position='GK') for i in range(2,42)];x['advanced']={'save_percent':90};
  for y in group:y['advanced']={'save_percent':65}
  b=benchmark(x,group);new=enhanced(x,group,b);self.assertGreater(new['performance_percentile'],b['performance_percentile']);self.assertEqual(new['advanced_percentiles'],{'save_percent':100.0})
 def test_missing_metric_neutral(self):
  x=player();group=[player(i) for i in range(2,42)];x['advanced_verified']=False;b=benchmark(x,group);self.assertEqual(enhanced(x,group,b)['performance_percentile'],b['performance_percentile'])
 def test_coverage_gate(self):
  x=player();group=[player(i) for i in range(2,42)];
  for y in group[:30]:y['advanced_verified']=False
  self.assertEqual(enhanced(x,group,benchmark(x,group))['advanced_weight'],0)
 def test_expectations_only_baseline_pa(self):
  x=player();group=[player(i) for i in range(2,42)];x['baseline_pa_verified']=False;self.assertIsNone(enhanced(x,group,benchmark(x,group))['potential_residual'])
 def test_expectations_available(self):
  x=player(rating=6.3);group=[player(i) for i in range(2,42)];self.assertAlmostEqual(enhanced(x,group,benchmark(x,group))['potential_residual'],-.6)
 def test_invalid_percent(self):self.x['advanced']={'save_percent':101};self.assertIsNone(metric(self.x,'save_percent'))
 def test_duplicate(self):self.assertRaises(ValueError,run,{'rows':[self.x,self.x]})
 def test_full_population(self):
  rows=[self.x]+[player(i) for i in range(2,42)];r=run({'rows':rows});self.assertEqual(len(r['rows']),41);self.assertTrue(all(not y['write_authorized'] for y in r['rows']));self.assertFalse(r['write_authorized'])
 def test_minutes_held(self):self.x['league_minutes']=100;r=run({'rows':[self.x]+[player(i) for i in range(2,42)]});self.assertEqual(r['rows'][0]['status'],'held_insufficient_comparison')
if __name__=='__main__':unittest.main()
