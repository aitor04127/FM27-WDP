import unittest
from datetime import date
from ligas_jugables import catalog,parse_selection,scoped
from test_cobertura_mundial import player,row

def inputs():
    cur=dict(players=[player(1,10,2),player(2,20,3),player(3,30,4)],league=[row(10),row(20,team=3),row(30,team=4)],fixtures=[dict(comp=c,season=2027,date='2028-01-01',home=h,away=a,played=True) for c,h,a in [(7,2,3),(8,4,5),(65535,2,4)]])
    data={'rows':[dict(uid=u,competition=c,season_start=2027) for u,c in [(1,7),(2,7),(3,8)]]}
    tables=[dict(competition=7,rows=[dict(team=t,club=str(t),played=1,points=1,position=i) for i,t in enumerate((2,3),1)])]
    cat=catalog(cur,tables,{2:[dict(name='Club A')]},{7:dict(database_id=123)},data,date(2027,6,21),date(2028,6,21))
    return cur,data,cat
class Tests(unittest.TestCase):
    def test_never_infer_mode(self):self.assertTrue(all(c['mode']=='UNKNOWN' and not c['write_authorized'] for c in inputs()[2]))
    def test_sentinel(self):self.assertEqual({c['key'] for c in inputs()[2]},{'7:2027','8:2027'})
    def test_counts(self):
        c=inputs()[2][0]; self.assertEqual((c['roster_candidates'],c['valid_sample_team_candidates'],c['original_comparative_candidates']),(2,2,2));self.assertTrue(c['table_candidates'][0]['membership_exact'])
    def test_select(self):self.assertEqual(parse_selection('7:2027',inputs()[2]),{'7:2027'})
    def test_unknown(self):
        with self.assertRaises(ValueError):parse_selection('9:2027',inputs()[2])
    def test_empty(self):
        with self.assertRaises(ValueError):parse_selection('',inputs()[2])
    def test_duplicate(self):
        with self.assertRaises(ValueError):parse_selection('7:2027,7:2027',inputs()[2])
    def test_filter(self):
        c,d,a=inputs(); filtered,r=scoped(c,d,a,{'7:2027'});self.assertEqual([x['uid'] for x in filtered['rows']],[1,2]);self.assertEqual(r['exclusive_statuses']['outside_observed_roster'],1);self.assertFalse(r['write_authorized']);self.assertFalse(r['playable_mode_verified'])
    def test_ambiguous(self):
        c,d,a=inputs();a[1]['teams'].append(dict(team=2));f,r=scoped(c,d,a,{'7:2027','8:2027'});self.assertNotIn(1,[x['uid'] for x in f['rows']]);self.assertEqual(r['exclusive_statuses']['ambiguous_roster_membership'],1)
    def test_wrong_comp(self):
        c,d,a=inputs();d['rows'][0]['competition']=8;f,r=scoped(c,d,a,{'7:2027'});self.assertEqual(r['exclusive_statuses']['in_scope_attribution_held'],1)
    def test_other_team(self):
        c,d,a=inputs();c['league'][2]['team']=2;f,r=scoped(c,d,a,{'7:2027'});self.assertEqual(r['exclusive_statuses']['outside_roster_with_scoped_activity_review'],1)
    def test_gate_held(self):
        c,d,a=inputs();d['rows'].pop(0);f,r=scoped(c,d,a,{'7:2027'});self.assertEqual(r['exclusive_statuses']['in_scope_original_gate_held'],1)
if __name__=='__main__':unittest.main()
