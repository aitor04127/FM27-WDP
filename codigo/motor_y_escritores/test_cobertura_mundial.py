import unittest
from cobertura_mundial import audit, fixture_candidates
from datetime import date

def player(u,r,team=2):return dict(uid=u,reader=r,birth='2000-01-01',ca=100,pa=130,name=str(u),team=team,position='MC')
def row(r,**kw):return dict(dict(reader=r,team=2,slot=0,apps=20,minutes=1500,rated=20,goals=3,assists=4,rating=7.1,year=2026,comp=7),**kw)
def states(rows=None,prev=None,archive=None,prepared=None,activity=None):
    old=dict(players=[player(1,10)] if prev is None else prev,league=[row(10)],game_date='2027-06-21')
    cur=dict(players=[player(1,20)],league=[row(20)] if rows is None else rows,game_date='2028-06-21',fixtures=[],activity=activity or {})
    return audit(old,cur,[row(20)] if archive is None else archive,{'rows':prepared or []})
class Tests(unittest.TestCase):
    def test_calendar_gate(self):self.assertEqual(states()['exclusive_statuses'],{'valid_sample_calendar_or_other_gate':1})
    def test_new(self):self.assertEqual(states(prev=[])['exclusive_statuses'],{'valid_sample_no_baseline':1})
    def test_multiple(self):self.assertEqual(states(rows=[row(20),row(20,team=3)])['exclusive_statuses'],{'valid_sample_multiple_rows_need_attribution':1})
    def test_reserve(self):self.assertEqual(states(rows=[row(20,slot=1)])['exclusive_statuses'],{'valid_sample_other_team_or_slot':1})
    def test_inactive(self):self.assertEqual(states(rows=[],activity={20:[[0,0]]})['overlapping_flags']['explicit_zero_observed_activity_not_verified'],1)
    def test_other_activity(self):self.assertEqual(states(rows=[],activity={20:[[3,90]]})['overlapping_flags']['positive_other_official_activity_possible'],1)
    def test_small_sample(self):self.assertEqual(states(rows=[row(20,rated=2)])['exclusive_statuses'],{'no_valid_league_sample':1})
    def test_history(self):
        r=states(prepared=[dict(uid=1,season_start=2027,competition=7,league_rating=7.3,league_minutes=1500)])
        self.assertEqual(r['historical_overlap'],{'same_team_competition_year_candidate':1});self.assertEqual(r['trend_summary']['up'],1);self.assertFalse(r['prior_history_enabled']);self.assertFalse(r['write_authorized'])
    def test_unknown_comp(self):
        r=states(archive=[row(20,comp=65535)],prepared=[dict(uid=1,season_start=2027,competition=7)])
        self.assertEqual(r['historical_overlap'],{'unknown_prior_competition':1})
    def test_duplicate_history(self):
        r=states(archive=[row(20),row(20)],prepared=[dict(uid=1,season_start=2027,competition=7)])
        self.assertEqual(r['historical_overlap'],{'no_crossmatched_prior':1})
    def test_fixture_sentinel(self):self.assertEqual(dict(fixture_candidates({'fixtures':[dict(comp=65535,season=2027)]},date(2027,6,21),date(2028,6,21))),{})
if __name__=='__main__':unittest.main()
