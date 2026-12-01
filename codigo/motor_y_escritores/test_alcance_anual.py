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
    def test_leap(self):self.assertEqual(previous_year(date(2032,2,29)),date(2031,2,28))
