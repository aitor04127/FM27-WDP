import unittest, copy
from ensayo_pa_0973 import ready_state, wait_ready, SAVES

def ch(n='a',loads=1):return dict(pid=4,nonce=n*32,loads=loads)
def sess(c):return c['pid'],c['nonce'],c['loads']
class Tests(unittest.TestCase):
 def setUp(self):
  self.c=ch();flags=dict(write_authorized=False,native_save_identity_verified=False,season_closure_verified=False)
  self.s=dict(self.c,**flags,schema=1,status='KNOWN_STATE_READ_ONLY',observed_utc=100,ui_authorized=False,local_enabled=True,checkpoint=SAVES[2][1],date=20280621,count=64327,evaluation=dict(flags,status='PREVIEW_CACHED',motor='0.9.69',mode='exact_girona_experimental',evaluated=3567,crosschecked=3567))
 def test_valid(self):self.assertEqual(ready_state(self.s,self.c,100),'READY')
 def test_transient(self):self.assertEqual(ready_state(dict(status='CHECKING',last_read_only=self.s),self.c,100),'CHECKING')
 def test_other_session(self):self.assertEqual(ready_state(self.s,ch('b'),100),'MENU_OTRA_SESION')
 def test_stale(self):self.assertEqual(ready_state(self.s,self.c,281),'MENU_NO_VIGENTE')
 def test_flags(self):self.assertEqual(ready_state(dict(self.s,write_authorized=True),self.c,100),'FLAGS_INVALIDOS')
 def test_other_save(self):self.assertEqual(ready_state(dict(self.s,checkpoint='other'),self.c,100),'GUARDADO_NO_ESPERADO')
 def test_disabled(self):self.assertEqual(ready_state(dict(self.s,local_enabled=False),self.c,100),'PREVIA_DESACTIVADA')
 def test_incomplete(self):
  s=copy.deepcopy(self.s);s['evaluation']['crosschecked']=3566;self.assertEqual(ready_state(s,self.c,100),'PREVIA_INCOMPLETA')
 def test_wait(self):
  st=iter([dict(status='CHECKING'),self.s]);r={};self.assertEqual(wait_ready(lambda:self.c,lambda:next(st),sess,lambda:100,r,sleep=lambda _:None),(self.c,self.s));self.assertEqual(r['sync']['attempts'],2)
 def test_timeout(self):
  r={};self.assertRaisesRegex(ValueError,'No se sincronizo',wait_ready,lambda:self.c,lambda:dict(status='CHECKING'),sess,lambda:100,r,timeout=0);self.assertEqual(r['sync']['reason'],'CHECKING')
 def test_race(self):
  c=iter([self.c,ch('b'),self.c,self.c]);r={};self.assertEqual(wait_ready(lambda:next(c),lambda:self.s,sess,lambda:100,r,sleep=lambda _:None),(self.c,self.s));self.assertEqual(r['sync']['attempts'],2)
if __name__=='__main__':unittest.main()
