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
