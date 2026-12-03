import json,unittest,zipfile,copy
from pathlib import Path
from auditar_bloqueo_guardado_residente import operations_for,inspect_record

class SaveDiagnosis(unittest.TestCase):
    def setUp(self):
        with zipfile.ZipFile(Path(__file__).parent/'evidencia/diagnostico_sesion_20261202/WDP_DIAGNOSTICO_EJEMPLO_OFFLINE.zip') as z:
            self.r=[json.loads(z.read(n)) for n in z.namelist() if n.startswith('observaciones/')][-1]
        self.sha=self.r['hint']['checkpoint_candidate']
        from pathlib import PureWindowsPath
        self.name=PureWindowsPath(self.r['gate']['inventory'][self.sha][0]).name
    def test_archived_save(self):
        r=inspect_record(self.r,self.sha,self.name)
        self.assertTrue(r['target_in_inventory']);self.assertTrue(r['operation']['target_name_matches']);self.assertEqual(r['hint_sha'],self.sha);self.assertTrue(r['hint_revalidated'])
    def test_wrong_name(self):
        r=inspect_record(self.r,self.sha,'wrong.fm')
        self.assertFalse(r['operation']['target_name_matches']);self.assertEqual(r['target_name_shas'],[])
    def test_timing_report(self):
        r=copy.deepcopy(self.r);r['captured_utc']+=181;r['challenge']['utc']+=181
        report=inspect_record(r,self.sha,self.name)
        self.assertFalse(report['within_live_ttl']);self.assertFalse(report['event_filename_valid_at_capture'])
