import unittest,tempfile,copy,sqlite3
from pathlib import Path
from contextlib import closing
from coordinador_temporada import tick,cache_open,choose_baseline,cache_get
from registro import create,register,new_career,set_enabled,snapshot_state,sha_file
from automatizacion import SaveWatcher
from test_cierre import sample
from cierre_competiciones import review
from verificar_partida import BUILD

class TestWorker(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.root=Path(self.t.name);self.folder=self.root/'saves';self.folder.mkdir();self.reg=create(self.root/'reg.sqlite3');self.addCleanup(self.reg.close);self.cache=cache_open(self.root/'cache.sqlite3');self.addCleanup(self.cache.close)
  self.a=self.folder/'old.fm';self.a.write_bytes(b'old');self.b=self.folder/'new.fm';self.b.write_bytes(b'new');self.ah=sha_file(self.a)[0];self.bh=sha_file(self.b)[0]
  self.snap=dict(schema=1,build=BUILD,game_date=20280621,saves_loaded=1,players=[dict(uid=1,name='Test',fullName=None,dateOfBirth=dict(year=2000,month=1,day=1),age=28,clubUid=1,nationUid=1,positions=['st'],contractExpires=None,currentAbility=110,potentialAbility=130)])
  d,build,p,n=snapshot_state(self.snap);self.cid=new_career(self.reg,'test');register(self.reg,self.ah,self.cid,None,20270721,build,'old','explicit_new_root','0'*64,1);register(self.reg,self.bh,self.cid,self.ah,d,build,'new','explicit_descendant',p,n);set_enabled(self.reg,self.cid,True)
  self.w=SaveWatcher();self.count=0;self.reads=0
  raw=sample();raw['checkpoint']=self.bh
  self.payload=dict(data=dict(rows=[dict(uid=1,birth='2000-01-01',ca=110,pa=130)],inactivity_candidates=[]),report=dict(baseline=self.ah,checkpoint=self.bh,start='2027-07-21',end='2028-06-21',players=1,evaluated=1,write_authorized=False,season_closure_verified=False,metrics={},inactivity_held=0),proposal=dict(rows=[dict(uid=1,competition=5,season_start=2027,status='preview_only',delta_ca=1,delta_pa=2,write_authorized=False)],inactivity=[]),calendar=review(raw))
 def read(self):self.reads+=1;return copy.deepcopy(self.snap)
 def extract(self,a,b):self.count+=1;return copy.deepcopy(self.payload)
 def go(self,read=None,extract=None):return tick(self.reg,self.cache,self.folder,self.w,read or self.read,extract or self.extract)
 def test_cache(self):
  self.assertEqual(self.go()['status'],'PREVIEW_READY');r=self.go();self.assertEqual(r['status'],'PREVIEW_CACHED');self.assertEqual(self.count,1);self.assertEqual(r['crosschecked'],1);self.assertFalse(r['write_authorized']);self.assertEqual(self.reg.execute('select count(*) from history').fetchone()[0],0)
 def test_disabled(self):set_enabled(self.reg,self.cid,False);self.assertEqual(self.go()['status'],'DISABLED');self.assertEqual(self.count,0)
 def test_new_unknown(self):
  (self.folder/'other.fm').write_bytes(b'unknown');r=self.go();self.assertEqual(len(r['unregistered_files']),1);self.assertEqual(self.reg.execute('select count(*) from checkpoint').fetchone()[0],2)
 def test_unknown_population(self):self.snap['players'][0]['currentAbility']=111;self.assertEqual(self.go()['status'],'UNKNOWN_STATE');self.assertEqual(self.count,0)
 def test_no_baseline(self):self.a.unlink();self.assertEqual(self.go()['status'],'WAITING_REGISTERED_BASELINE')
 def test_other_career(self):
  self.reg.execute('UPDATE checkpoint SET career=? WHERE sha=?',(new_career(self.reg,'other'),self.ah));self.reg.commit();self.assertRaises(ValueError,self.go)
 def test_load_changed(self):
  def r():
   x=self.read()
   if self.reads>=3:x['saves_loaded']=2
   return x
  self.assertEqual(self.go(read=r)['status'],'STATE_CHANGED_DURING_EXTRACTION');self.assertIsNone(cache_get(self.cache,self.ah,self.bh))
 def test_disable_during_extraction(self):
  def e(a,b):set_enabled(self.reg,self.cid,False);return self.extract(a,b)
  self.assertEqual(self.go(extract=e)['status'],'STATE_OR_SETTING_CHANGED');self.assertIsNone(cache_get(self.cache,self.ah,self.bh))
 def test_file_change(self):
  def e(a,b):a.write_bytes(b'changed');return self.extract(a,b)
  self.assertRaises(ValueError,self.go,extract=e);self.assertIsNone(cache_get(self.cache,self.ah,self.bh))
 def test_mismatch(self):self.payload['data']['rows'][0]['ca']=109;self.assertEqual(self.go()['status'],'CANDIDATE_MISMATCH')
 def test_unsafe(self):self.payload['proposal']['rows'][0]['write_authorized']=True;self.assertRaises(ValueError,self.go)
 def test_wrong_checkpoint(self):self.payload['report']['checkpoint']='wrong';self.assertRaises(ValueError,self.go)
 def test_corrupt_cache(self):
  self.go();self.cache.execute('update evaluations set payload=?',('{}',));self.cache.commit();self.assertRaises(ValueError,self.go)
 def test_reloaded_old(self):
  self.go();self.snap['game_date']=20270721;d,b,p,n=snapshot_state(self.snap);self.reg.execute('update checkpoint set population=? where sha=?',(p,self.ah));self.reg.commit();self.assertEqual(self.go()['status'],'WAITING_REGISTERED_BASELINE')
if __name__=='__main__':unittest.main()

class AnnualBaseline(unittest.TestCase):
 def test_nearest_anniversary(self):
  from unittest.mock import patch
  chain=[dict(career='x',date=20280621,count=10,build='b',sha='c'),dict(career='x',date=20271021,count=10,build='b',sha='recent'),dict(career='x',date=20270621,count=10,build='b',sha='annual')]
  state=dict(career='x',date=20280621,count=10,checkpoint='c')
  with patch('coordinador_temporada.ancestors',return_value=chain),patch('coordinador_temporada.registered_path',side_effect=lambda files,sha:sha):
   self.assertEqual(choose_baseline(None,state,[],annual=True),('annual','annual'))
   self.assertEqual(choose_baseline(None,state,[]),('recent','recent'))
