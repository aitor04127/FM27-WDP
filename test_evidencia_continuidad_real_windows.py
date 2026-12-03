"""Checks archived Windows reports, not a replay of the native game or observer."""
import gzip
import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parent / 'evidencia/continuidad_real_windows_20261203'


class WindowsContinuityEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.early = json.loads(gzip.decompress((ROOT / 'enlace_temprano.json.gz').read_bytes()))
        cls.final = json.loads(gzip.decompress((ROOT / 'continuidad_final.json.gz').read_bytes()))

    def test_exact_reports(self):
        for name, sha in (
            ('enlace_temprano.json', '48a46aa574b074a4f4d50f795dc5fcc7afa76a65db8ec9e97a2651544cf07b6e'),
            ('continuidad_final.json', 'c465fbcaa90b20cabb42b3b2f7eb91727cc12d1a0005999ec6d86c2a660f443c'),
        ):
            self.assertEqual(hashlib.sha256(gzip.decompress((ROOT / (name + ".gz")).read_bytes())).hexdigest(), sha)

    def test_early_capture(self):
        r = self.early
        self.assertEqual(r['status'], 'EARLY_SAVE_LINK_CANDIDATE_ONLY')
        self.assertEqual(r['early_receipt_count'], 1)
        self.assertEqual(r['evidence']['population'], 15941)
        self.assertIs(r['unresolved_later_saves'], False)
        self.assertEqual(r['resident_continuity']['status'], 'RESIDENT_SAVE_CORROBORATED_ONLY')

    def test_transition_and_restart(self):
        r = self.final
        self.assertEqual(r['status'], 'RESIDENT_TRANSITION_AND_RESTART_CORROBORATED_ONLY')
        self.assertEqual(r['checks'], dict(source_automatic_load=True, destination_automatic_save=True,
                         observed_parent=True, reload_after_restart=True))
        a, b, c = r['events']
        self.assertEqual([x['operation'] for x in (a,b,c)], ['LOAD','SAVE','LOAD'])
        self.assertEqual(a['run'], b['run'])
        self.assertEqual(a['pid'], b['pid'])
        self.assertLess(a['seq'], b['seq'])
        self.assertNotEqual(b['run'], c['run'])
        self.assertNotEqual(b['pid'], c['pid'])
        self.assertLess(b['captured_utc'], c['captured_utc'])
        self.assertEqual(a['sha'], r['source'])
        self.assertEqual(b['sha'], c['sha'])
        self.assertEqual(b['sha'], r['destination'])
        self.assertNotEqual(r['source'], r['destination'])
        self.assertEqual(b['profile_digest'], c['profile_digest'])
        self.assertTrue(all(x['origin'] == 'MENU_MULTIFACTOR_READ_ONLY' for x in (a,b,c)))

    def test_same_candidate_persistent_only(self):
        a,b = self.early,self.final
        for k in ('source','destination'):
            self.assertEqual(a[k],b[k])
        self.assertEqual(a['evidence']['career_candidate'],b['career_candidate'])
        self.assertEqual(a['evidence']['run'],b['events'][1]['run'])
        self.assertEqual(a['evidence']['save_seq'],b['events'][1]['seq'])
        self.assertIs(b['sources']['persistent_observed_db'],True)
        self.assertIs(b['sources']['persistent_only'],True)
        self.assertIs(b['sources']['bundle_replayed'],False)

    def test_no_production_promotion(self):
        for r in (self.early,self.early['resident_continuity'],self.final):
            for k in ('native_save_identity_verified','native_lineage_verified','registration_authorized',
                      'ui_authorized','write_authorized','production_eligible'):
                self.assertIs(r[k],False)
            self.assertEqual(r['game_writes'],0)
        self.assertIsNone(self.early['selected_parent'])
        self.assertIsNone(self.early['selected_checkpoint'])
        self.assertIs(self.early['source_bytes_at_load_verified'],False)


if __name__ == '__main__':
    unittest.main()
