import copy,datetime as dt,unittest
from alcance_inicial import shortlist,confirmed_profile
from perfil_alcance_anual import reuse_profile

class InitialScope(unittest.TestCase):
    def setUp(self):
        self.cid='11111111-2222-4333-8444-555555555555';self.now=dt.date(2026,7,13)
        self.settings=[dict(nation_code=755,division_label='Bundesliga',raw_values=[0,0])]
        self.fs=[dict(comp=1,season=2026,home=a,away=b,date='2026-08-01',played=False) for a in range(4) for b in range(4) if a!=b]
        self.teams={a:[dict(nation_code=755,gender='MEN',slot=0,name=str(a))] for a in range(4)}
        self.comps={1:dict(database_id=136543,name=None)};self.tables=[]
    def go(self):return shortlist(self.settings,self.fs,self.tables,self.teams,self.comps,self.now)
    def test_preseason_no_table(self):
        r=self.go();self.assertEqual(len(r['candidates']),1);self.assertEqual(r['candidates'][0]['table_status'],'TABLE_PENDING_ANNUAL_CHECK');self.assertFalse(r['automatic_division_detection']);self.assertFalse(r['write_authorized'])
    def test_explicit_profile_reuses_ids(self):
        r=self.go();p=confirmed_profile(self.cid,r,['1:2026'],True);self.assertEqual(p['divisions'][0]['database_id'],136543);self.assertFalse(p['write_authorized']);row=dict(r['candidates'][0],key='2:2027');s,h=reuse_profile(p,self.cid,self.settings,[row]);self.assertEqual(set(s),{'2:2027'});self.assertFalse(h)
    def test_never_auto_profile(self):self.assertRaises(ValueError,confirmed_profile,self.cid,self.go(),['1:2026'],False)
    def test_missing_nation(self):
        self.settings.append(dict(nation_code=796,division_label='LaLiga',raw_values=[0,0]));r=self.go();self.assertEqual(r['countries_without_candidates'],[796]);self.assertRaises(ValueError,confirmed_profile,self.cid,r,['1:2026'],True)
    def test_female(self):
        self.teams[0][0]['gender']='WOMEN';self.assertFalse(self.go()['candidates'])
    def test_nonprimary(self):
        self.teams[0][0]['slot']=1;self.assertFalse(self.go()['candidates'])
    def test_unselected(self):
        self.settings=[];self.assertFalse(self.go()['candidates'])
    def test_incomplete_schedule(self):
        self.fs.pop();self.assertFalse(self.go()['candidates'])
    def test_old_season(self):
        for f in self.fs:f['date']='2025-08-01'
        self.assertFalse(self.go()['candidates'])
    def test_table_conflict(self):
        self.tables=[dict(competition=1,rows=[dict(team=t) for t in (0,1,2,9)])];self.assertFalse(self.go()['candidates'])
    def test_exact_table(self):
        self.tables=[dict(competition=1,rows=[dict(team=t,played=0) for t in range(4)])];self.assertEqual(self.go()['candidates'][0]['table_status'],'TABLE_MEMBERSHIP_CANDIDATE')
    def test_duplicate_fixture(self):
        self.fs.append(dict(self.fs[0]));r=self.go();self.assertFalse(r['candidates']);self.assertEqual(r['held']['DUPLICATE_FIXTURE_EVENT'],1)
    def test_future_marked_played(self):
        self.fs[0]['played']=True;self.assertFalse(self.go()['candidates'])
    def test_unknown_played(self):
        self.fs[0]['played']=None;self.assertFalse(self.go()['candidates'])
    def test_table_played_conflict(self):
        self.tables=[dict(competition=1,rows=[dict(team=t,played=1) for t in range(4)])];r=self.go();self.assertFalse(r['candidates']);self.assertEqual(r['held']['TABLE_PLAYED_COUNT_MISMATCH'],1)
    def test_db_collision(self):
        self.fs+= [dict(f,comp=2) for f in self.fs];self.comps[2]=self.comps[1];r=self.go();self.assertFalse(r['candidates']);self.assertEqual(r['held']['AMBIGUOUS_DATABASE_ID'],2)
    def test_invalid_key(self):self.assertRaises(ValueError,confirmed_profile,self.cid,self.go(),['1:2026','1:2026'],True)

if __name__=='__main__':unittest.main()
