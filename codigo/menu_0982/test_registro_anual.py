import copy,unittest
from pathlib import Path
import test_coordinador_temporada as fixtures
from registro_anual import open_ledger,reserve
from puente_temporada import cycle,menu_projection
from registro import register,new_career,set_enabled

class Annual(unittest.TestCase):
 def setUp(self):
  self.f=fixtures.TestWorker();self.f.setUp();self.addCleanup(self.f.doCleanups);self.ledger=open_ledger(self.f.root/'annual.sqlite3');self.addCleanup(self.ledger.close)
  self.state=self.f.go();self.f.payload['data']['rows'][0].update(ca=110,pa=130)
 def claim(self):return reserve(self.f.reg,self.ledger,self.state,self.f.payload)
 def test_repeat(self):
  self.assertEqual(self.claim()['counts'],{'NEW_PREVIEW_RESERVATION':1});self.assertEqual(self.claim()['counts'],{'SAME_PREVIEW':1});self.assertEqual(self.ledger.execute('select count(*) from annual_preview').fetchone()[0],1)
 def move(self,parent,cid=None):
  h='f'*64;cid=cid or self.f.cid;register(self.f.reg,h,cid,parent,20280622,self.f.snap['build'],'another','explicit_descendant' if parent else 'explicit_new_root','1'*64,1)
  self.state.update(checkpoint=h,date=20280622,career=cid);self.f.payload['report'].update(checkpoint=h,end='2028-06-22');self.f.payload['calendar'].update(checkpoint=h,date='2028-06-22')
 def test_descendant(self):self.claim();self.move(self.f.bh);self.assertEqual(self.claim()['counts'],{'EXISTING_ANNUAL_PREVIEW_REVIEW':1})
 def test_branch(self):self.claim();self.move(self.f.ah);self.assertEqual(self.claim()['counts'],{'OTHER_BRANCH_REVIEW':1})
 def test_disabled(self):set_enabled(self.f.reg,self.f.cid,False);self.assertRaises(ValueError,self.claim)
 def test_waiting_not_reserved(self):self.f.payload['calendar']['groups'][0]['status']='PENDING_FIXTURES';self.assertEqual(self.claim()['counts'],{'WAITING_CALENDAR':1});self.assertEqual(self.ledger.execute('select count(*) from annual_preview').fetchone()[0],0)
 def test_history(self):
  with self.f.reg:self.f.reg.execute('insert into history values(?,?,?,?,?,?,?,?,?,?,?,?)',(self.f.bh,'2027/28',1,20000101,'Test',110,130,110,130,0,0,'test'))
  self.assertEqual(self.claim()['counts'],{'HISTORY_ON_CHAIN':1})
 def test_duplicate_atomic(self):self.f.payload['proposal']['rows']*=2;self.assertRaises(ValueError,self.claim);self.assertEqual(self.ledger.execute('select count(*) from annual_preview').fetchone()[0],0)
 def test_unsafe(self):self.f.payload['report']['write_authorized']=True;self.assertRaises(ValueError,self.claim)
 def test_cycle(self):
  ch=dict(schema=1,pid=1,nonce='a'*32,loads=1,utc=100)
  r=cycle(self.f.reg,self.f.cache,self.ledger,self.f.folder,self.f.w,self.f.read,lambda:ch,lambda p:True,clock=lambda:100)
  self.assertEqual(r['annual']['counts'],{'NEW_PREVIEW_RESERVATION':1});self.assertFalse(r['write_authorized'])
  state=dict(status='KNOWN_STATE_READ_ONLY',local_enabled=True,career=r['career'],checkpoint=r['checkpoint'],date=r['date'],count=r['players'],pid=1,nonce='a'*32,loads=1)
  self.assertEqual(menu_projection(state,r,ch,100)['status'],'PREVIEW_CACHED');self.assertEqual(menu_projection(state,r,ch,281)['status'],'WAITING_GENERIC_PREVIEW');state['loads']=2;self.assertEqual(menu_projection(state,r,ch,100)['status'],'WAITING_GENERIC_PREVIEW')
 def test_invalid_session(self):self.assertEqual(cycle(self.f.reg,self.f.cache,self.ledger,self.f.folder,self.f.w,self.f.read,lambda:{},lambda p:True)['status'],'WAITING_SESSION')

class Continuity(unittest.TestCase):
 def setUp(self):
  self.f=fixtures.TestWorker();self.f.setUp();self.addCleanup(self.f.doCleanups)
  self.a=self.f.read();self.b=copy.deepcopy(self.a);self.b['game_date']=20280622;self.b['players'][0]['currentAbility']=111
  self.ch=dict(schema=1,pid=1,nonce='a'*32,loads=1,utc=100)
 def go(self):
  from continuidad_observada import suggest_parent
  return suggest_parent(self.f.reg,self.a,self.b,self.ch,self.ch,100,100)
 def test_candidate(self):
  r=self.go();self.assertEqual(r['parent'],self.f.bh);self.assertFalse(r['registration_authorized']);self.assertEqual(self.f.reg.execute('select count(*) from checkpoint').fetchone()[0],2)
 def test_reload(self):self.b['saves_loaded']=2;self.assertEqual(self.go()['status'],'SESSION_CONTINUITY_UNPROVEN')
 def test_pa_changed(self):self.b['players'][0]['potentialAbility']=131;self.assertEqual(self.go()['status'],'POTENTIAL_CHANGED_REVIEW')
 def test_birth_changed(self):self.b['players'][0]['dateOfBirth']['day']=2;self.assertEqual(self.go()['status'],'IDENTITY_CONFLICT')

if __name__=="__main__":unittest.main()
