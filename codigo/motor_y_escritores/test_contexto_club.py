import unittest
from contexto_club import club_key,contexts,contextual_benchmark,sensitivity

class ClubTests(unittest.TestCase):
    def test_key(self):self.assertEqual(club_key([dict(club_uid=100,slot=0)]),100)
    def test_ambiguous(self):self.assertIsNone(club_key([dict(club_uid=100,slot=0)]*2))
    def test_reserve(self):self.assertIsNone(club_key([dict(club_uid=100,slot=1)]))
    def test_remap_and_rank(self):
        players=[];old_teams={};teams={};members={}
        for i in range(8):
            old_teams[i]=[dict(club_uid=i+100,slot=0)];teams[i+20]=old_teams[i];members[i+20]={51}
            for j in range(16):players.append(dict(uid=1+i*16+j,birth='2000-01-01',ca=80+i,pa=150,team=i))
        c,n=contexts(dict(players=players),old_teams,teams,members)
        self.assertEqual(len(c),8);self.assertEqual(c[20]['relative_rank'],0);self.assertEqual(c[27]['relative_rank'],1);self.assertEqual(c[27]['prior_team'],7)
        self.assertEqual(contexts(dict(players=players[:-1]),old_teams,teams,members)[0],{})
    def setUp(self):
        self.x=dict(ca=100,pa=140,start_pa=140,major_injury=False)
        self.b=dict(delta_pa=3,new_pa=143,new_ca=102,reasons=[],write_authorized=False)
        self.e=dict(shift=.11,context_residual=.35,peer_clubs=5)
    def test_reinforce(self):self.assertEqual(sensitivity(self.x,self.b,self.e)['delta_pa'],4)
    def test_temper(self):self.assertEqual(sensitivity(self.x,self.b,dict(self.e,shift=-.11))['delta_pa'],2)
    def test_small(self):self.assertEqual(sensitivity(self.x,self.b,dict(self.e,shift=.02)),self.b)
    def test_no_new(self):self.assertEqual(sensitivity(self.x,dict(self.b,delta_pa=0),self.e)['delta_pa'],0)
    def test_injury(self):self.assertEqual(sensitivity(dict(self.x,major_injury=True),self.b,self.e),self.b)
    def test_pa_changed(self):self.assertEqual(sensitivity(dict(self.x,start_pa=143),self.b,self.e),self.b)
    def test_no_reinforce_weak(self):self.assertEqual(sensitivity(self.x,self.b,dict(self.e,context_residual=.1)),self.b)
    def test_negative(self):
        b=dict(self.b,delta_pa=-2,new_pa=138)
        self.assertEqual(sensitivity(self.x,b,dict(self.e,shift=-.1,context_residual=-.3))['delta_pa'],-3)
    def test_cap(self):self.assertEqual(sensitivity(dict(self.x,pa=180,start_pa=180),dict(self.b,new_pa=183),self.e)['delta_pa'],3)
    def test_ca_floor(self):
        x=dict(self.x,ca=139);b=dict(self.b,new_ca=139,delta_pa=-1,new_pa=139)
        self.assertEqual(sensitivity(x,b,dict(self.e,shift=-.1,context_residual=-.3)),b)
    def test_no_context(self):self.assertIsNone(contextual_benchmark(dict(team=0),[],{}))
    def test_context_peers(self):
        x=dict(uid=1,team=0,competition=51,position='MC',age_start=23,start_ca=110,league_rating=7.1,goals90=.1,assists90=.2)
        ctx={i:dict(relative_rank=.5 if i<5 else 1) for i in range(9)}
        group=[dict(x,uid=100+i*4+j,team=i,league_rating=6.7 if i<5 else 7.1) for i in range(1,9) for j in range(4)]
        e=contextual_benchmark(x,group,ctx);self.assertIsNotNone(e);self.assertEqual(e['peer_clubs'],4);self.assertGreater(e['shift'],.1)
