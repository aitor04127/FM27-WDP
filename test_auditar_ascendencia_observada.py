import json, tempfile, unittest, shutil
from pathlib import Path
from auditar_ascendencia_observada import audit, assess, FLAGS
from registro import create, new_career, register, BUILD
from registro_observado import NAME, project
from diagnostico_sesion import DiagnosticRecorder

ROOT=Path(__file__).resolve().parent
FIXTURE=ROOT/'evidencia/diagnostico_sesion_20261202/WDP_DIAGNOSTICO_EJEMPLO_OFFLINE.zip'

class LineageAudit(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.folder=Path(self.tmp.name)
        self.reg=create(self.folder/'carreras.sqlite3');self.addCleanup(self.reg.close)
        shutil.copyfile(FIXTURE,self.folder/'WDP_DIAGNOSTICO.zip')
        self.records=DiagnosticRecorder(self.folder).load()
        self.a,self.b=[r['hint']['checkpoint_candidate'] for r in self.records[:2]]
        self.cid=new_career(self.reg,'test')
        self.date=self.records[0]['gate']['date']
        self.word=next(c['disk_identity_candidate'] for c in self.records[0]['gate']['candidates'] if c['sha']==self.a)
        register(self.reg,self.a,self.cid,None,self.date,BUILD,'test','explicit_new_root','f'*64,15941)
    def report(self,shas,**kwargs):
        r=dict(schema=1,scope='read_only_career_advisory',status='CAREER_CANDIDATE_ONLY',candidate_shas=shas,date=self.date,career_candidate=self.cid,disk_word_candidate=self.word,**FLAGS);r.update(kwargs)
        p=self.folder/'report.json';p.write_text(json.dumps(r));return p
    def run_audit(self,shas,**kwargs):return audit(self.folder,[self.report(shas,**kwargs)])
    def test_existing_replay_parent_without_source_mutation(self):
        before={p.name:p.read_bytes() for p in (self.folder/'carreras.sqlite3', self.folder/'WDP_DIAGNOSTICO.zip')}
        r=self.run_audit([self.b]);self.assertEqual(r['graph']['edges'],1);item=r['reports'][0]
        self.assertEqual(item['status'],'OBSERVED_PARENT_CANDIDATE_ONLY');self.assertEqual(item['files'][0]['observed_parents'],[self.a]);self.assertIsNone(item['selected_parent']);self.assertFalse(item['write_authorized']);self.assertFalse((self.folder/NAME).exists())
        for name,value in before.items():self.assertEqual((self.folder/name).read_bytes(),value)
    def test_ambiguous_never_select(self):
        item=self.run_audit([self.a,self.b])['reports'][0];self.assertEqual(item['status'],'AMBIGUOUS_FILE_NO_PARENT_SELECTED');self.assertIsNone(item['selected_checkpoint'])
    def test_persistent_db_survives_bundle_removal(self):
        project(self.folder,self.records,self.reg);p=self.folder/NAME;before=p.read_bytes();(self.folder/'WDP_DIAGNOSTICO.zip').unlink()
        r=self.run_audit([self.b]);self.assertEqual(r['reports'][0]['status'],'OBSERVED_PARENT_CANDIDATE_ONLY');self.assertEqual(p.read_bytes(),before)
    def test_separate_observation_folder(self):
        local=self.folder/'local';local.mkdir();project(local,self.records,self.reg)
        (self.folder/'WDP_DIAGNOSTICO.zip').unlink()
        before=(local/NAME).read_bytes()
        r=audit(self.folder,[self.report([self.b])],local)
        self.assertEqual(r['graph']['edges'],1);self.assertEqual(r['reports'][0]['status'],'OBSERVED_PARENT_CANDIDATE_ONLY')
        self.assertEqual((local/NAME).read_bytes(),before);self.assertFalse((self.folder/NAME).exists())
    def test_word_conflict(self):self.assertEqual(self.run_audit([self.b],disk_word_candidate=self.word+1)['reports'][0]['status'],'BLOCKED_OBSERVED_CONFLICT')
    def test_career_conflict(self):self.assertEqual(self.run_audit([self.b],career_candidate='different')['reports'][0]['status'],'BLOCKED_OBSERVED_CONFLICT')
    def test_unknown_no_word_join(self):self.assertEqual(self.run_audit(['d'*64])['reports'][0]['status'],'NO_OBSERVED_EVIDENCE')
    def test_exact_registry_not_invented(self):self.assertEqual(self.run_audit([self.a])['reports'][0]['status'],'EXISTING_REGISTERED_CHECKPOINT')
    def test_reject_permission(self):
        with self.assertRaises(ValueError):self.run_audit([self.b],write_authorized=True)
    def test_blocked_report(self):self.assertEqual(self.run_audit([self.b],status='BLOCKED_SNAPSHOT_CHANGED')['reports'][0]['status'],'IDENTITY_REPORT_NOT_RESOLVED')
    def test_no_sources(self):
        (self.folder/'WDP_DIAGNOSTICO.zip').unlink();r=self.run_audit([self.b]);self.assertEqual(r['graph']['edges'],0);self.assertEqual(r['reports'][0]['status'],'NO_OBSERVED_EVIDENCE')
