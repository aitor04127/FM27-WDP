import unittest
from datetime import date
from alcance_anual import resolve_annual, previous_year
from test_alcance_configurable import inv, fixture, START, END

class AnnualScope(unittest.TestCase):
    def setUp(self):
        self.fs=fixture();self.r=inv();self.sel={'901:2030':('test',4)}
        for t in self.r['teams']:t['clubs'][0].update(nation_code=755,gender='MEN',slot=0)
        self.r['table_candidates']=[dict(team_count=4,teams=[dict(team=t,played=3) for t in (1,2,3,4)])]
        for f in self.fs[6:]:f.update(date='2031-07-01',played=False)
        from collections import Counter
        counts=Counter(t for f in self.fs if f['played'] for t in (f['home'],f['away']))
        for t in self.r['table_candidates'][0]['teams']:t['played']=counts[t['team']]
    def run_scope(self,nations={755}):return resolve_annual({'fixtures':self.fs},[self.r],self.sel,START,END,nations)
    def test_open_league(self):
        m,d=self.run_scope();self.assertEqual(set(m),{1,2,3,4});self.assertTrue(d[901]['open_schedule']);self.assertFalse(d[901]['rolling_period_verified']);self.assertEqual(sum(d[901]['played_by_team'].values()),12)
    def test_female(self):
        self.r['teams'][0]['clubs'][0]['gender']='WOMEN';self.assertFalse(self.run_scope()[0])
    def test_unselected(self):self.assertFalse(self.run_scope({771})[0])
    def test_youth_slot(self):
        self.r['teams'][0]['clubs'][0]['slot']=1;self.assertFalse(self.run_scope()[0])
    def test_table_required(self):
        self.r['table_candidates']=[];self.assertFalse(self.run_scope()[0])
    def test_table_conflict(self):
        self.r['table_candidates'].append(dict(team_count=4,teams=[dict(team=t) for t in (1,2,3,5)]));self.assertFalse(self.run_scope()[0])
    def test_missing_schedule(self):
        self.fs.pop();self.assertFalse(self.run_scope()[0])
    def test_old_aggregate(self):
        self.fs[0]['date']='2030-06-20';self.assertFalse(self.run_scope()[0])
    def test_future_marked_played(self):
        self.fs[-1]['played']=True;self.assertFalse(self.run_scope()[0])
    def test_duplicate_event(self):
        self.fs.append(dict(self.fs[0]));m,d=self.run_scope();self.assertFalse(m);self.assertEqual(d[901]['status'],'duplicate_fixture_event')
    def test_unknown_played(self):
        self.fs[0]['played']=None;m,d=self.run_scope();self.assertFalse(m);self.assertEqual(d[901]['status'],'invalid_fixture_identity_or_status')
    def test_invalid_team(self):
        self.fs.append(dict(self.fs[0],home=-1));self.assertFalse(self.run_scope()[0])
    def test_self_match(self):
        self.fs.append(dict(self.fs[0],away=self.fs[0]['home']));self.assertFalse(self.run_scope()[0])
    def test_table_played_mismatch(self):
        self.r['table_candidates'][0]['teams'][0]['played']+=1;m,d=self.run_scope();self.assertFalse(m);self.assertEqual(d[901]['status'],'table_played_count_mismatch')
    def test_table_played_missing(self):
        del self.r['table_candidates'][0]['teams'][0]['played'];self.assertFalse(self.run_scope()[0])
    def test_table_duplicate_row(self):
        self.r['table_candidates'][0]['teams'].append(dict(self.r['table_candidates'][0]['teams'][0]));self.assertFalse(self.run_scope()[0])
    def test_two_seasons_same_competition(self):
        self.sel['901:2031']=('other',4)
        with self.assertRaises(ValueError):self.run_scope()
    def test_leap(self):self.assertEqual(previous_year(date(2032,2,29)),date(2031,2,28))

class ScopeCoverage(unittest.TestCase):
    def test_full_candidates_not_native_proof(self):
        from integrado_0969 import scope_coverage
        r=scope_coverage([{'nation_code':755}],{'1:2026':('test',4)},{1:dict(status='annual_membership_candidate',nation_code=755)},[])
        self.assertEqual(r['status'],'SCOPE_CANDIDATES_COVER_CONFIRMED_PROFILE');self.assertFalse(r['division_scope_verified'])
    def test_missing_country_and_held(self):
        from integrado_0969 import scope_coverage
        r=scope_coverage([{'nation_code':755},{'nation_code':796}],{'1:2026':('test',4)},{1:dict(status='annual_membership_candidate',nation_code=755)},[{'database_id':12}])
        self.assertEqual((r['selected'],r['available'],r['held'],r['missing_country_candidates']),(2,1,1,[796]));self.assertEqual(r['status'],'SCOPE_PARTIAL_OR_UNAVAILABLE')
    def test_table_held(self):
        from integrado_0969 import scope_coverage
        r=scope_coverage([{'nation_code':755}],{'1:2026':('test',4)},{1:dict(status='table_played_count_mismatch')},[])
        self.assertEqual(r['held_competitions'],[dict(competition=1,reason='table_played_count_mismatch')]);self.assertEqual(r['available'],0)
