import copy
import unittest
from unittest.mock import patch
import test_puente_preflight_anual as bridge
from wdp_safety_0982 import UnifiedWorker
from wdp_menu_adapter import Worker

class Pipeline(unittest.TestCase):
    def setUp(self):
        self.f=bridge.Bridge('test_registered_plan');self.f.setUp();self.addCleanup(self.f.tearDown)
        self.w=UnifiedWorker(self.f.root)
        self.w.trial={'targets':[],'season':2027}
        self.w.cached=(None,self.f.result)
        self.w.preflight_inputs=(self.f.snap,self.f.cur,self.f.base)
    def tick(self,reader=None):
        with patch.object(Worker,'__call__',return_value={'status':'PREVIEW_CACHED','write_authorized':False}),patch('wdp_safety_0982.assess',return_value={'status':'BLOCKED_PRODUCTION_READ_ONLY','write_authorized':False}):
            return self.w(self.f.reg,None,None,reader or (lambda:copy.deepcopy(self.f.snap)),self.f.state)
    def test_prepare_from_preview(self):
        r=self.tick();p=r['annual_preflight'];self.assertEqual(p['status'],'PREFLIGHT_PLAN_ONLY');self.assertEqual(p['target_count'],1);self.assertNotIn('plan',p);self.assertFalse(p['write_authorized']);self.assertEqual(p['plan_sha'],self.w.annual_plan['plan_sha'])
    def test_snapshot_changed_clears_plan(self):
        self.tick();s=copy.deepcopy(self.f.snap);s['players'][0]['potentialAbility']=131
        self.assertEqual(self.tick(lambda:s)['annual_preflight']['status'],'BLOCKED_PREFLIGHT_ERROR');self.assertIsNone(self.w.annual_plan)
    def test_no_targets(self):
        from motor_equilibrio import stats
        self.f.row.update(new_pa=130,delta_pa=0);self.f.result['annual']['summary']['delta_pa']=stats([self.f.row])['delta_pa']
        self.assertEqual(self.tick()['annual_preflight']['status'],'NO_PREFLIGHT_TARGETS_NOT_APPLIED');self.assertIsNone(self.w.annual_plan)
    def test_no_preview_clears_plan(self):
        self.tick()
        with patch.object(Worker,'__call__',return_value={'status':'WAITING_MANUAL_SCOPE','write_authorized':False}):
            self.w(self.f.reg,None,None,None,self.f.state)
        self.assertIsNone(self.w.annual_plan)

    def test_not_due_never_calls_engine(self):
        self.tick()
        with patch('wdp_safety_0982.assess_date',return_value={'status':'WAITING_FIRST_ANNUAL_DATE','due_date':'2029-06-20'}),patch.object(Worker,'__call__') as engine:
            r=self.w(self.f.reg,None,None,None,self.f.state)
        engine.assert_not_called();self.assertIsNone(self.w.annual_plan);self.assertIsNone(self.w.preflight_inputs)
        self.assertEqual(r['annual_schedule']['due_date'],'2029-06-20');self.assertFalse(r['write_authorized'])
