import unittest
from recuperar_jugables import recovered, decisions, experiment
from test_diagnosticar_archivos import player,row

def get(archive,old_rows=(),cur_rows=(),members=None,base=(),prior=None):
    p=dict(player(),position='MC');old=dict(players=[p if prior is None else prior],league=list(old_rows),game_date='2027-06-21');cur=dict(players=[p],league=list(cur_rows),injuries=[],game_date='2028-06-21')
    return recovered(old,cur,archive,{2:{16}} if members is None else members,{16:{'expected_teams':18}},base)[0]

def peer(uid,c,age=24,ca=100,pos='MC',rating=6.9):
    return dict(uid=uid,competition=c,position=pos,start_ca=ca,ca=ca,pa=140,age=age+1,age_start=age,league_matches=30,league_minutes=2400,fixture_count=34,league_rating=rating,goals90=.1,assists90=.1,major_injury=False,prior_comparable=[],advanced={},season=2028)

class TestRecovery(unittest.TestCase):
    def test_exact(self):
        r=get([row()])[0];self.assertEqual(r['source'],'archive_unverified');self.assertFalse(r['write_authorized']);self.assertEqual(r['advanced'],{})
    def test_duplicate(self):self.assertFalse(get([row(),row()]))
    def test_unknown(self):self.assertFalse(get([row(comp=65535)]))
    def test_wrong_team(self):self.assertFalse(get([row(team=5)]))
    def test_wrong_year(self):self.assertFalse(get([row(year=2026)]))
    def test_active(self):self.assertFalse(get([row()],cur_rows=[row()]))
    def test_existing(self):self.assertFalse(get([row()],base=[{'uid':1}]))
    def test_prior(self):self.assertFalse(get([row()],old_rows=[row()]))
    def test_transfer(self):self.assertFalse(get([row(),row(team=3,rated=2,minutes=100)]))
    def test_maximum(self):self.assertFalse(get([row(rated=35,minutes=3100)]))
    def test_outside(self):self.assertFalse(get([row()],members={}))
    def test_birth(self):self.assertFalse(get([row()],prior=dict(player(),birth='2001-01-01')))
    def test_pool(self):
        rs=[peer(i,6400,pos='DC') for i in range(40)]+[peer(100,6400)]+[peer(200+i,6401) for i in range(40)]
        a,_=decisions(rs);b,_=decisions(rs,True);self.assertNotIn(100,{r['uid'] for r in a});self.assertEqual(next(r for r in b if r['uid']==100)['peer_mode'],'same_tier_fallback');self.assertEqual(experiment(rs,[])['fallback_changed_existing'],0)
    def test_no_other_tier(self):
        rs=[peer(i,6400,pos='DC') for i in range(40)]+[peer(100,6400)]+[peer(200+i,6026) for i in range(40)]
        b,_=decisions(rs,True);self.assertNotIn(100,{r['uid'] for r in b})
    def test_no_other_role(self):
        rs=[peer(i,6400,pos='DC') for i in range(40)]+[peer(100,6400)]+[peer(200+i,6401,pos='DC') for i in range(40)]
        b,_=decisions(rs,True);self.assertNotIn(100,{r['uid'] for r in b})
    def test_duplicate_uid(self):
        with self.assertRaises(ValueError):decisions([peer(1,6400),peer(1,6401)])
if __name__=='__main__':unittest.main()
