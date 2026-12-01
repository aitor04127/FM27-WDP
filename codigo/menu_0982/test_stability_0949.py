import copy, unittest, tempfile, json
from pathlib import Path
from unittest.mock import patch
from menu_bridge import StatePublisher,SAFE_FLAGS
from automatizacion import closed_state,probe
from menu_core import preference

class Stability(unittest.TestCase):
 def setUp(self):
  self.t=1000;self.events=[];self.p=StatePublisher(self.events.append,lambda:self.t)
  self.ch=dict(pid=21,nonce='a'*32,loads=1,utc=1000,schema=1);self.p.bind(self.ch)
  self.s=closed_state('KNOWN_STATE_READ_ONLY',**self.ch,observed_utc=self.t,career='career',checkpoint='sha',date=20280621,local_enabled=True,count=64327,history_count=17599,evaluation={'status':'PREVIEW_CACHED'})
 def seed(self):self.p.publish(self.s)
 def test_routine_refresh_keeps_snapshot_and_all_flags_closed(self):
  self.seed();self.t+=60;v=self.p.checking();self.assertEqual(v['status'],'CHECKING');self.assertEqual(v['last_read_only']['count'],64327);self.assertEqual(v['last_read_only']['observed_utc'],1000)
  for k in SAFE_FLAGS:self.assertIs(v[k],False);self.assertIs(v['last_read_only'][k],False)
  self.assertFalse(preference(None,v,self.ch,{},self.t))
 def test_intermediate_keeps_complete_preview(self):
  self.seed();partial=dict(self.s);partial.pop('evaluation');self.t+=60;partial['observed_utc']=self.t
  v=self.p.intermediate(partial);self.assertEqual(v['status'],'CHECKING');self.assertIn('evaluation',v['last_read_only'])
  final=dict(partial,evaluation={'status':'PREVIEW_CACHED','evaluated':42});v=self.p.publish(final);self.assertEqual(v['evaluation']['evaluated'],42);self.assertNotIn('last_read_only',v)
 def test_first_intermediate_is_visible(self):self.assertEqual(self.p.intermediate(self.s)['status'],'KNOWN_STATE_READ_ONLY')
 def test_pause_resume_same_session(self):
  self.seed();self.t+=120;v=self.p.publish(closed_state('WAITING_SESSION',schema=1));self.assertEqual(v['last_read_only']['history_count'],17599);self.p.bind(dict(self.ch,utc=self.t));self.assertIn('last_read_only',self.p.checking())
 def test_new_load_and_nonce_remove_old_snapshot(self):
  for change in (dict(loads=2),dict(nonce='b'*32),dict(pid=22)):
   with self.subTest(change=change):
    self.p.bind(self.ch);self.seed();self.p.bind(dict(self.ch,**change));self.assertNotIn('last_read_only',self.p.checking());self.assertEqual(self.p.publish(self.s)['status'],'SESSION_CHANGED')
 def test_definitive_errors_discard_previous(self):
  for code in ('AMBIGUOUS_SAVED_POPULATION','NO_SAVED_POPULATION_MATCH','FILE_GATE_CHANGED','UNREGISTERED_POPULATION_CANDIDATE','SESSION_CHANGED','STOPPED','BLOCKED'):
   with self.subTest(code=code):
    self.seed();self.assertNotIn('last_read_only',self.p.publish(closed_state(code,schema=1)));self.assertNotIn('last_read_only',self.p.checking())
 def test_expiry_never_renewed_by_poll(self):
  self.seed();self.t+=600;self.assertIn('last_read_only',self.p.checking());self.t+=1;self.assertNotIn('last_read_only',self.p.checking())
 def test_transient_failure_preserves_but_never_authorizes(self):
  self.seed();self.t+=1;v=self.p.publish(closed_state('WAITING_OR_READ_FAILED',schema=1,detail='timeout'));self.assertEqual(v['last_read_only']['history_count'],17599);self.assertFalse(v['write_authorized']);self.assertFalse(preference(None,v,self.ch,{},self.t))
 def test_rejects_bad_flags_and_future_time(self):
  for change in (dict(write_authorized=True),dict(ui_authorized=True),dict(native_save_identity_verified=True),dict(season_closure_verified=True),dict(observed_utc=self.t+1),dict(observed_utc=self.t-181)):
   self.seed();self.assertEqual(self.p.publish(dict(self.s,**change))['status'],'SESSION_CHANGED');self.assertNotIn('last_read_only',self.p.checking())
 def test_new_checkpoint_or_preference_replaces_previous(self):
  for change in (dict(checkpoint='new'),dict(local_enabled=False)):
   self.seed();partial=dict(self.s,**change);partial.pop('evaluation');v=self.p.intermediate(partial);self.assertEqual(v['status'],'KNOWN_STATE_READ_ONLY');self.assertNotIn('last_read_only',v)
 def test_unchanged_status_not_rewritten(self):
  self.seed();self.p.checking();self.p.checking();self.assertEqual(len(self.events),2)
 def test_copy_does_not_mutate_snapshot(self):
  self.seed();self.s['evaluation']['status']='mutated';self.assertEqual(self.p.checking()['last_read_only']['evaluation']['status'],'PREVIEW_CACHED')
 def test_explicit_pid_kept(self):
  with tempfile.TemporaryDirectory() as d:
   exe=Path(d)/'fmlibre-probe.exe';exe.touch()
   def run(args,**kw):
    self.assertEqual(args[1:4],['--pid','123','dynamic-potential']);Path(args[-1]).write_text('{}');return type('Result',(),{'returncode':0})()
   with patch('automatizacion.subprocess.run',side_effect=run):self.assertEqual(probe(exe,123),{})

class Packaging0949(unittest.TestCase):
 def test_stage_reuses_existing_reader_and_preserves_history_databases(self):
  from instalar import stage_payload,ROOT,default_probe,commit
  from registro import create,new_career
  import sqlite3
  from contextlib import closing
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);old=p/'installed';old.mkdir();c=create(old/'carreras.sqlite3');cid=new_career(c,'Girona');c.close()
   (old/'indices_historial.json').write_text('{}');reader=old/'fmlibre-probe.exe';reader.write_bytes(b'mock reader');dll=p/'dll';dll.write_bytes(b'mock DLL')
   for name in ('beta_propuestas.sqlite3','beta_anual.sqlite3'):
    with closing(sqlite3.connect(old/name)) as c, c:c.execute('create table marker (value text)');c.execute('insert into marker values (?)',(name,))
   with patch('instalar.sha',return_value=__import__('instalar').READ_ONLY_HASH):self.assertEqual(default_probe(old,{}),reader)
   stage=p/'stage';stage_payload(stage,ROOT,old,dll,reader,p,p/'python.exe')
   self.assertEqual((stage/'version.txt').read_text().splitlines()[0],'0.9.49')
   self.assertEqual((stage/'fmlibre-probe.exe').read_bytes(),b'mock reader')
   self.assertEqual(json.loads((stage/'menu_config.json').read_text())['probe'],str(reader.resolve()))
   with closing(sqlite3.connect(stage/'carreras.sqlite3')) as c:self.assertEqual(c.execute('select id,label from career').fetchone(),(cid,'Girona'))
   for name in ('beta_propuestas.sqlite3','beta_anual.sqlite3'):
    with closing(sqlite3.connect(stage/name)) as c:self.assertEqual(c.execute('select value from marker').fetchone(),(name,))
   self.assertTrue(commit(stage,old,p/'backup'));self.assertTrue((p/'backup'/'fmlibre-probe.exe').exists())
