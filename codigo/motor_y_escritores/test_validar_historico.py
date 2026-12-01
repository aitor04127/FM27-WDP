import unittest
from types import SimpleNamespace as N
from test_avanzado import player
from validar_historico import experiment, archive_summary
class Validation(unittest.TestCase):
 def test_no_authorization_and_no_input_mutation(self):
  rows=[player(i,position='GK') for i in range(1,42)]
  for x in rows:x.update(advanced_verified=False,advanced={'save_percent':70})
  rows[0]['advanced']['save_percent']=98
  r=experiment({'rows':rows,'inactivity_candidates':[]})
  self.assertFalse(r['write_authorized']);self.assertFalse(r['native_save_identity_verified']);self.assertTrue(all(not x['advanced_verified'] for x in rows));self.assertEqual(r['evaluated'],41);self.assertEqual(r['with_advanced_weight'],41);self.assertEqual(r['status'],'COUNTERFACTUAL_NOT_VERIFIED')
 def test_empty(self):
  r=experiment({'rows':[],'inactivity_candidates':[]});self.assertEqual(r['evaluated'],0);self.assertEqual(r['changed_proposals'],0)
 def test_history_unverified(self):
  p=dict(uid=1,reader=5,birth='2005-01-01',ca=100,pa=130,name='test')
  def row(u):return N(player_uid=u,kind=N(name='LEAGUE'),season_year=2027,competition_reference=1,team_id=2,club_name='club',minutes=1000,rated_appearances=16,average_rating=7.1,goals=2,assists=3)
  r=archive_summary([row(5),row(99)],{'players':[p]},[1]);self.assertEqual(r['unique_league_players'],1);self.assertEqual(r['counts']['unmatched_rows'],1);self.assertFalse(r['prior_history_enabled']);self.assertFalse(r['year_semantics_verified']);self.assertEqual(r['samples'][0]['rows'][0]['candidate_year'],2027)
if __name__=='__main__':unittest.main()
