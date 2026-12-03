"""Real disk comparison and recorded event replay, reconstructed heartbeat/inventory."""
import copy,json,unittest
from pathlib import Path
from eventos_guardado import FLAGS,latest_run,candidate_hint,publishable_hint
ROOT=Path(__file__).resolve().parents[2]/'evidencia'
class PairEvidence(unittest.TestCase):
 def setUp(self):
  self.rows=latest_run([json.loads(l) for l in (ROOT/'nombre_nuevo_real_20261202/eventos.jsonl').read_text(encoding='utf-8-sig').splitlines()]);self.prefix=self.rows[:6]
  self.report=json.loads((ROOT/'guardado_nuevo_20261202/poblacion.json').read_text());d=self.report['copy'];a,b,c=self.report['comparisons'];self.a=a['sha'];self.d=d['sha'];self.b=b['sha'];self.c=c['sha'];self.t=self.prefix[-1]['utc']//1000
  self.ch=dict(schema=1,pid=self.rows[0]['pid'],loads=1,nonce='a'*32,utc=self.t,observer_cursor=dict(run=self.rows[0]['run'],seq=6))
  self.inventory={self.a:[a['file']],self.d:[d['file']],self.c:[c['file']],self.b:['WDP_MODO_B.fm']}
  self.g=dict(status='AMBIGUOUS_SAVED_POPULATION',uncertain=[],loads=1,players=d['rows'],inventory=self.inventory,candidates=[dict(sha=x['sha'],aliases=[x['file']],matched=d['rows'],undecoded=0,disk_identity_candidate=x['words']['word_at_36']) for x in (a,c,d)],registration_authorized=False,**FLAGS)
 def hint(self):return candidate_hint(self.prefix,self.g,self.ch,self.t)
 def test_disk_evidence(self):
  a,b,c=self.report['comparisons'];self.assertEqual(a['status'],'EXACT_DECODED_POPULATION');self.assertEqual(c['status'],'EXACT_DECODED_POPULATION');self.assertEqual(b['contradictions'],3763);self.assertEqual(len({self.a,self.d,self.c,self.b}),4)
 def test_real_pair_replay(self):
  h=self.hint();p=h['observed_save_pair'];self.assertEqual(h['checkpoint_candidate'],self.d);self.assertEqual(p['source_sha'],self.a);self.assertEqual(p['destination_sha'],self.d);self.assertEqual(p['disk_identity_candidate'],9694864);self.assertFalse(p['source_bytes_at_load_verified']);self.assertFalse(p['registration_authorized']);self.assertTrue(all(p[k]==v for k,v in FLAGS.items()))
 def test_wrong_word(self):
  self.g['candidates'][0]['disk_identity_candidate']=8212930;self.assertNotIn('observed_save_pair',self.hint())
 def test_missing_word(self):
  del self.g['candidates'][0]['disk_identity_candidate'];self.assertNotIn('observed_save_pair',self.hint())
 def test_source_not_decoded(self):
  self.g['candidates'][0]['undecoded']=1;self.assertNotIn('observed_save_pair',self.hint())
 def test_duplicate_source_name(self):
  self.inventory[self.c].append('other/WDP_DIAG_EVENTOS_A2.fm');self.assertNotIn('observed_save_pair',self.hint())
 def test_missing_source(self):
  del self.inventory[self.a];self.assertNotIn('observed_save_pair',self.hint())
 def test_same_bytes_not_edge(self):
  self.inventory[self.d].append('WDP_DIAG_EVENTOS_A2.fm');del self.inventory[self.a];self.g['candidates'][2]['aliases']=self.inventory[self.d];self.assertNotIn('observed_save_pair',self.hint())
 def test_later_load_invalidates(self):
  self.assertIsNone(candidate_hint(self.rows,self.g,self.ch,self.t))
 def test_publication_expiry_and_cursor(self):
  h=self.hint();bound=(self.ch['pid'],self.ch['nonce'],1);self.assertTrue(publishable_hint(h,bound,self.t,self.g['status'],self.ch));self.assertFalse(publishable_hint(h,bound,self.t+181,self.g['status'],self.ch));self.assertFalse(publishable_hint(h,bound,self.t,self.g['status'],dict(self.ch,observer_cursor=dict(self.ch['observer_cursor'],seq=7))))

 def test_integrated_menu_reports_pair_but_stays_blocked(self):
  import tempfile
  from menu_bridge import integrated_tick,StatePublisher
  with tempfile.TemporaryDirectory() as td:
   folder=Path(td);log=folder/'events.jsonl';log.write_text(''.join(json.dumps(r)+'\n' for r in self.prefix))
   state=integrated_tick(None,None,None,folder,None,lambda:None,lambda:self.ch,lambda p:True,{},lambda r:self.fail('Unexpected publish'),folder/'history.json',clock=lambda:self.t,gate_factory=lambda r,f:lambda read,st:self.g,event_trace=log,advanced_worker=lambda *args:self.fail('Unexpected engine'))
   self.assertEqual(state['status'],'AMBIGUOUS_SAVED_POPULATION');self.assertEqual(state['event_name_candidate']['observed_save_pair']['source_sha'],self.a);self.assertFalse(state['write_authorized'])
   pub=StatePublisher(lambda _:None,lambda:self.t);pub.bind(self.ch);self.assertIn('observed_save_pair',pub.publish(state)['event_name_candidate']);pub.bind(dict(self.ch,observer_cursor=dict(self.ch['observer_cursor'],seq=9)));self.assertNotIn('event_name_candidate',pub.publish(state))

 def test_explicit_enrollment_selects_real_event_destination(self):
  from alta_carrera import select_enrollment_candidate
  for x in self.g['candidates']:x['registered']=False
  h=self.hint();self.assertEqual(select_enrollment_candidate(self.g,self.a,h)['sha'],self.d)
  with self.assertRaises(ValueError):select_enrollment_candidate(self.g,self.c,h)
  with self.assertRaises(ValueError):select_enrollment_candidate(self.g,None,h)
  with self.assertRaises(ValueError):select_enrollment_candidate(self.g,self.a,dict(h,event_cursor_correlated=False))
  with self.assertRaises(ValueError):select_enrollment_candidate(self.g,self.a,dict(h,loads=2))
  self.g['candidates'][-1]['registered']=True
  with self.assertRaises(ValueError):select_enrollment_candidate(self.g,self.a,h)

 def test_integrated_registered_event_history_real_replay(self):
  import tempfile
  from contextlib import ExitStack, closing
  from registro import create,new_career,register,BUILD
  from menu_bridge import integrated_tick,StatePublisher
  with tempfile.TemporaryDirectory() as td, ExitStack() as stack:
   folder=Path(td);log=folder/'events.jsonl';log.write_text(''.join(json.dumps(r)+'\n' for r in self.prefix))
   reg=stack.enter_context(closing(create(folder/'db')))
   cid=new_career(reg,'A');self.g.update(date=20260713,population='f'*64)
   register(reg,self.a,cid,None,20260713,BUILD,'A2','explicit_new_root','f'*64,self.g['players'])
   register(reg,self.d,cid,self.a,20260713,BUILD,'New','explicit_descendant','f'*64,self.g['players'])
   for x in self.g['candidates']:x.update(registered=x['sha'] in (self.a,self.d),career=cid if x['sha'] in (self.a,self.d) else None)
   state=integrated_tick(reg,None,None,folder,None,lambda:None,lambda:self.ch,lambda p:True,{},lambda r:self.fail('Unexpected publish'),folder/'history.json',clock=lambda:self.t,gate_factory=lambda r,f:lambda read,st:self.g,event_trace=log,advanced_worker=lambda *args:self.fail('Unexpected engine'))
   out=state['event_name_candidate']['registered_history_candidate'];self.assertEqual(out['checkpoint_candidate'],self.d);self.assertEqual(out['career_candidate'],cid);self.assertEqual(out['parent_candidate'],self.a);self.assertFalse(out['write_authorized']);self.assertFalse((folder/'history.json').exists())
   pub=StatePublisher(lambda _:None,lambda:self.t);pub.bind(self.ch);self.assertIn('registered_history_candidate',pub.publish(state)['event_name_candidate']);pub.bind(dict(self.ch,observer_cursor=dict(self.ch['observer_cursor'],seq=9)));self.assertNotIn('event_name_candidate',pub.publish(state))
