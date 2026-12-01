import copy,json,tempfile,unittest
from pathlib import Path
from ensayo_pa_0973 import single_target,new_load,check_restored,copy_exclusive,digest,sha

class Tests(unittest.TestCase):
 def setUp(self):
  self.m={'changes':[dict(uid=2,birth=20000101,ca=90,pa=130,new_ca=90,new_pa=132),dict(uid=1,birth=20000101,ca=90,pa=130,new_ca=90,new_pa=133)],'plan_sha':'old'}
  self.result={'annual':{'rows':[dict(uid=1,source='archive_unverified',competition=11,name='A'),dict(uid=2,source='active',competition=51,name='B')]},'scope':{'11':{'status':'observed_regular_round_robin'},'51':{'status':'round_robin_and_table'}}}
 def test_target(self):
  m,t=single_target(self.m,self.result);self.assertEqual(t['uid'],2);self.assertEqual(t['new_pa'],131);self.assertEqual(t['ca'],t['new_ca']);self.assertEqual(m['plan_sha'],digest({k:v for k,v in m.items() if k!='plan_sha'}));self.assertEqual(len(self.m['changes']),2)
 def test_no_active(self):
  self.result['annual']['rows'][1]['source']='archive_unverified'
  with self.assertRaises(ValueError):single_target(self.m,self.result)
 def test_reload(self):
  self.assertTrue(new_load((1,'a',1),(1,'b',2)))
  for x in [(1,'a',1),(1,'b',3),(2,'b',2),(1,'a',2),(1,'b',1)]:self.assertFalse(new_load((1,'a',1),x))
 def test_copy(self):
  with tempfile.TemporaryDirectory() as d:
   a,b=Path(d)/'a',Path(d)/'b';a.write_bytes(b'abc');copy_exclusive(a,b,sha(a));self.assertEqual(b.read_bytes(),b'abc')
   with self.assertRaises(FileExistsError):copy_exclusive(a,b,sha(a))
 def records(self):
  m,t=single_target(self.m,self.result)
  return m,[dict(status='PREFLIGHT_MATCH',players=64327,targets=1,writes=0,plan_sha=m['plan_sha'],native_save_identity_verified=False,season_closure_verified=False,permanent_write_authorized=False),dict(status='REVERSIBLE_TEST_STARTED'),dict(status='INTENT',uid=t['uid'],field='pa',old=t['pa'],new=t['new_pa']),dict(status='RESTORED_VERIFIED',writes=1,players=64327,test_passed=True,permanent_write_authorized=False)]
 def test_journal(self):
  m,r=self.records()
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'j';p.write_text('\n'.join(map(json.dumps,r)));self.assertEqual(check_restored(p,m),r)
   for bad in [r[:-1],r[:2]+[dict(r[2],field='ca')]+r[3:],r[:3]+[dict(r[3],test_passed=False)],r[:3]+[dict(r[3],writes=0)]]:
    p.write_text('\n'.join(map(json.dumps,bad)))
    with self.assertRaises(ValueError):check_restored(p,m)
if __name__=='__main__':unittest.main()
