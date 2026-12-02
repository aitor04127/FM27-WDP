"""Live log fixture; challenge and A destination inventory are reconstructed, not live proof."""
import copy,json,unittest
from pathlib import Path
from eventos_guardado import FLAGS,latest_run,parse_operations,name_hash,candidate_hint,save_transition
ROOT=Path(__file__).resolve().parents[2]/'evidencia/nombre_nuevo_real_20261202'
class NewName(unittest.TestCase):
 def setUp(self):
  self.rows=latest_run([json.loads(l) for l in (ROOT/'eventos.jsonl').read_text(encoding='utf-8-sig').splitlines()]);self.state=json.loads((ROOT/'menu_estado_B.json').read_text());self.prefix=self.rows[:6]
  self.sha='a'*64;self.path='WDP_PRUEBA_NOMBRE_NUEVO_01.fm';self.t=self.prefix[-1]['utc']//1000;self.oldt=self.prefix[2]['utc']//1000
  self.ch=dict(schema=1,pid=self.rows[0]['pid'],loads=1,nonce='a'*32,utc=self.t,observer_cursor=dict(run=self.rows[0]['run'],seq=6));self.old=dict(self.ch,utc=self.oldt,observer_cursor=dict(run=self.rows[0]['run'],seq=3))
  self.g=dict(status='UNREGISTERED_POPULATION_CANDIDATE',uncertain=[],loads=1,players=15941,inventory={self.sha:[self.path]},candidates=[dict(sha=self.sha,aliases=[self.path],matched=15941,undecoded=0)],registration_authorized=False,**FLAGS)
 def test_live_sequence(self):
  ops,mirrors,complete=parse_operations(self.rows);self.assertTrue(complete);self.assertEqual(mirrors,2);self.assertEqual([o['operation'] for o in ops],['LOAD','SAVE','LOAD']);self.assertEqual(ops[0]['name_key_hashes'],[name_hash('WDP_DIAG_EVENTOS_A2.fm')]);self.assertEqual(ops[1]['structural_filename_hashes'],[name_hash(self.path)]);self.assertEqual(ops[2]['name_key_hashes'],[name_hash('WDP_MODO_B.fm')]);self.assertEqual(self.state['event_name_candidate']['observer_cursor'],dict(run=self.rows[0]['run'],seq=9));self.assertEqual(self.state['candidates'][0]['disk_identity_candidate'],8212930)
 def test_structural_hint(self):
  h=candidate_hint(self.prefix,self.g,self.ch,self.t);self.assertEqual(h['checkpoint_candidate'],self.sha);self.assertEqual(h['name_evidence'],'structural_save');self.assertTrue(all(h[k]==v for k,v in FLAGS.items()));self.assertFalse(h['registration_authorized'])
 def test_transition(self):
  self.assertEqual(save_transition(self.prefix,self.g,self.old,self.ch,self.oldt,self.t,self.sha)['name_evidence'],'structural_save')
 def test_no_cursor(self):
  ch=dict(self.ch);del ch['observer_cursor'];self.assertIsNone(candidate_hint(self.prefix,self.g,ch,self.t))
 def test_wrong_type(self):
  self.prefix[3]['detail']['fields'][3]['value']['type']='System.String';self.assertIsNone(candidate_hint(self.prefix,self.g,self.ch,self.t))
 def test_wrong_name(self):
  self.g['inventory']={self.sha:['other.fm']};self.assertIsNone(candidate_hint(self.prefix,self.g,self.ch,self.t))
 def test_duplicate_name(self):
  self.g['inventory']['b'*64]=['other/'+self.path];self.assertIsNone(candidate_hint(self.prefix,self.g,self.ch,self.t))
 def test_no_marker(self):
  del self.prefix[0]['detail']['structural_name_evidence'];self.assertIsNone(candidate_hint(self.prefix,self.g,self.ch,self.t))
 def test_later_load(self):
  self.assertIsNone(candidate_hint(self.rows,self.g,self.ch,self.t))
 def test_conflicting_known_name(self):
  self.prefix[3]['detail']['fields'][2]['value']['evidence']={'kind':'fm_candidate_name_hash','sha256':name_hash(self.path)};self.assertIsNone(candidate_hint(self.prefix,self.g,self.ch,self.t))
 def test_wrong_population(self):
  self.g['candidates'][0]['matched']-=1;self.assertIsNone(candidate_hint(self.prefix,self.g,self.ch,self.t))
 def test_live_final_B_replay(self):
  h=self.state['event_name_candidate'];c=self.state['candidates'][0];ch=dict(schema=1,pid=h['pid'],loads=h['loads'],nonce=h['nonce'],utc=h['observed_utc'],observer_cursor=h['observer_cursor']);g=dict(self.state,loads=h['loads'],players=c['matched'],inventory={c['sha']:c['aliases']},registration_authorized=False,native_lineage_verified=False)
  r=candidate_hint(self.rows,g,ch,h['observed_utc']);self.assertEqual(r['checkpoint_candidate'],c['sha']);self.assertEqual(r['completion_seqs'],h['completion_seqs']);self.assertTrue(r['event_cursor_correlated']);self.assertFalse(r['write_authorized'])
