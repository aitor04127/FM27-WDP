import unittest
from datetime import date
from evaluar_jugables import regular_core,scope_members,SCOPE,preview_rows
from test_cobertura_mundial import player,row
START=date(2027,6,21); END=date(2028,6,21)
def fixtures(n=4):
    return [dict(comp=7,season=2027,date='2028-04-01',home=a,away=b,played=True) for a in range(1,n+1) for b in range(1,n+1) if a!=b]
def inv(fs):
    return [dict(key='7:2027',teams=[dict(team=t,clubs=[{'name':str(t)}]) for t in sorted({f[k] for f in fs for k in ('home','away')})],table_candidates=[])]
class TestScoped(unittest.TestCase):
    def test_scope_size(self):self.assertEqual(len(SCOPE),17)
    def test_excluded(self):self.assertTrue({58,59,6443,6653}.isdisjoint(SCOPE))
    def test_regular(self):self.assertEqual(regular_core(fixtures(),4,START,END)[0],{1,2,3,4})
    def test_extra_team(self):
        f=fixtures()+[dict(fixtures()[0],home=5,away=4),dict(fixtures()[0],home=4,away=5)]
        self.assertEqual(regular_core(f,4,START,END)[0],{1,2,3,4})
    def test_incomplete(self):self.assertFalse(regular_core(fixtures()[:-1],4,START,END)[0])
    def test_unplayed(self):
        f=fixtures();f[0]['played']=False;self.assertFalse(regular_core(f,4,START,END)[0])
    def test_ambiguous(self):self.assertFalse(regular_core(fixtures(5),4,START,END)[0])
    def test_missing_catalog(self):self.assertFalse(scope_members({'fixtures':fixtures()},[],START,END,{7:('test',4)})[0])
    def test_conflicting_table(self):
        f=fixtures();a=inv(f);a[0]['table_candidates']=[dict(team_count=4,teams=[dict(team=t,played=6) for t in (1,2,3,5)])];self.assertFalse(scope_members({'fixtures':f},a,START,END,{7:('test',4)})[0])
    def test_ambiguous_club(self):
        f=fixtures();a=inv(f);a[0]['teams'][0]['clubs']=[];self.assertFalse(scope_members({'fixtures':f},a,START,END,{7:('test',4)})[0])
    def test_recover(self):
        p=player(1,10,2);p['position']='ST';r=row(10,team=2);r['advanced']={};old={'players':[p],'game_date':'2027-06-21'};cur={'players':[p],'league':[r],'injuries':[],'game_date':'2028-06-21'}
        data,summary=preview_rows(old,cur,{2:{7}},{7:{'expected_teams':20}},{'rows':[]});self.assertEqual(len(data['rows']),1);self.assertEqual(summary['exclusive_statuses']['recovered_candidate'],1);self.assertFalse(data['rows'][0]['write_authorized'])
    def generic_preview(self,played,apps=20,minutes=1500):
        p=player(1,10,2);r=row(10,team=2,apps=apps,minutes=minutes);r['advanced']={}
        old={'players':[p],'game_date':'2027-06-21'};cur={'players':[p],'league':[r],'injuries':[],'game_date':'2028-06-21'}
        return preview_rows(old,cur,{2:{7}},{7:{'expected_teams':12,'played_by_team':{2:played}}},{'rows':[]})
    def test_generic_fixture_bound(self):
        d,_=self.generic_preview(25);self.assertEqual(d['rows'][0]['fixture_count'],25)
    def test_generic_split_league_verified_count(self):
        d,_=self.generic_preview(32,apps=26);self.assertEqual(len(d['rows']),1)
    def test_generic_overplayed_matches(self):
        d,s=self.generic_preview(19);self.assertFalse(d['rows']);self.assertEqual(s['exclusive_statuses']['active_sample_exceeds_observed_matches'],1)
    def test_generic_overplayed_minutes(self):
        d,_=self.generic_preview(20,minutes=1801);self.assertFalse(d['rows'])
    def test_no_outside(self):
        p=player(1,10,2);old={'players':[p],'game_date':'2027-06-21'};cur={'players':[p],'league':[],'injuries':[],'game_date':'2028-06-21'};data,_=preview_rows(old,cur,{}, {}, {'rows':[]});self.assertFalse(data['rows'])
if __name__=='__main__':unittest.main()
