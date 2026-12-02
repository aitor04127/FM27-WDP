import copy,json,tempfile,unittest,zipfile
from pathlib import Path
from automatizacion import closed_state
from diagnostico_sesion import DiagnosticRecorder,make_observation,summarize,completed_cursor,NAME,LIMIT
from eventos_guardado import latest_run,FLAGS
ROOT=Path(__file__).resolve().parents[2]/'evidencia'

class SessionBundle(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.folder=Path(self.tmp.name)
  self.rec=DiagnosticRecorder(self.folder)
  rows=[json.loads(l) for l in (ROOT/'nombre_nuevo_real_20261202/eventos.jsonl').read_text(encoding='utf-8-sig').splitlines()];self.rows=latest_run(rows)
  report=json.loads((ROOT/'guardado_nuevo_20261202/poblacion.json').read_text());d=report['copy'];a,b,c=report['comparisons'];self.a=a['sha'];self.d=d['sha'];self.b=b['sha']
  self.g=dict(status='AMBIGUOUS_SAVED_POPULATION',uncertain=[],loads=1,players=d['rows'],date=20260713,inventory={x['sha']:[x['file']] for x in (a,c,d,b)},candidates=[dict(sha=x['sha'],aliases=[x['file']],matched=d['rows'],undecoded=0,disk_identity_candidate=x['words']['word_at_36']) for x in (a,c,d)],registration_authorized=False,season_closure_verified=False,ui_authorized=False,**FLAGS)
  self.menu=closed_state(self.g['status'],schema=1)
 def observation(self,n,gate=None,nonce='a'*32,delay=0):
  rows=self.rows[:n];t=rows[-1]['utc']//1000+delay;ch=dict(schema=1,pid=rows[0]['pid'],loads=1,nonce=nonce,utc=t,observer_cursor=dict(run=rows[0]['run'],seq=n))
  return make_observation(gate if gate is not None else self.g,self.menu,rows,ch,ch,t)
 def records(self):
  before=copy.deepcopy(self.g);del before['inventory'][self.d];before['candidates']=[c for c in before['candidates'] if c['sha']!=self.d]
  return self.observation(3,before),self.observation(6)
 def test_real_log_replay_bundle(self):
  a,b=self.records();self.assertEqual(a['hint']['operation'],'LOAD');self.assertEqual(b['hint']['operation'],'SAVE');self.assertTrue(self.rec.append(a));self.assertTrue(DiagnosticRecorder(self.folder).append(b))
  with zipfile.ZipFile(self.folder/NAME) as z:
   s=json.loads(z.read('resumen.json'));self.assertEqual(s['observations'],2);self.assertEqual(len(s['observed_transitions']),1);edge=s['observed_transitions'][0];self.assertEqual((edge['source_sha'],edge['destination_sha']),(self.a,self.d));self.assertFalse(edge['source_bytes_at_load_verified']);self.assertFalse(edge['registration_authorized']);self.assertFalse(edge['write_authorized']);self.assertIsNone(z.testzip())
  self.assertEqual(self.rec.load(),[a,b]);self.assertEqual(list(self.folder.iterdir()),[self.folder/NAME])
 def test_deduplicate(self):
  a,b=self.records();self.rec.append(a);self.rec.append(b);self.assertFalse(self.rec.append(b));self.assertEqual(len(self.rec.load()),2)
 def test_missing_source_observation(self):
  _,b=self.records();s=summarize([b]);self.assertEqual(s['observed_transitions'],[]);self.assertEqual(len(s['unresolved_saves']),1)
 def test_different_session(self):
  a,b=self.records();b=self.observation(6,nonce='b'*32);self.assertEqual(summarize([a,b])['observed_transitions'],[])
 def test_changed_source(self):
  a,b=self.records();g=copy.deepcopy(self.g);del g['inventory'][self.a];g['candidates']=[c for c in g['candidates'] if c['sha']!=self.a];b=self.observation(6,g);self.assertEqual(summarize([a,b])['observed_transitions'],[])
 def test_expired_hint(self):
  b=self.observation(6,delay=901);self.assertIsNone(b['hint']);self.assertEqual(summarize([b])['observed_transitions'],[])
 def test_cursor_change(self):
  a,b=self.records();self.assertIsNone(make_observation(self.g,self.menu,self.rows[:6],a['challenge'],b['challenge'],b['captured_utc']))
 def test_unsafe_gate_or_menu(self):
  a,b=self.records();ch=b['challenge'];t=b['captured_utc'];self.assertIsNone(make_observation(dict(self.g,write_authorized=True),self.menu,self.rows[:6],ch,ch,t));self.assertIsNone(make_observation(self.g,dict(self.menu,ui_authorized=True),self.rows[:6],ch,ch,t))
 def test_incomplete_event_log(self):
  a,b=self.records();ch=b['challenge'];self.assertIsNone(make_observation(self.g,self.menu,self.rows[:5],ch,ch,b['captured_utc']))
 def test_forged_hint_not_used(self):
  a,b=self.records();b['hint']['checkpoint_candidate']=self.b;self.assertEqual(summarize([a,b])['observed_transitions'],[])
 def test_retention(self):
  for i in range(LIMIT+2):self.rec.append(self.observation(6,nonce=f'{i:032x}'))
  self.assertEqual(len(self.rec.load()),LIMIT)
 def test_corrupt_archive_preserved(self):
  a,b=self.records();self.rec.path.write_bytes(b'bad archive')
  with self.assertRaises(zipfile.BadZipFile):self.rec.append(a)
  self.assertEqual(self.rec.path.read_bytes(),b'bad archive')
 def test_capture_callback(self):
  a,b=self.records();log=self.folder/'events.jsonl';log.write_text(''.join(json.dumps(r)+'\n' for r in b['events']));ch=b['challenge'];self.assertTrue(self.rec.capture(self.g,self.menu,log,lambda:ch,ch,lambda:b['captured_utc']));self.assertEqual(self.rec.load()[0],b)
 def test_integrated_gate_callback(self):
  from menu_bridge import integrated_tick
  a,b=self.records();ch=b['challenge'];out=[];log=self.folder/'events.jsonl';log.write_text(''.join(json.dumps(r)+'\n' for r in b['events']))
  result=integrated_tick(None,None,None,self.folder,None,lambda:None,lambda:ch,lambda p:True,{},lambda _:None,self.folder/'history.json',clock=lambda:b['captured_utc'],gate_factory=lambda r,f:lambda read,st:self.g,event_trace=log,diagnostic_gate=lambda g,c:out.append((g,c)))
  self.assertEqual(len(out),1);self.assertEqual(out[0],(self.g,ch));self.assertFalse(result['write_authorized']);self.assertEqual(result['event_name_candidate']['checkpoint_candidate'],self.d)

 def test_slow_scan_archive_only(self):
  from eventos_guardado import candidate_hint,publishable_hint
  b=self.observation(6,delay=181);self.assertIsNotNone(b['hint']);ch=b['challenge'];t=b['captured_utc'];self.assertIsNone(candidate_hint(self.rows[:6],self.g,ch,t));self.assertFalse(publishable_hint(b['hint'],(ch['pid'],ch['nonce'],ch['loads']),t,self.g['status'],ch))
 def test_invalidated_gate_is_archived_without_hint(self):
  a,b=self.records();ch=b['challenge'];t=b['captured_utc'];r=make_observation(self.g,closed_state('FILE_GATE_CHANGED'),self.rows[:6],ch,ch,t);self.assertIsNone(r['hint']);self.assertEqual(summarize([a,r])['observed_transitions'],[])
 def test_only_completed_cursor_triggers_scan(self):
  log=self.folder/'events.jsonl';a,b=self.records();ch=b['challenge'];log.write_text(''.join(json.dumps(r)+'\n' for r in b['events']));self.assertTrue(completed_cursor(log,ch));log.write_text(''.join(json.dumps(r)+'\n' for r in b['events'][:4]));self.assertFalse(completed_cursor(log,dict(ch,observer_cursor=dict(ch['observer_cursor'],seq=4))))
