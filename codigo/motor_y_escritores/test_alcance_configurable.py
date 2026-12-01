import unittest
from datetime import date
from alcance_configurable import known_selection,parse_selection,resolve,scoped_preview
from comparar import SAVES
from test_cobertura_mundial import player,row
START=date(2030,6,21); END=date(2031,6,21)
def fixture(c=901,y=2030,teams=(1,2,3,4)):
    return [dict(comp=c,season=y,date='2031-04-01',home=a,away=b,played=True) for a in teams for b in teams if a!=b]
def inv(c=901,y=2030,teams=(1,2,3,4)):
    return dict(key=f'{c}:{y}',name_candidate='test',teams=[dict(team=t,clubs=[{'name':str(t)}]) for t in teams],table_candidates=[])
def known():
    return ({'sha':SAVES[0][1],'game_date':SAVES[0][2]},{'sha':SAVES[2][1],'game_date':SAVES[2][2]})
class ScopeTests(unittest.TestCase):
    def test_exact_profile(self):self.assertEqual(len(known_selection(*known())),17)
    def test_changed_hash(self):
        a,b=known();b['sha']='other';self.assertIsNone(known_selection(a,b))
    def test_changed_date(self):
        a,b=known();b['game_date']='2028-06-22';self.assertIsNone(known_selection(a,b))
    def test_parse(self):self.assertEqual(parse_selection('901:2030:4',[inv()]),{'901:2030':('test',4)})
    def test_empty(self):
        with self.assertRaises(ValueError):parse_selection('',[inv()])
    def test_duplicate_comp(self):
        with self.assertRaises(ValueError):parse_selection('901:2030:4,901:2031:4',[inv(),inv(y=2031)])
    def test_unknown(self):
        with self.assertRaises(ValueError):parse_selection('999:2030:4',[inv()])
    def test_invalid_size(self):
        with self.assertRaises(ValueError):parse_selection('901:2030:5',[inv()])
    def test_new_year_and_id(self):
        m,d=resolve({'fixtures':fixture()},[inv()],{'901:2030':('test',4)},START,END)
        self.assertEqual(set(m),{1,2,3,4});self.assertEqual(d[901]['season_start'],2030);self.assertFalse(d[901]['season_closure_verified'])
    def test_nonselected(self):
        m,d=resolve({'fixtures':fixture()+fixture(c=902,teams=(5,6,7,8))},[inv(),inv(c=902,teams=(5,6,7,8))],{'901:2030':('test',4)},START,END);self.assertNotIn(5,m)
    def test_missing_date(self):
        fs=fixture();fs[0]['date']=None;m,d=resolve({'fixtures':fs},[inv()],{'901:2030':('test',4)},START,END);self.assertFalse(m);self.assertEqual(d[901]['status'],'undated_fixture')
    def test_overlap(self):
        fs=fixture()+fixture(c=902,teams=(4,5,6,7));m,d=resolve({'fixtures':fs},[inv(),inv(c=902,teams=(4,5,6,7))],{'901:2030':('test',4),'902:2030':('test',4)},START,END);self.assertFalse(m);self.assertEqual(d[902]['status'],'overlapping_selected_competitions')
    def test_table_conflict(self):
        a=inv();a['table_candidates']=[dict(team_count=4,teams=[dict(team=t,played=6) for t in (1,2,3,5)])];m,d=resolve({'fixtures':fixture()},[a],{'901:2030':('test',4)},START,END);self.assertFalse(m);self.assertEqual(d[901]['status'],'table_conflict')
    def test_unplayed(self):
        fs=fixture();fs[1]['played']=False;m,d=resolve({'fixtures':fs},[inv()],{'901:2030':('test',4)},START,END);self.assertFalse(m)
    def test_empty_preview(self):
        old={'players':[],'game_date':'2030-06-21'};cur={'players':[],'game_date':'2031-06-21','fixtures':fixture(),'league':[],'injuries':[]};r=scoped_preview(old,cur,[inv()],{'901:2030':('test',4)},{'rows':[]});self.assertFalse(r['write_authorized']);self.assertEqual(r['annual']['summary']['evaluated'],0)
if __name__=='__main__':unittest.main()
