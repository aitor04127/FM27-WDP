import unittest
from inteligencia_historica import past_pool, observations, simulate
from test_recuperar_jugables import peer
from test_diagnosticar_archivos import player,row

def states(n=1):
    p=[dict(player(i+1,2,i+10),position='MC') for i in range(n)]
    q=[dict(x) for x in p]
    h=[row(reader=x['reader'],year=2026,comp=16,rating=7.1 if i==0 else 6.8,minutes=2400,rated=30) for i,x in enumerate(p)]
    old=dict(players=p,league=[dict(x,slot=0) for x in h],game_date='2027-06-21')
    cur=dict(players=q,game_date='2028-06-21')
    return old,cur,h

def current(uid=1,**kw):
    return dict(peer(uid,16,rating=7.3),season_start=2027,**kw)

class HistoricalTests(unittest.TestCase):
    def test_active(self):
        a,b,h=states();p,c=past_pool(a,b,[],h);self.assertEqual(len(p),1);self.assertEqual(p[0]['source'],'prior_active_crossmatch')
    def test_archive(self):
        a,b,h=states();a['league']=[];p,c=past_pool(a,b,h,h);self.assertEqual(p[0]['source'],'prior_archive_crossmatch')
    def test_no_source(self):
        a,b,h=states();a['league']=[];self.assertFalse(past_pool(a,b,[],h)[0])
    def test_duplicates(self):
        a,b,h=states();self.assertFalse(past_pool(a,b,[],h+h)[0])
    def test_year(self):
        a,b,h=states();self.assertFalse(past_pool(a,b,[],[dict(h[0],year=2027)])[0])
    def test_wrong_comp(self):
        a,b,h=states();self.assertFalse(past_pool(a,b,[],[dict(h[0],comp=65535)])[0])
    def test_wrong_team(self):
        a,b,h=states();self.assertFalse(past_pool(a,b,[],[dict(h[0],team=99)])[0])
    def test_wrong_rating(self):
        a,b,h=states();self.assertFalse(past_pool(a,b,[],[dict(h[0],rating=7.4)])[0])
    def test_wrong_birth(self):
        a,b,h=states();b['players'][0]['birth']='2001-01-01';self.assertFalse(past_pool(a,b,[],h)[0])
    def test_small_sample(self):
        a,b,h=states();p,_=past_pool(a,b,[],h);self.assertFalse(observations(p,[current()],a,b)[0])
    def test_observation(self):
        a,b,h=states(45);p,_=past_pool(a,b,[],h);o,_=observations(p,[current()],a,b);self.assertIn(1,o);self.assertFalse(o[1]['verified']);self.assertEqual(o[1]['ca_proxy'],'end_of_prior_season')
    def test_transfer(self):
        a,b,h=states(45);p,_=past_pool(a,b,[],h);b['players'][0]['team']=99;self.assertFalse(observations(p,[current()],a,b)[0])
    def test_role_change(self):
        a,b,h=states(45);p,_=past_pool(a,b,[],h);self.assertFalse(observations(p,[dict(current(),position='DC')],a,b)[0])
    def test_same_signature(self):
        a,b,h=states(45);p,_=past_pool(a,b,[],h);r=dict(current(),league_rating=7.1,goals90=4*90/2400,assists90=3*90/2400);self.assertFalse(observations(p,[r],a,b)[0])
    def test_no_history_no_change(self):
        rs=[peer(i+1,16) for i in range(45)];r=simulate(rs,{});self.assertEqual(r['changed'],0);self.assertFalse(r['write_authorized'])
    def test_repeat_bad_and_good(self):
        rs=[peer(i+1,16) for i in range(45)];rs[0]['league_rating']=6.4;rs[1]['league_rating']=7.5
        o={1:dict(season=2027,percentile=0,residual=-.5,minutes=2400,verified=False),2:dict(season=2027,percentile=100,residual=.5,minutes=2400,verified=False)}
        r=simulate(rs,o);changes={x['uid']:x for x in r['examples']};self.assertLess(changes[1]['historical_pa'],changes[1]['control_pa']);self.assertGreater(changes[2]['historical_pa'],changes[2]['control_pa']);self.assertFalse(o[1]['verified']);self.assertFalse(changes[1]['prior']['verified'])
if __name__=='__main__':unittest.main()
