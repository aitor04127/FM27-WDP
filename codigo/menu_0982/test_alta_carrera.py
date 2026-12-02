import copy,json,tempfile,unittest
from pathlib import Path
from registro import create,identify,history,set_enabled,BUILD
from alta_carrera import compare,enroll,SAVE_BUILD
from history_export import export
from automatizacion import resolve

def example(n=100,date=20280621):
 p=[dict(uid=i+1,name='Jugador '+str(i),fullName=None,dateOfBirth=dict(year=2000,month=1,day=1),age=28,clubUid=1,nationUid=1,positions=['st'],contractExpires=None,currentAbility=100,potentialAbility=130) for i in range(n)]
 s=dict(schema=1,build=BUILD,game_date=date,saves_loaded=1,players=p)
 d=dict(sha='a'*64,date=date,build=SAVE_BUILD,rows=[dict(index=i+1,uid=x['uid'],birth=20000101,ca=100,pa=130,name=x['name']) for i,x in enumerate(p)])
 return d,s
class Alta(unittest.TestCase):
 def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.c=create(Path(self.tmp.name)/'db');self.d,self.s=example()
 def tearDown(self):self.c.close();self.tmp.cleanup()
 def root(self):return enroll(self.c,self.d,self.s,self.s,label='Nueva',confirmed=True)
 def child(self):
  d,s=copy.deepcopy((self.d,self.s));d['sha']='b'*64;d['date']=s['game_date']=20290621;return d,s
 def test_register(self):
  r=self.root();self.assertEqual(identify(self.c,self.s)['status'],'KNOWN_POPULATION_STATE');self.assertEqual(history(self.c,r['checkpoint']),[]);self.assertFalse(r['write_authorized']);self.assertEqual(self.c.execute('select enabled from career').fetchone()[0],0)
 def disk_word(self,d,word=9694864,counter=2):
  from lectura_guardado import FLAGS
  d['words']=dict(status='OPAQUE_WORDS_OBSERVED',word_at_36=word,word_at_46=counter,**FLAGS)
 def test_disk_word_persisted_with_sha(self):
  self.disk_word(self.d);r=self.root();row=self.c.execute('select evidence_json from enrolled_reference').fetchone();e=json.loads(row[0]);self.assertEqual(e['disk_identity_observation']['sha'],r['checkpoint']);self.assertFalse(e['native_save_identity_verified'])
 def test_disk_word_mismatch_blocks_child(self):
  self.disk_word(self.d);root=self.root();d,s=self.child();self.disk_word(d,8212930)
  with self.assertRaisesRegex(ValueError,'contradictoria'):enroll(self.c,d,s,s,parent=root['checkpoint'],confirmed=True)
  self.assertEqual(self.c.execute('select count(*) from checkpoint').fetchone()[0],1)
 def test_missing_word_blocks_known_child(self):
  self.disk_word(self.d);root=self.root();d,s=self.child();d.pop('words')
  with self.assertRaisesRegex(ValueError,'ausente'):enroll(self.c,d,s,s,parent=root['checkpoint'],confirmed=True)
 def test_counter_not_parent(self):
  self.disk_word(self.d,counter=4);root=self.root();d,s=self.child();self.disk_word(d,counter=2);child=enroll(self.c,d,s,s,parent=root['checkpoint'],confirmed=True);self.assertEqual(child['career'],root['career']);self.assertFalse(child['native_lineage_verified'])
 def test_same_word_does_not_merge_explicit_roots(self):
  self.disk_word(self.d);root=self.root();d,s=self.child();self.disk_word(d);other=enroll(self.c,d,s,s,label='Otra',confirmed=True);self.assertNotEqual(root['career'],other['career'])
 def test_legacy_parent_no_word_backwards_compatible(self):
  root=self.root();d,s=self.child();self.disk_word(d);r=enroll(self.c,d,s,s,parent=root['checkpoint'],confirmed=True);self.assertEqual(r['career'],root['career'])
 def test_conflict_after_unobserved_legacy_checkpoint(self):
  self.disk_word(self.d);root=self.root();d,s=self.child();r=enroll(self.c,d,s,s,parent=root['checkpoint'],confirmed=True)
  e=json.loads(self.c.execute('select evidence_json from enrolled_reference where checkpoint=?',(r['checkpoint'],)).fetchone()[0]);e.pop('disk_identity_observation');self.c.execute('update enrolled_reference set evidence_json=? where checkpoint=?',(json.dumps(e),r['checkpoint']));self.c.commit()
  d['date']=s['game_date']=20300621;d['sha']='c'*64;self.disk_word(d,8212930)
  with self.assertRaisesRegex(ValueError,'contradictoria'):enroll(self.c,d,s,s,parent=r['checkpoint'],confirmed=True)
 def test_no_confirmation(self):
  with self.assertRaises(ValueError):enroll(self.c,self.d,self.s,self.s,label='Nueva')
 def test_duplicate(self):
  self.root()
  with self.assertRaises(ValueError):self.root()
 def test_same_population(self):
  self.root();self.d['sha']='b'*64
  with self.assertRaises(ValueError):self.root()
 def test_identical_population_distinct_descendant(self):
  self.disk_word(self.d);root=self.root();d=copy.deepcopy(self.d);d['sha']='b'*64;self.disk_word(d,counter=3)
  r=enroll(self.c,d,self.s,self.s,parent=root['checkpoint'],confirmed=True)
  self.assertTrue(r['identical_population_distinct_checkpoint']);self.assertEqual(r['career'],root['career']);self.assertFalse(r['write_authorized'])
  self.assertEqual(identify(self.c,self.s)['status'],'AMBIGUOUS')
  self.assertEqual(resolve(self.c,self.s,self.s,[dict(path='b.fm',sha=d['sha'],status='REGISTERED_FILE')])['status'],'AMBIGUOUS')
 def test_identical_population_no_word(self):
  root=self.root();d=copy.deepcopy(self.d);d['sha']='b'*64
  with self.assertRaises(ValueError):enroll(self.c,d,self.s,self.s,parent=root['checkpoint'],confirmed=True)
 def test_identical_population_wrong_word(self):
  self.disk_word(self.d);root=self.root();d=copy.deepcopy(self.d);d['sha']='b'*64;self.disk_word(d,8212930)
  with self.assertRaises(ValueError):enroll(self.c,d,self.s,self.s,parent=root['checkpoint'],confirmed=True)
  self.assertEqual(self.c.execute('select count(*) from checkpoint').fetchone()[0],1)
 def test_identical_population_partial_decode(self):
  self.disk_word(self.d);root=self.root();d=copy.deepcopy(self.d);d['sha']='b'*64;d['rows'][0]['uid']=None
  with self.assertRaises(ValueError):enroll(self.c,d,self.s,self.s,parent=root['checkpoint'],confirmed=True)
 def test_event_history_exact_branch_only(self):
  from registro import event_registered_history,snapshot_state
  self.disk_word(self.d);root=self.root();d=copy.deepcopy(self.d);d['sha']='b'*64;r=enroll(self.c,d,self.s,self.s,parent=root['checkpoint'],confirmed=True)
  self.c.execute('insert into history values(?,?,?,?,?,?,?,?,?,?,?,?)',(r['checkpoint'],'2027/28',1,20000101,'Jugador 0',100,130,100,130,0,0,'test'));self.c.commit()
  date,_,pop,count=snapshot_state(self.s)
  g=dict(status='AMBIGUOUS_SAVED_POPULATION',uncertain=[],loads=1,date=date,population=pop,players=count,candidates=[dict(sha=x['checkpoint'],registered=True,career=x['career'],undecoded=0,matched=count) for x in (root,r)])
  h=dict(status='EVENT_NAME_POPULATION_CANDIDATE_ONLY',checkpoint_candidate=r['checkpoint'],event_cursor_correlated=True,loads=1,registration_authorized=False,native_save_identity_verified=False,native_lineage_verified=False,write_authorized=False)
  before=self.c.serialize();out=event_registered_history(self.c,g,h);self.assertEqual(out['history_count'],1);self.assertFalse(out['write_authorized']);self.assertEqual(event_registered_history(self.c,g,dict(h,checkpoint_candidate=root['checkpoint']))['history_count'],0);self.assertEqual(before,self.c.serialize())
  self.assertIsNone(event_registered_history(self.c,g,dict(h,event_cursor_correlated=False)));self.assertIsNone(event_registered_history(self.c,g,dict(h,loads=2)));self.assertIsNone(event_registered_history(self.c,dict(g,population='f'*64),h));self.assertIsNone(event_registered_history(self.c,g,dict(h,checkpoint_candidate='c'*64)))
 def test_changed_load(self):
  s=copy.deepcopy(self.s);s['saves_loaded']=2
  with self.assertRaises(ValueError):compare(self.d,self.s,s)
 def test_wrong_date(self):
  self.d['date']-=1
  with self.assertRaises(ValueError):self.root()
 def test_wrong_birth(self):
  self.d['rows'][0]['birth']=20000102
  with self.assertRaises(ValueError):self.root()
 def test_wrong_ability(self):
  self.d['rows'][0]['pa']=131
  with self.assertRaises(ValueError):self.root()
 def test_low_coverage(self):
  for x in self.d['rows'][:6]:x['uid']=None
  with self.assertRaises(ValueError):self.root()
 def test_duplicate_index(self):
  self.d['rows'][1]['index']=1
  with self.assertRaises(ValueError):self.root()
 def test_descendant(self):
  root=self.root();d,s=self.child();r=enroll(self.c,d,s,s,parent=root['checkpoint'],confirmed=True);self.assertEqual(root['career'],r['career']);self.assertEqual(r['overlap'],100)
  state=resolve(self.c,s,s,[dict(path='new.fm',status='REGISTERED_FILE',sha=d['sha'])]);self.assertEqual(state['status'],'KNOWN_STATE_READ_ONLY');state['generation']='test';self.assertEqual(export(self.c,state,{})['records'],[])
 def test_separate_career(self):
  root=self.root();d,s=self.child();r=enroll(self.c,d,s,s,label='Otra',confirmed=True);self.assertNotEqual(root['career'],r['career']);set_enabled(self.c,r['career'],True);self.assertEqual(self.c.execute('select enabled from career where id=?',(root['career'],)).fetchone()[0],0)
 def test_rollback_date(self):
  root=self.root();d,s=self.child();d['date']=s['game_date']=20270621
  with self.assertRaises(ValueError):enroll(self.c,d,s,s,parent=root['checkpoint'],confirmed=True)
 def test_history_branch(self):
  root=self.root();d,s=self.child();r=enroll(self.c,d,s,s,parent=root['checkpoint'],confirmed=True)
  self.c.execute('insert into history values(?,?,?,?,?,?,?,?,?,?,?,?)',(r['checkpoint'],'2028/29',1,20000101,'Jugador 0',100,130,100,131,0,1,'test'));self.c.commit();self.assertEqual(len(history(self.c,r['checkpoint'])),1);self.assertEqual(len(history(self.c,root['checkpoint'])),0)
 def test_historical_pa_conflict(self):
  root=self.root();self.c.execute('insert into history values(?,?,?,?,?,?,?,?,?,?,?,?)',(root['checkpoint'],'2027/28',1,20000101,'Jugador 0',100,129,100,131,0,2,'test'));self.c.commit();d,s=self.child()
  with self.assertRaises(ValueError):enroll(self.c,d,s,s,parent=root['checkpoint'],confirmed=True)
 def test_ref_persist(self):
  root=self.root();self.c.execute('insert into history values(?,?,?,?,?,?,?,?,?,?,?,?)',(root['checkpoint'],'2027/28',1,20000101,'Jugador 0',100,130,100,130,0,0,'test'));self.c.commit();state=resolve(self.c,self.s,self.s,[dict(path='a.fm',status='REGISTERED_FILE',sha=self.d['sha'])]);state['generation']='test';self.assertEqual(export(self.c,state,{})['records'][0]['index'],1)
if __name__=='__main__':unittest.main()
