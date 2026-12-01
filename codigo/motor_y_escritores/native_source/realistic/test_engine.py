import unittest, tempfile, sqlite3
from dataclasses import replace
from pathlib import Path
from engine import Player,Season,Observation,evaluate,base,rounded
from ledger import Ledger
from cli import plan

class EngineTests(unittest.TestCase):
    p=Player(132,146,19)
    s=Season(2027,7.62,21,1500,.8)
    def test_dani(self): self.assertEqual((evaluate(self.p,self.s).new_ca,evaluate(self.p,self.s).new_pa),(133,148))
    def test_thresholds(self):
        for r,v in [(6.39,(-5,-3)),(6.4,(-3,-2)),(6.6,(-1,-1)),(6.75,(0,0)),(6.95,(1,0)),(7.1,(2,1)),(7.3,(4,2)),(7.5,(6,3))]: self.assertEqual(base(r),v)
    def test_rounding(self): self.assertEqual([rounded(x) for x in [-2.5,-.5,.5,2.5]],[-3,-1,1,3])
    def test_missing_minutes(self): self.assertEqual(evaluate(self.p,replace(self.s,minutes=None)).status,'missing_minutes')
    def test_participation(self):
        for s in [replace(self.s,rated_matches=14),replace(self.s,minutes=899)]: self.assertEqual(evaluate(self.p,s).status,'insufficient')
    def test_neutral(self): self.assertEqual(evaluate(self.p,replace(self.s,rating=6.85)).delta_pa,0)
    def test_level(self): self.assertLessEqual(evaluate(self.p,replace(self.s,level=.5)).delta_pa,evaluate(self.p,replace(self.s,level=1)).delta_pa)
    def test_invalid(self): self.assertEqual(evaluate(Player(150,140,20),self.s).status,'invalid')
    def test_bounds(self):
        for age in [14,19,24,29,33,40]:
            for ca,pa in [(1,1),(100,150),(180,180),(195,200),(200,200)]:
                for r in [5,6.6,6.85,7.1,8.5]:
                    d=evaluate(Player(ca,pa,age),Season(2030,r,40,3000,1,award_pa=2,award_ca=1))
                    self.assertTrue(1<=d.new_ca<=d.new_pa<=200); self.assertTrue(-5<=d.delta_pa<=8); self.assertTrue(-3<=d.delta_ca<=3)
    def test_isolated_vs_sustained(self):
        s=Season(2030,7.8,40,3200,1)
        a=evaluate(self.p,s); b=evaluate(self.p,s,[Observation(2028,7.6,1,1),Observation(2029,7.7,1,1)])
        self.assertGreater(b.delta_pa,a.delta_pa);self.assertLessEqual(b.delta_pa,8)
    def test_missing_history_not_streak(self):
        s=Season(2030,7.8,40,3200,1)
        a=evaluate(self.p,s); b=evaluate(self.p,s,[Observation(2027,8,1,1)])
        self.assertEqual(a,b)
    def test_injury_and_promotion(self):
        s=Season(2030,6.2,40,3200,1); history=[Observation(2029,6.2,1,1)]
        for x in [replace(s,injury=True),replace(s,promoted=True)]: self.assertEqual(evaluate(self.p,x,history).delta_pa,0)
    def test_old_age(self): self.assertEqual(evaluate(Player(110,140,34),Season(2030,5.9,40,3000,1)).delta_pa,0)
    def test_high_pa(self): self.assertEqual(evaluate(Player(190,195,21),Season(2030,8.5,40,3000,1)).delta_pa,0)
    def test_late_bloomer(self):
        s=Season(2030,7.8,40,3200,1); p=Player(140,145,32)
        self.assertEqual(evaluate(p,s).delta_pa,0)
        self.assertGreater(evaluate(p,s,[Observation(2028,7.6,1,1),Observation(2029,7.7,1,1)]).delta_pa,0)
    def test_expected(self):
        s=Season(2030,7.4,40,3200,1)
        self.assertGreater(evaluate(self.p,replace(s,expected=6.6)).delta_pa,evaluate(self.p,replace(s,expected=7.4)).delta_pa)

class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.l=Ledger(Path(self.tmp.name)/'test.sqlite');self.l.configure('a',True,2027);self.l.configure('b',False,2027)
        self.snap={'schema':1,'build':'example','game_date':20270630,'players':[{'uid':1,'name':'Example','age':19,'currentAbility':132,'potentialAbility':146,'positions':['amr'],'club':'Girona'}]}
        self.stats={'schema':1,'build':'example','save_id':'a','game_date':20270630,'players':[{'uid':1,'ca':132,'pa':146,'year':2027,'season_end':20270630,'closed':True,'rating':7.62,'rated_matches':21,'minutes':1500,'level':.8,'expected':6.85}]}
    def tearDown(self): self.l.close();self.tmp.cleanup()
    def test_plan_and_archive(self):
        x=plan(self.snap,self.stats,'a',self.l);self.assertEqual(x['players'][0]['new_pa'],148);self.assertEqual(self.l.rows('a',1),[])
        self.l.archive('a',x['players']);self.assertEqual(len(self.l.history('a',1,2028)),1);self.assertEqual(self.l.rows('a',1)[0]['status'],'preview_not_applied');self.assertEqual(plan(self.snap,self.stats,'a',self.l)['players'][0]['status'],'already_archived')
        with self.assertRaises(sqlite3.IntegrityError): self.l.archive('a',x['players'])
        self.assertEqual(self.l.rows('b',1),[])
    def test_disabled(self):
        self.l.configure('a',False)
        with self.assertRaises(ValueError): plan(self.snap,self.stats,'a',self.l)
        self.l.configure('a',True);self.assertTrue(self.l.enabled('a'))
    def test_date_mismatch(self):
        self.stats['game_date']=20270701
        with self.assertRaises(ValueError): plan(self.snap,self.stats,'a',self.l)
    def test_duplicate_uid(self):
        self.stats['players']*=2
        with self.assertRaises(ValueError): plan(self.snap,self.stats,'a',self.l)
    def test_mismatch(self):
        self.stats['players'][0]['pa']=147
        self.assertEqual(plan(self.snap,self.stats,'a',self.l)['players'][0]['status'],'unmatched_or_changed')
    def test_unclosed(self):
        self.stats['players'][0]['closed']=False
        self.assertEqual(plan(self.snap,self.stats,'a',self.l)['players'][0]['status'],'season_not_verified')
    def test_retroactive(self):
        self.stats['players'][0].update(year=2026,season_end=20260630)
        self.assertEqual(plan(self.snap,self.stats,'a',self.l)['players'][0]['status'],'before_activation')
    def test_missing(self):
        self.stats['players'][0]['minutes']=None
        self.assertEqual(plan(self.snap,self.stats,'a',self.l)['players'][0]['status'],'missing_data')
if __name__=='__main__': unittest.main()
