import json,unittest
from pathlib import Path
from analizar_eventos_guardado import analyze,name_hash,FLAGS,EXTENSION_HASH
ROOT=Path(__file__).parent
class Observer(unittest.TestCase):
    expected=[('LOAD','WDP_MODO_A.fm'),('SAVE','WDP_DIAG_EVENTOS_A.fm'),('LOAD','WDP_MODO_B.fm')]
    def events(self):
        rows=[]
        def add(kind,detail):rows.append(dict(schema=1,run='a'*32,pid=42,seq=len(rows)+1,utc=10+len(rows),kind=kind,detail=detail,**FLAGS))
        add('OBSERVER_ATTACHED',{'hooks':4})
        for op,n in self.expected:
            add(op+'_REQUEST',{'status':'RECORD_OBSERVED','fields':[{'value':{'evidence':{'kind':'fm_name_hash','sha256':name_hash(n)}}}]})
            add(op+'_COMPLETED_EVENT',{'id':10 if op=='LOAD' else 15})
        return rows
    def test_exact(self):
        r=analyze(self.events(),self.expected);self.assertEqual(r['status'],'EXPECTED_EVENT_SEQUENCE_OBSERVED');self.assertFalse(r['native_save_identity_verified']);self.assertFalse(r['write_authorized'])
    def test_missing_completion(self):self.assertEqual(analyze(self.events()[:-1],self.expected)['status'],'OBSERVATION_INCOMPLETE')
    def test_wrong_name(self):
        rows=self.events();rows[1]['detail']['fields'][0]['value']['evidence']['sha256']='f'*64;self.assertEqual(analyze(rows,self.expected)['status'],'OPERATION_SEQUENCE_OBSERVED_IDENTITY_UNRESOLVED')
    def test_wrong_event_id(self):
        rows=self.events();rows[2]['detail']['id']=15;self.assertEqual(analyze(rows,self.expected)['status'],'OBSERVATION_INCOMPLETE')
    def test_reject_approval(self):
        rows=self.events();rows[1]['write_authorized']=True
        with self.assertRaises(ValueError):analyze(rows,self.expected)
    def test_reject_gap(self):
        rows=self.events();rows[2]['seq']=5
        with self.assertRaises(ValueError):analyze(rows,self.expected)
    def test_reject_pid(self):
        rows=self.events();rows[2]['pid']=43
        with self.assertRaises(ValueError):analyze(rows,self.expected)
    def test_blocked(self):
        rows=self.events()[:1];rows[0]['kind']='OBSERVER_BLOCKED';self.assertEqual(analyze(rows,self.expected)['status'],'OBSERVER_BLOCKED')
    def test_pins_match_evidence(self):
        x=json.loads((ROOT/'evidencia/interop_identidad_estatica.json').read_text());source=(ROOT/'codigo/menu_1_0/SaveTrace.cs').read_text();self.assertEqual(x['events'],{'EventFmxLoadGame':8,'EventFmxLoadedSaveGame':10,'EventFmxSaveGame':14,'EventFmxSaveGameCompleted':15})
        for n,v in x['assemblies'].items():self.assertIn(f'("{n}","{v["sha256"]}")',source)
        self.assertIn('if(!File.Exists(marker))return;',source);self.assertNotIn('SendEvent(',source)

    def test_real_blocked_log(self):
        rows=[json.loads(line) for line in (ROOT/'evidencia/observador_bloqueado_20261202/wdp_eventos_guardado.jsonl').read_text(encoding='utf-8-sig').splitlines()]
        result=analyze(rows,self.expected)
        self.assertEqual(result['status'],'OBSERVER_BLOCKED');self.assertEqual(result['event_count'],1)
        self.assertFalse(result['native_save_identity_verified']);self.assertEqual(result['game_writes'],0)
    def test_retry_after_blocked_run(self):
        old=[json.loads(line) for line in (ROOT/'evidencia/observador_bloqueado_20261202/wdp_eventos_guardado.jsonl').read_text(encoding='utf-8-sig').splitlines()]
        result=analyze(old+self.events(),self.expected)
        self.assertEqual(result['status'],'EXPECTED_EVENT_SEQUENCE_OBSERVED');self.assertFalse(result['write_authorized'])
    def test_patch_resolution_source_guard(self):
        source=(ROOT/'codigo/menu_1_0/SaveTrace.cs').read_text()
        self.assertNotIn('.Single(',source)
        self.assertIn('var patch=ResolvePatch(ht,hm)',source)
        self.assertIn('if(matches.Length==1)return matches[0]',source)
        self.assertIn('if(matches.Length>1)throw',source)
        self.assertIn('patch_signatures=patchSignatures',source)
        self.assertIn('stage="attach_hooks"',source)

    def real_events(self):
        return [json.loads(line) for line in (ROOT/'evidencia/observador_real_20261202/wdp_eventos_guardado.jsonl').read_text(encoding='utf-8-sig').splitlines()]
    def test_real_sequence_without_identity(self):
        r=analyze(self.real_events(),self.expected)
        self.assertEqual(r['status'],'OPERATION_SEQUENCE_OBSERVED_IDENTITY_UNRESOLVED')
        self.assertEqual(r['mirror_notifications'],2)
        self.assertEqual([x['operation'] for x in r['operations']],['LOAD','SAVE','LOAD'])
        self.assertEqual([x['completion_seqs'] for x in r['operations']],[[3],[5,6],[8,9]])
        self.assertEqual(r['matched_steps'],[])
        self.assertTrue(all(r[k]==v for k,v in FLAGS.items()))
    def test_real_extension_not_filename(self):
        r=analyze(self.real_events(),self.expected)
        self.assertEqual([x['observed_name_hashes'] for x in r['operations']],[[],[],[]])
        self.assertEqual([x['extension_only_observed'] for x in r['operations']],[True,False,True])
        with self.assertRaises(ValueError):name_hash('.fm')
    def test_candidate_stem_advisory_only(self):
        rows=self.events()
        for row in rows:
            if row['kind'].endswith('_REQUEST'):
                row['detail']['fields'][0]['value']['evidence']['kind']='fm_candidate_name_hash'
        r=analyze(rows,self.expected)
        self.assertEqual(r['status'],'EXPECTED_CANDIDATE_SEQUENCE_OBSERVED')
        self.assertFalse(r['native_save_identity_verified']);self.assertFalse(r['native_lineage_verified']);self.assertFalse(r['write_authorized'])
    def test_explicit_extension_not_filename(self):
        rows=self.events();rows[1]['detail']['fields'][0]['value']['evidence']={'kind':'fm_extension_only'}
        r=analyze(rows,self.expected);self.assertEqual(r['status'],'OPERATION_SEQUENCE_OBSERVED_IDENTITY_UNRESOLVED');self.assertTrue(r['operations'][0]['extension_only_observed'])
    def test_extension_and_candidate_source_guards(self):
        source=(ROOT/'codigo/menu_1_0/SaveTrace.cs').read_text()
        self.assertIn('kind="fm_extension_only"',source)
        self.assertIn('CandidateNames.Contains(candidate)',source)
        self.assertIn('SearchOption.TopDirectoryOnly).Take(256)',source)
        self.assertIn('name_evidence_version=2',source)
    def test_same_handler_not_collapsed(self):
        rows=self.real_events();rows[6]['detail']['source']='load_handler'
        self.assertEqual(analyze(rows,self.expected)['status'],'OBSERVATION_INCOMPLETE')
    def test_different_timestamp_not_collapsed(self):
        rows=self.real_events();rows[6]['utc']+=1
        self.assertEqual(analyze(rows,self.expected)['status'],'OBSERVATION_INCOMPLETE')
    def test_different_payload_not_collapsed(self):
        rows=self.real_events();rows[6]['detail']['value']={'type':'unknown'}
        self.assertEqual(analyze(rows,self.expected)['status'],'OBSERVATION_INCOMPLETE')
    def test_unknown_extra_event_not_accepted(self):
        rows=self.real_events();extra=dict(rows[-1],seq=10,kind='EVENT_READ_FAILED');rows.append(extra)
        self.assertEqual(analyze(rows,self.expected)['status'],'OBSERVATION_INCOMPLETE')
    def test_real_truncated_stream(self):
        r=analyze(self.real_events()[:-2],self.expected)
        self.assertEqual(r['status'],'OBSERVATION_INCOMPLETE')
