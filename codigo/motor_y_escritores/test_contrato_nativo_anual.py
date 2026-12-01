import copy
import json
import unittest
from pathlib import Path
from contrato_nativo_anual import compact_plan
from transaccion_anual import native_digest, prepare, ordered
from test_transaccion_anual import fixture
from registro_0980 import load_evidence

class CompactPlanTests(unittest.TestCase):
    def test_arbitrary_session(self):
        f=fixture(n=7,year=2033); f[1]['loads']=f[2]['saves_loaded']=5
        plan=compact_plan(*f)
        self.assertEqual((plan['date'],plan['loads'],len(plan['baseline']),len(plan['changes'])),(20330625,5,7,7))
        self.assertFalse(plan['write_authorized'])
        self.assertFalse(plan['native_save_identity_verified'])
        self.assertEqual(plan['scope'],'ANNUAL_PA_PREFLIGHT_ONLY')
    def test_multi_batch_single_baseline(self):
        f=fixture(n=600,year=2031); saved=copy.deepcopy(f)
        plan=compact_plan(*f); p,ms,after=prepare(*f)
        self.assertEqual(len(plan['baseline']),600)
        self.assertEqual(len(plan['changes']),600)
        self.assertEqual(len(ms),3)
        self.assertEqual(plan['expected_sha'],native_digest(ordered(after)))
        self.assertLess(len(json.dumps(plan)),len(json.dumps(ms)))
        self.assertEqual(f,saved)
    def test_unicode_and_sha(self):
        f=fixture();f[2]['players'][0]['name']='José Álvarez'
        plan=compact_plan(*f); h=plan.pop('plan_sha')
        self.assertEqual(h,native_digest(plan))
        self.assertIn('José',json.dumps(plan,ensure_ascii=False))
    def test_same_target_dedup(self):
        f=fixture(n=257);f[3][-1]=f[3][0]
        with self.assertRaises(ValueError):compact_plan(*f)
    def test_ca_guard(self):
        f=fixture();f[3][0]['new_ca']=101
        with self.assertRaises(ValueError):compact_plan(*f)
    def test_lower_limit_unchanged(self):
        f=fixture();f[3][0]['new_pa']=144
        with self.assertRaises(ValueError):compact_plan(*f)
    def test_stale_guard(self):
        f=fixture();f[3][0]['pa']=151
        with self.assertRaises(ValueError):compact_plan(*f)
    def test_historical_target_dataset(self):
        evidence=Path(__file__).parent/'evidencia'
        batch,_=load_evidence(evidence/'escritura.json',evidence/'recarga.json')
        ts=batch['targets']; f=list(fixture(len(ts)))
        f[2]['players']=[dict(uid=t['uid'],currentAbility=t['ca'],potentialAbility=t['pa'],dateOfBirth=dict(year=t['birth']//10000,month=t['birth']//100%100,day=t['birth']%100)) for t in ts]
        f[3]=ts
        plan=compact_plan(*f); _,_,after=prepare(*f)
        self.assertEqual(plan['expected_sha'],native_digest(ordered(after)))
        self.assertEqual(len(plan['changes']),184)
    def test_float_rejected_by_wire_contract(self):
        f=fixture();f[2]['players'][0]['rating']=7.2
        with self.assertRaises(ValueError):compact_plan(*f)
    def test_native_candidate_no_write_entry(self):
        src=(Path(__file__).parent/'native_source/crates/wdp-annual-preflight/src/main.rs').read_text()
        self.assertIn('Process::open_read(',src)
        for forbidden in ('open_read_write','write_field_if','allow_unknown_build','s.revert('):
            self.assertNotIn(forbidden,src)
        self.assertIn('p.woman==Some(false)',src)

if __name__=='__main__':unittest.main()
