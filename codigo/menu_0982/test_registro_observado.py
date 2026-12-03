import json,tempfile,unittest,zipfile,copy
from pathlib import Path
from registro import create,new_career,register,BUILD
from registro_observado import project,resolve,NAME
from diagnostico_sesion import DiagnosticRecorder
ROOT=Path(__file__).resolve().parents[2]
A,B,C='a'*64,'b'*64,'c'*64
DATE=20260713
class ObservedRegistry(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.folder=Path(self.tmp.name)
  self.reg=create(self.folder/'production.db');self.addCleanup(self.reg.close)
  with zipfile.ZipFile(ROOT/'evidencia/diagnostico_sesion_20261202/WDP_DIAGNOSTICO_EJEMPLO_OFFLINE.zip') as z:
   self.records=[json.loads(z.read(n)) for n in z.namelist() if n.startswith('observaciones/')]
  self.a=self.records[0]['hint']['checkpoint_candidate'];self.b=self.records[1]['hint']['checkpoint_candidate']
 def anchor(self,sha,parent=None,cid=None,date=DATE):
  cid=cid or new_career(self.reg,'test');register(self.reg,sha,cid,parent,date,BUILD,'test','explicit_descendant' if parent else 'explicit_new_root','f'*64,15941);return cid
 def test_real_replay_and_anchor(self):
  cid=self.anchor(self.a);before=(self.folder/'production.db').read_bytes();p=project(self.folder,self.records,self.reg)
  self.assertEqual(p['components'][0]['career_candidate'],cid);self.assertEqual(p['components'][0]['parent_candidates'],{self.b:[self.a]});self.assertFalse(p['write_authorized']);self.assertEqual(before,(self.folder/'production.db').read_bytes())
  self.assertEqual(self.reg.execute('SELECT count(*) FROM checkpoint').fetchone()[0],1)
 def test_persistence_beyond_zip_retention(self):
  p=project(self.folder,self.records,self.reg);self.assertEqual(project(self.folder,[],self.reg),p);self.assertEqual(project(self.folder,self.records,self.reg),p)
 def test_anchor_added_later(self):
  p=project(self.folder,self.records,self.reg);self.assertIsNone(p['components'][0]['career_candidate']);cid=self.anchor(self.a);self.assertEqual(project(self.folder,[],self.reg)['components'][0]['career_candidate'],cid)
 def test_two_registered_careers_conflict(self):
  self.anchor(self.a);self.anchor(self.b);p=project(self.folder,self.records,self.reg)['components'][0];self.assertEqual(p['status'],'CONFLICT');self.assertIn('MULTIPLE_REGISTERED_CAREERS',p['issues']);self.assertIsNone(p['career_candidate'])
 def test_same_word_not_merge(self):
  cid=self.anchor(A);p=resolve({A:(9,DATE),B:(9,DATE)},[],set(),self.reg);self.assertEqual(len(p['components']),2);self.assertEqual([x['career_candidate'] for x in p['components']],[cid,None])
 def test_branching(self):
  cid=self.anchor(A);p=resolve({x:(9,DATE) for x in (A,B,C)},[(A,B),(A,C)],set(),self.reg)['components'][0];self.assertEqual(p['career_candidate'],cid);self.assertEqual(p['parent_candidates'],{B:[A],C:[A]})
 def test_multiple_parents(self):
  p=resolve({x:(9,DATE) for x in (A,B,C)},[(A,C),(B,C)],set(),self.reg)['components'][0];self.assertIn('MULTIPLE_OBSERVED_PARENTS',p['issues'])
 def test_cycles_and_word_conflicts(self):
  p=resolve({A:(9,DATE),B:(10,DATE)},[(A,B),(B,A)],set(),self.reg)['components'][0];self.assertIn('OBSERVED_CYCLE',p['issues']);self.assertIn('CONTRADICTORY_WORDS',p['issues'])
 def test_registry_parent_conflict(self):
  cid=self.anchor(A);self.anchor(C,parent=A,cid=cid);p=resolve({x:(9,DATE) for x in (A,B,C)},[(A,B),(B,C)],set(),self.reg)['components'][0];self.assertIn('REGISTERED_PARENT_MISMATCH',p['issues'])
 def test_metadata_conflict(self):
  p=resolve({A:(9,DATE+1),B:(9,DATE)},[(A,B)],{B},self.reg)['components'][0];self.assertIn('CONTRADICTORY_NODE_METADATA',p['issues']);self.assertIn('DATE_ROLLBACK',p['issues'])
 def test_forged_record(self):
  r=copy.deepcopy(self.records);r[1]['hint']['checkpoint_candidate']=C;p=project(self.folder,r,self.reg);self.assertEqual(p['nodes'],1);self.assertEqual(p['edges'],0)
 def test_bundle_integration(self):
  cid=self.anchor(self.a);rec=DiagnosticRecorder(self.folder,self.reg)
  for r in self.records:self.assertTrue(rec.append(r))
  self.assertFalse(rec.append(self.records[-1]));self.assertTrue((self.folder/NAME).exists())
  with zipfile.ZipFile(rec.path) as z:p=json.loads(z.read('resumen.json'))['registry_projection'];self.assertEqual(p['components'][0]['career_candidate'],cid)
 def test_duplicate_updates_new_anchor(self):
  rec=DiagnosticRecorder(self.folder,self.reg)
  for r in self.records:rec.append(r)
  cid=self.anchor(self.a);self.assertTrue(rec.append(self.records[-1]));self.assertFalse(rec.append(self.records[-1]))
  with zipfile.ZipFile(rec.path) as z:self.assertEqual(json.loads(z.read('resumen.json'))['registry_projection']['components'][0]['career_candidate'],cid)

class PathRegistry(unittest.TestCase):
 setUp=ObservedRegistry.setUp
 anchor=ObservedRegistry.anchor
 def absolute_records(self):
  from diagnostico_sesion import make_observation
  out=[]
  for r in copy.deepcopy(self.records):
   g=r['gate'];prefix='C:\\FM\\games\\'
   g['inventory']={h:[prefix+p for p in paths] for h,paths in g['inventory'].items()}
   for c in g['candidates']:c['aliases']=[prefix+p for p in c['aliases']]
   out.append(make_observation(g,r['menu'],r['events'],r['challenge'],r['challenge'],r['captured_utc']))
  return out
 def test_path_index_persists(self):
  records=self.absolute_records();cid=self.anchor(self.a);p=project(self.folder,records,self.reg)
  self.assertEqual(len(p['path_index']),2)
  self.assertEqual({v['versions'][0]['career_candidate'] for v in p['path_index'].values()},{cid})
  self.assertEqual(project(self.folder,[],self.reg),p)
  self.assertEqual(project(self.folder,records,self.reg),p)
 def test_no_absolute_path_claim_on_old_replay(self):
  self.assertEqual(project(self.folder,self.records,self.reg)['path_index'],{})
 def test_overwritten_path_versions(self):
  from registro_observado import path_summary
  nodes={A:(9,DATE),B:(9,DATE+1)};components=resolve(nodes,[],set(),self.reg)['components']
  result=path_summary([('k',A,'C:/games/test.fm',1,1),('k',B,'C:/games/test.fm',2,2)],nodes,components)['k']
  self.assertEqual(result['status'],'MULTIPLE_VERSIONS_RECHECK_CONTENT');self.assertEqual([x['sha'] for x in result['versions']],[B,A]);self.assertFalse(result['write_authorized']);self.assertIsNone(result['versions'][0]['career_candidate'])
 def test_overwritten_by_other_career(self):
  from registro_observado import path_summary
  self.anchor(A);self.anchor(B)
  nodes={A:(9,DATE),B:(10,DATE)};components=resolve(nodes,[],set(),self.reg)['components']
  result=path_summary([('k',A,'C:/games/test.fm',1,1),('k',B,'C:/games/test.fm',2,2)],nodes,components)['k']
  self.assertEqual(result['status'],'PATH_CONFLICT_RECHECK_CONTENT');self.assertFalse(result['registration_authorized'])
 def test_windows_path_normalization(self):
  from registro_observado import path_key
  self.assertEqual(path_key('C:/Games/A.FM'),path_key(r'c:\games\a.fm'))
  self.assertNotEqual(path_key('C:/Games/A.fm'),path_key('D:/Games/A.fm'))
  self.assertNotEqual(path_key('C:/Games/A.fm'),path_key('C:/Other/A.fm'))
  self.assertIsNone(path_key('A.fm'));self.assertIsNone(path_key('C:A.fm'));self.assertIsNone(path_key('C:/A.fm:stream'))
  self.assertIsNone(path_key(r'\\?\C:\A.fm'))
 def test_same_content_different_paths_remain_aliases(self):
  from registro_observado import path_summary
  cid=self.anchor(A);nodes={A:(9,DATE)};components=resolve(nodes,[],set(),self.reg)['components']
  result=path_summary([('k',A,'C:/games/a.fm',1,1),('j',A,'D:/games/a.fm',2,2)],nodes,components)
  self.assertEqual(len(result),2);self.assertEqual({x['versions'][0]['career_candidate'] for x in result.values()},{cid})
 def overwrite_records(self,word=None):
  from diagnostico_sesion import make_observation
  from eventos_guardado import name_hash
  a,b=self.absolute_records();g=b['gate'];rows=b['events'];oldpath=a['gate']['inventory'][self.a][0]
  del g['inventory'][self.a];g['candidates']=[c for c in g['candidates'] if c['sha']!=self.a]
  g['inventory'][self.b]=[oldpath]
  for c in g['candidates']:
   if c['sha']==self.b:
    c['aliases']=[oldpath]
    if word is not None:c['disk_identity_candidate']=word
  for field in rows[3]['detail']['fields']:
   if field['key']==1818715758:field['value']['evidence']['sha256']=name_hash(oldpath)
  b=make_observation(g,b['menu'],rows,b['challenge'],b['challenge'],b['captured_utc'])
  return a,b
 def test_normal_save_same_path_observed_edge(self):
  from diagnostico_sesion import summarize
  a,b=self.overwrite_records();self.assertEqual(b['hint']['checkpoint_candidate'],self.b)
  s=summarize([a,b]);self.assertEqual(len(s['observed_transitions']),1)
  edge=s['observed_transitions'][0];self.assertEqual(edge['transition_kind'],'SAME_PATH_NEW_CONTENT_CANDIDATE');self.assertFalse(edge['write_authorized']);self.assertFalse(edge['source_bytes_at_load_verified'])
  cid=self.anchor(self.a);p=project(self.folder,[a,b],self.reg);self.assertEqual(p['components'][0]['career_candidate'],cid);self.assertEqual(len(p['path_index']),1)
  path=next(iter(p['path_index'].values()));self.assertEqual(path['status'],'MULTIPLE_VERSIONS_RECHECK_CONTENT');self.assertEqual(len(path['versions']),2)
 def test_same_path_different_word_never_links(self):
  from diagnostico_sesion import summarize
  a,b=self.overwrite_records(word=8212930);self.assertEqual(summarize([a,b])['observed_transitions'],[])
  p=project(self.folder,[a,b],self.reg);self.assertEqual(len(p['components']),2);self.assertEqual(next(iter(p['path_index'].values()))['status'],'PATH_CONFLICT_RECHECK_CONTENT')

class MultifactorPersistence(unittest.TestCase):
 setUp=ObservedRegistry.setUp
 anchor=ObservedRegistry.anchor
 def advice(self,record):
  from identidad_carrera import result
  from identidad_multifactor import combine,context_record
  from lectura_guardado import SAVE_BUILD, FLAGS
  sha=record['hint']['checkpoint_candidate'];gate=record['gate']
  p=next(x for x in json.loads((ROOT/'evidencia/registro_observado_20261202/perfiles_reales.json').read_text())['profiles'] if x['sha']==sha)
  word=p['word_candidate'];date=int(p['date'].replace('-',''))
  raw=dict(p,date=date,build=SAVE_BUILD,words=dict(status='OPAQUE_WORDS_OBSERVED',word_at_36=word,word_at_46=1,**FLAGS))
  profiles={sha:context_record(sha,raw,date,word)}
  advice=result('CAREER_CANDIDATE_ONLY',career_candidate='fixture')
  advice['multifactor']=combine(advice,gate,[],profiles,[],record['hint'])
  self.assertEqual(advice['multifactor']['status'],'MULTIFACTOR_FILE_CANDIDATE_ONLY')
  return advice
 def capture(self,r,advice=None,read_ch=None):
  from registro_observado import capture_multifactor
  log=self.folder/'events.jsonl';log.write_text(''.join(json.dumps(e)+'\n' for e in r['events']))
  return capture_multifactor(self.folder/'local',self.reg,r['gate'],advice or self.advice(r),log,read_ch or (lambda:r['challenge']),r['challenge'],lambda:r['captured_utc'],lambda:None)
 def test_cli_capture_and_save_as_with_archived_real_profiles(self):
  cid=self.anchor(self.a);before=(self.folder/'production.db').read_bytes()
  self.assertEqual(self.capture(self.records[0])['status'],'OBSERVATION_RECORDED')
  self.assertEqual(self.capture(self.records[1])['status'],'OBSERVATION_RECORDED')
  p=project(self.folder/'local',[],self.reg)
  self.assertEqual((p['nodes'],p['edges'],len(p['context_references'])),(2,1,2))
  self.assertEqual(p['components'][0]['career_candidate'],cid)
  self.assertEqual(p['components'][0]['parent_candidates'],{self.b:[self.a]})
  self.assertEqual(before,(self.folder/'production.db').read_bytes());self.assertFalse(p['write_authorized'])
 def test_repeat_is_idempotent(self):
  r=self.records[0];self.capture(r);self.assertEqual(self.capture(r)['status'],'OBSERVATION_ALREADY_RECORDED')
  self.assertEqual(len(DiagnosticRecorder(self.folder/'local').load()),1)
 def test_no_capture_for_ambiguous_advice(self):
  r=self.records[0];a=self.advice(r);a['multifactor']['status']='MULTIFACTOR_AMBIGUOUS_FILE'
  self.assertEqual(self.capture(r,a)['status'],'OBSERVATION_NOT_RECORDED');self.assertFalse((self.folder/'local').exists())
 def test_context_hash_tamper_no_capture(self):
  r=self.records[0];a=self.advice(r);p=next(x['profile'] for x in a['multifactor']['candidates'] if x['profile'] is not None);p['configuration_hash']='f'*64
  self.assertEqual(self.capture(r,a)['status'],'OBSERVATION_NOT_RECORDED');self.assertFalse((self.folder/'local').exists())
 def test_permission_rejected(self):
  r=self.records[0];a=self.advice(r);a['write_authorized']=True
  self.assertEqual(self.capture(r,a)['status'],'OBSERVATION_NOT_RECORDED')
 def test_event_cursor_mismatch(self):
  r=self.records[0];a=self.advice(r);a['multifactor']['event']['request_seq']+=1
  self.assertEqual(self.capture(r,a)['status'],'OBSERVATION_NOT_RECORDED')
 def test_cursor_changes_during_capture(self):
  r=self.records[0];ch=r['challenge'];last=dict(ch,observer_cursor=dict(ch['observer_cursor'],seq=ch['observer_cursor']['seq']+1));states=iter([ch,ch,last])
  self.assertEqual(self.capture(r,read_ch=lambda:next(states))['status'],'OBSERVATION_NOT_RECORDED')
 def test_profile_survives_zip_removal(self):
  self.capture(self.records[0]);folder=self.folder/'local';p=project(folder,[],self.reg)
  self.assertEqual(len(p['context_references']),1);(folder/'WDP_DIAGNOSTICO.zip').unlink()
  self.assertEqual(project(folder,[],self.reg),p)
 def test_profile_does_not_join_by_word(self):
  self.capture(self.records[1]);p=project(self.folder/'local',[],self.reg)
  self.assertEqual(p['edges'],0);self.assertIsNone(p['components'][0]['career_candidate'])
 def test_automatic_capture_opt_in_load_save_and_dedup(self):
  from registro_observado import AutomaticObservationRecorder,AUTO_FLAG,AUTO_TOKEN
  cid=self.anchor(self.a);before=(self.folder/'production.db').read_bytes()
  local=self.folder/'local';log=self.folder/'events.jsonl';r=self.records[0];traces=[]
  log.write_text(''.join(json.dumps(e)+'\n' for e in r['events']))
  from unittest.mock import Mock
  identity=Mock(return_value={'status':'LOCAL_OBSERVED_UUID_REUSED'})
  observer=AutomaticObservationRecorder(local,self.folder/'plugin',self.folder/'saves',log,lambda:r['challenge'],lambda:r['captured_utc'],lambda stage,**k:traces.append((stage,k)),local_identity=identity)
  self.assertFalse(observer.wants(r['gate'],r['challenge']));self.assertFalse(local.exists())
  local.mkdir();(local/AUTO_FLAG).write_text(AUTO_TOKEN)
  self.assertTrue(observer.wants(r['gate'],r['challenge']))
  self.assertEqual(observer.record(self.reg,r['gate'],self.advice(r),r['challenge'],lambda:None)['status'],'OBSERVATION_RECORDED')
  self.assertFalse(observer.wants(r['gate'],r['challenge']))
  self.assertEqual(identity.call_count,1)
  identity.side_effect=ValueError('local store unavailable')
  r=self.records[1];log.write_text(''.join(json.dumps(e)+'\n' for e in r['events']))
  self.assertEqual(observer.record(self.reg,r['gate'],self.advice(r),r['challenge'],lambda:None)['status'],'OBSERVATION_RECORDED')
  self.assertEqual(identity.call_count,2);self.assertTrue(any(x[0]=='automatic_local_identity_error' for x in traces))
  p=project(local,[],self.reg);self.assertEqual((p['nodes'],p['edges'],len(p['context_references'])),(2,1,2));self.assertEqual(p['components'][0]['career_candidate'],cid)
  self.assertEqual({x['menu']['capture_origin'] for x in DiagnosticRecorder(local).load()},{'MENU_MULTIFACTOR_READ_ONLY'})
  self.assertEqual((self.folder/'production.db').read_bytes(),before)
 def test_automatic_observer_refuses_stale_and_nonisolated(self):
  from registro_observado import AutomaticObservationRecorder,AUTO_FLAG,AUTO_TOKEN
  r=self.records[0];log=self.folder/'events.jsonl';log.write_text(''.join(json.dumps(e)+'\n' for e in r['events']))
  local=self.folder/'local';local.mkdir();(local/AUTO_FLAG).write_text(AUTO_TOKEN)
  obs=AutomaticObservationRecorder(local,self.folder/'plugin',self.folder/'saves',log,lambda:dict(r['challenge'],utc=r['captured_utc']+181),lambda:r['captured_utc']+181,lambda *a,**k:None)
  self.assertFalse(obs.wants(r['gate'],r['challenge']))
  obs.saves=local;self.assertFalse(obs.enabled());self.assertFalse((local/NAME).exists())
 def test_automatic_observer_marker_removed_before_capture(self):
  from registro_observado import AutomaticObservationRecorder,AUTO_FLAG,AUTO_TOKEN
  r=self.records[0];log=self.folder/'events.jsonl';log.write_text(''.join(json.dumps(e)+'\n' for e in r['events']))
  local=self.folder/'local';local.mkdir();flag=local/AUTO_FLAG;flag.write_text(AUTO_TOKEN)
  obs=AutomaticObservationRecorder(local,self.folder/'plugin',self.folder/'saves',log,lambda:r['challenge'],lambda:r['captured_utc'],lambda *a,**k:None)
  self.assertTrue(obs.wants(r['gate'],r['challenge']));flag.unlink()
  self.assertIsNone(obs.record(self.reg,r['gate'],self.advice(r),r['challenge'],lambda:None));self.assertFalse((local/NAME).exists())

 def test_partial_diagnostic_cannot_enter_observed_graph(self):
  from registro_observado import AutomaticObservationRecorder,AUTO_FLAG,AUTO_TOKEN
  r=copy.deepcopy(self.records[0]);a=self.advice(r);m=a['multifactor'];sha=m['file_candidate'];m.update(status='MULTIFACTOR_PARTIAL_FILE_CANDIDATE_ONLY',file_candidate=None,partial_file_candidate=sha)
  for c in r['gate']['candidates']:
   if c['sha']==sha:c['matched']-=1;c['undecoded']=1
  self.assertEqual(self.capture(r,a)['status'],'OBSERVATION_NOT_RECORDED')
  local=self.folder/'local';local.mkdir();(local/AUTO_FLAG).write_text(AUTO_TOKEN)
  obs=AutomaticObservationRecorder(local,self.folder/'plugin',self.folder/'saves',self.folder/'events.jsonl',lambda:r['challenge'],lambda:r['captured_utc'],lambda *a,**k:None)
  self.assertTrue(obs.wants(r['gate'],r['challenge']));self.assertEqual(obs.record(self.reg,r['gate'],a,r['challenge'],lambda:None)['status'],'OBSERVATION_NOT_RECORDED');self.assertFalse((local/NAME).exists())
  from registro_observado import PARTIAL_NAME
  self.assertFalse((local/PARTIAL_NAME).exists())

 def test_full_capture_provenance_survives_zip_removal(self):
  import sqlite3
  from contextlib import closing
  for r in self.records:self.capture(r)
  folder=self.folder/'local';(folder/'WDP_DIAGNOSTICO.zip').unlink()
  with closing(sqlite3.connect(folder/NAME)) as db:
   receipts=[json.loads(row[0]) for row in db.execute('SELECT receipt_json FROM observed_receipt')]
  self.assertEqual({(r['operation'],r['sha']) for r in receipts},{('LOAD',self.a),('SAVE',self.b)})
  self.assertEqual({r['origin'] for r in receipts},{'CLI_MULTIFACTOR_READ_ONLY'})
  self.assertTrue(all(not r['write_authorized'] for r in receipts))

 def test_cli_then_resident_same_cursor_preserves_both_origins(self):
  import sqlite3
  from contextlib import closing
  from registro_observado import capture_multifactor
  r=self.records[0];self.capture(r);local=self.folder/'local'
  result=capture_multifactor(local,self.reg,r['gate'],self.advice(r),self.folder/'events.jsonl',lambda:r['challenge'],r['challenge'],lambda:r['captured_utc'],lambda:None,origin='MENU_MULTIFACTOR_READ_ONLY')
  self.assertEqual(result['status'],'OBSERVATION_RECORDED')
  with closing(sqlite3.connect(local/NAME)) as db:
   receipts=[json.loads(row[0]) for row in db.execute('SELECT receipt_json FROM observed_receipt')]
  self.assertEqual({r['origin'] for r in receipts},{'CLI_MULTIFACTOR_READ_ONLY','MENU_MULTIFACTOR_READ_ONLY'})
  self.assertEqual(len(receipts),2)
