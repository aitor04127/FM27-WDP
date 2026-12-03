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

class RecordedEvidenceAudit(unittest.TestCase):
    setUp=LineageAudit.setUp
    # Use the same archived LOAD/SAVE and context profiles as the persistence
    # integration tests; do not infer a real FM session from this fixture.
    def recorded_reports(self):
        from registro_observado import capture_multifactor
        from identidad_carrera import result
        from identidad_multifactor import combine, context_record
        from lectura_guardado import SAVE_BUILD, FLAGS as DISK_FLAGS
        profiles=json.loads((ROOT/'evidencia/registro_observado_20261202/perfiles_reales.json').read_text())['profiles']
        out=[]
        for i,r in enumerate(self.records[:2]):
            sha=r['hint']['checkpoint_candidate'];p=next(x for x in profiles if x['sha']==sha)
            word=p['word_candidate'];date=int(p['date'].replace('-',''))
            raw=dict(p,date=date,build=SAVE_BUILD,words=dict(status='OPAQUE_WORDS_OBSERVED',word_at_36=word,word_at_46=1,**DISK_FLAGS))
            advice=result('CAREER_CANDIDATE_ONLY',career_candidate=self.cid,disk_word_candidate=word)
            advice['multifactor']=combine(advice,r['gate'],[],{sha:context_record(sha,raw,date,word)},[],r['hint'])
            log=self.folder/'events.jsonl';log.write_text(''.join(json.dumps(e)+'\n' for e in r['events']))
            receipt=capture_multifactor(self.folder/'local',self.reg,r['gate'],advice,log,lambda:r['challenge'],r['challenge'],lambda:r['captured_utc'],lambda:None)
            self.assertEqual(receipt['status'],'OBSERVATION_RECORDED')
            advice.update(observation_recording=receipt,schema=1,scope='read_only_career_advisory',date=date,loads=r['challenge']['loads'],players=r['gate']['players'],candidate_shas=[x['sha'] for x in r['gate']['candidates']])
            path=self.folder/f'recorded-{i}.json';path.write_text(json.dumps(advice));out.append(path)
        return out
    def test_recorded_exact_and_persistent_only(self):
        paths=self.recorded_reports();local=self.folder/'local';db=local/NAME;before=db.read_bytes()
        full=audit(self.folder,paths,local)
        # If the ZIP were read in persistent-only mode, this would raise.
        (local/'WDP_DIAGNOSTICO.zip').write_bytes(b'not a zip')
        r=audit(self.folder,paths,local,persistent_only=True)
        self.assertEqual(r['graph'],full['graph']);self.assertEqual(r['reports'],full['reports'])
        self.assertFalse(r['sources']['bundle_replayed']);self.assertEqual(r['sources']['observations'],0)
        load,save=[x['recorded_evidence'] for x in r['reports']]
        self.assertEqual(load['status'],'RECORDED_LOAD_FILE_CANDIDATE_ONLY');self.assertEqual(load['file_candidate'],self.a)
        self.assertEqual(save['status'],'RECORDED_SAVE_PARENT_CANDIDATE_ONLY');self.assertEqual(save['observed_parent_candidate'],self.a)
        self.assertEqual(save['file_candidate'],self.b);self.assertEqual(db.read_bytes(),before)
        self.assertIsNone(r['reports'][1]['selected_parent']);self.assertFalse(save['write_authorized'])
    def test_recorded_evidence_retains_population_ambiguity(self):
        paths=self.recorded_reports();p=paths[1];r=json.loads(p.read_text());r['candidate_shas'].append('d'*64);p.write_text(json.dumps(r))
        item=audit(self.folder,[p],self.folder/'local',persistent_only=True)['reports'][0]
        self.assertEqual(item['status'],'AMBIGUOUS_FILE_NO_PARENT_SELECTED');self.assertEqual(item['recorded_evidence']['observed_parent_candidate'],self.a);self.assertIsNone(item['selected_parent'])
    def test_wrong_profile_event_and_receipt_rejected(self):
        paths=self.recorded_reports();p=paths[1];raw=json.loads(p.read_text())
        import copy
        for mutate in (lambda r:next(x['profile'] for x in r['multifactor']['candidates'] if x['profile'] is not None).update(configuration_hash='0'*64),lambda r:r['multifactor']['event']['observer_cursor'].update(seq=99),lambda r:r['observation_recording'].update(write_authorized=True)):
            r=copy.deepcopy(raw);mutate(r);p.write_text(json.dumps(r))
            item=audit(self.folder,[p],self.folder/'local',persistent_only=True)['reports'][0]
            self.assertEqual(item['recorded_evidence']['status'],'NO_CORROBORATED_RECORDED_FILE')
    def test_persistent_only_missing_fails(self):
        with self.assertRaises(ValueError):audit(self.folder,[],persistent_only=True)

    def test_receipt_migration_replays_only_in_temporary_db(self):
        import sqlite3
        from contextlib import closing
        self.recorded_reports();local=self.folder/'local';db=local/NAME
        with closing(sqlite3.connect(db)) as conn,conn:
            conn.execute('DROP TABLE observed_receipt')
        before=db.read_bytes()
        persisted=audit(self.folder,[],local,persistent_only=True)
        self.assertEqual(persisted['graph']['capture_receipts'],[])
        replay=audit(self.folder,[],local)
        self.assertEqual(len(replay['graph']['capture_receipts']),2)
        self.assertTrue(all(x['receipt']['origin']=='CLI_MULTIFACTOR_READ_ONLY' for x in replay['graph']['capture_receipts']))
        self.assertEqual(before,db.read_bytes())
