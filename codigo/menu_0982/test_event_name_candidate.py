import copy,json,tempfile,unittest
from pathlib import Path
from eventos_guardado import analyze,candidate_hint,read_candidate_hint,latest_run,FLAGS
from menu_bridge import StatePublisher,integrated_tick
from automatizacion import closed_state
ROOT=Path(__file__).resolve().parents[2]
FIX=ROOT/'evidencia/eventos_nombres_20261202'
class EventNameCandidate(unittest.TestCase):
    def setUp(self):
        self.rows=[json.loads(l) for l in (FIX/'wdp_eventos_guardado.jsonl').read_text().splitlines()]
        state=json.loads((FIX/'menu_estado_B.json').read_text())
        self.b=state['candidates'][0]['sha'];self.path=state['candidates'][0]['aliases'][0]
        self.t=self.rows[-1]['utc']//1000+5
        # Reconstruct fields from actual report + a synthetic current challenge;
        # the uploaded UI projection omits pid, loads, inventory and population.
        self.ch=dict(schema=1,pid=self.rows[-1]['pid'],loads=2,nonce='a'*32,utc=self.t)
        self.g=dict(state,loads=2,players=15938,inventory={self.b:[self.path]},registration_authorized=False,native_lineage_verified=False)
        self.expected=[('LOAD','WDP_MODO_A.fm'),('SAVE','WDP_DIAG_EVENTOS_A2.fm'),('LOAD','WDP_MODO_B.fm')]
    def test_real_sequence_one_ms(self):
        r=analyze(self.rows,self.expected)
        self.assertEqual(r['status'],'EXPECTED_CANDIDATE_SEQUENCE_OBSERVED');self.assertEqual(r['mirror_notifications'],2)
        self.assertEqual([x['completion_seqs'] for x in r['operations']],[[3],[5,6],[8,9]])
        self.assertEqual(r['matched_steps'],['LOAD','SAVE','LOAD']);self.assertTrue(all(r[k]==v for k,v in FLAGS.items()))
    def test_real_fixture_candidate_with_synthetic_challenge(self):
        r=candidate_hint(self.rows,self.g,self.ch,self.t)
        self.assertEqual(r['checkpoint_candidate'],self.b);self.assertEqual(r['status'],'EVENT_NAME_POPULATION_CANDIDATE_ONLY');self.assertFalse(r['registration_authorized']);self.assertTrue(all(r[k]==v for k,v in FLAGS.items()))
    def test_larger_difference_not_grouped(self):
        self.rows[-1]['utc']+=1
        self.assertEqual(analyze(self.rows,self.expected)['status'],'OBSERVATION_INCOMPLETE');self.assertIsNone(candidate_hint(self.rows,self.g,self.ch,self.t))
    def test_unknown_new_request_blocks(self):
        self.rows.append(dict(self.rows[-3],seq=10,utc=self.rows[-1]['utc']+10))
        self.assertIsNone(candidate_hint(self.rows,self.g,self.ch,self.t))
    def test_wrong_pid_stale_or_loads(self):
        for change in (dict(pid=1),dict(loads=3),dict(utc=self.t-16)):
            self.assertIsNone(candidate_hint(self.rows,self.g,dict(self.ch,**change),self.t))
        self.assertIsNone(candidate_hint(self.rows,self.g,dict(self.ch,utc=self.t+181),self.t+181))
    def test_ambiguous_names_not_resolved(self):
        self.g['inventory']['a'*64]=[r'D:\other\WDP_MODO_B.fm']
        self.assertIsNone(candidate_hint(self.rows,self.g,self.ch,self.t))
    def test_wrong_field_key_not_candidate(self):
        self.rows[-3]['detail']['fields'][0]['key']=12345
        self.assertIsNone(candidate_hint(self.rows,self.g,self.ch,self.t))
    def test_incomplete_fields_not_candidate(self):
        self.rows[-3]['detail']['fields'].pop()
        self.assertIsNone(candidate_hint(self.rows,self.g,self.ch,self.t))
    def test_uncertain_or_incomplete_coverage_blocked(self):
        self.assertIsNone(candidate_hint(self.rows,dict(self.g,uncertain=[{}]),self.ch,self.t))
        self.g['candidates'][0]['undecoded']=1
        self.assertIsNone(candidate_hint(self.rows,self.g,self.ch,self.t))
    def test_registration_never_promoted(self):
        self.g['status']='AMBIGUOUS_SAVED_POPULATION'
        self.assertEqual(candidate_hint(self.rows,self.g,self.ch,self.t)['checkpoint_candidate'],self.b)
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'events.jsonl';path.write_text('\n'.join(map(json.dumps,self.rows))+'\n')
            result=integrated_tick(None,None,None,Path(td),None,lambda:None,lambda:self.ch,lambda p:True,{},lambda r:self.fail('Unexpected publish'),Path(td)/'history',clock=lambda:self.t,gate_factory=lambda r,f:lambda read,state:self.g,event_trace=path)
            self.assertEqual(result['status'],'AMBIGUOUS_SAVED_POPULATION');self.assertFalse(result['write_authorized']);self.assertEqual(result['event_name_candidate']['checkpoint_candidate'],self.b)
    def test_file_partial_and_missing_are_ignored(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'events.jsonl'
            self.assertIsNone(read_candidate_hint(p,self.g,self.ch,self.t));p.write_text('\n'.join(map(json.dumps,self.rows)))
            self.assertIsNone(read_candidate_hint(p,self.g,self.ch,self.t));p.write_text(p.read_text()+'\n')
            self.assertEqual(read_candidate_hint(p,self.g,self.ch,self.t)['checkpoint_candidate'],self.b)
    def test_publication_discards_stale_and_wrong_session(self):
        clock=[self.t];pub=StatePublisher(lambda _:None,lambda:clock[0]);pub.bind(self.ch)
        hint=candidate_hint(self.rows,self.g,self.ch,self.t);s=closed_state(self.g['status'],event_name_candidate=hint)
        self.assertIn('event_name_candidate',pub.publish(s));clock[0]+=181
        self.assertNotIn('event_name_candidate',pub.publish(s));clock[0]=self.t;pub.bind(dict(self.ch,loads=3))
        self.assertNotIn('event_name_candidate',pub.publish(s))
    def test_interleaved_process_runs_invalid(self):
        rows=self.rows[:-1]+[dict(self.rows[1],seq=10,utc=self.rows[-1]['utc']),self.rows[-1]]
        with self.assertRaises(ValueError):latest_run(rows)

    def correlated_challenge(self):
        return dict(self.ch,observer_cursor=dict(run=self.rows[-1]['run'],seq=self.rows[-1]['seq']))
    def test_cursor_correlates_without_native_identity(self):
        ch=self.correlated_challenge();r=candidate_hint(self.rows,self.g,ch,self.t)
        self.assertTrue(r['event_cursor_correlated']);self.assertEqual(r['observer_cursor'],ch['observer_cursor'])
        self.assertFalse(r['event_session_verified']);self.assertTrue(all(r[k]==v for k,v in FLAGS.items()))
    def test_legacy_is_not_correlated(self):
        self.assertFalse(candidate_hint(self.rows,self.g,self.ch,self.t)['event_cursor_correlated'])
    def test_cursor_missing_invalid_or_different_blocks(self):
        for cursor in (None,{},dict(run='b'*32,seq=9),dict(run=self.rows[-1]['run'],seq=8),dict(run=self.rows[-1]['run'],seq=True)):
            with self.subTest(cursor=cursor):
                self.assertIsNone(candidate_hint(self.rows,self.g,dict(self.ch,observer_cursor=cursor),self.t))
    def test_heartbeat_older_than_completion_blocks(self):
        ch=self.correlated_challenge();ch['utc']=self.rows[-1]['utc']//1000-1
        self.assertIsNone(candidate_hint(self.rows,self.g,ch,self.t))
    def test_publication_requires_same_cursor_even_when_session_same(self):
        ch=self.correlated_challenge();hint=candidate_hint(self.rows,self.g,ch,self.t)
        pub=StatePublisher(lambda _:None,lambda:self.t);pub.bind(ch)
        state=closed_state(self.g['status'],event_name_candidate=hint)
        self.assertIn('event_name_candidate',pub.publish(state))
        for updated in (dict(ch,observer_cursor=None),dict(ch,observer_cursor=dict(ch['observer_cursor'],seq=10)),self.ch):
            pub.bind(updated);self.assertNotIn('event_name_candidate',pub.publish(state))
    def test_new_heartbeat_cannot_promote_legacy_hint(self):
        pub=StatePublisher(lambda _:None,lambda:self.t);pub.bind(self.correlated_challenge())
        self.assertNotIn('event_name_candidate',pub.publish(closed_state(self.g['status'],event_name_candidate=candidate_hint(self.rows,self.g,self.ch,self.t))))
    def test_cursor_change_during_gate_drops_hint(self):
        ch=self.correlated_challenge();old=dict(ch,observer_cursor=dict(ch['observer_cursor'],seq=6));calls=iter([old,ch,ch])
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'events.jsonl';path.write_text('\n'.join(map(json.dumps,self.rows))+'\n')
            result=integrated_tick(None,None,None,Path(td),None,lambda:None,lambda:next(calls),lambda p:True,{},lambda r:self.fail('Unexpected publish'),Path(td)/'history',clock=lambda:self.t,gate_factory=lambda r,f:lambda read,state:self.g,event_trace=path)
        self.assertEqual(result['status'],self.g['status']);self.assertNotIn('event_name_candidate',result)
