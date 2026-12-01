import copy,json,tempfile,unittest
from pathlib import Path
from persistencia_0974 import TARGET,expected_after,check_disk,check_held,ORIGINAL_SOURCES,PATCH_SOURCES,ROOT,sha

def disk(pa=161):
 return dict(game_date='2028-06-21',build='27.1.1+2511875',players=[dict(uid=TARGET['uid'],birth='2003-04-15',ca=154,pa=pa),dict(uid=1,birth='2000-01-01',ca=100,pa=120)])
class Tests(unittest.TestCase):
 def test_target_only(self):
  x={14222108:({'year':2003,'month':4,'day':15},154,161),1:(None,100,120)};y=expected_after(x);self.assertEqual(y[14222108][2],162);self.assertEqual(x[14222108][2],161);self.assertEqual(x[1],y[1])
 def test_stale(self):
  self.assertRaises(ValueError,expected_after,{14222108:({'year':2003,'month':4,'day':15},154,162)})
 def test_disk(self):self.assertEqual(check_disk(disk(),disk(162))['matched'],2)
 def test_disk_nochange(self):self.assertRaises(ValueError,check_disk,disk(),disk())
 def test_disk_ca(self):
  b=disk(162);b['players'][0]['ca']=155;self.assertRaises(ValueError,check_disk,disk(),b)
 def test_disk_other(self):
  b=disk(162);b['players'][1]['pa']=121;self.assertRaises(ValueError,check_disk,disk(),b)
 def test_disk_missing(self):
  b=disk(162);b['players'].pop();self.assertRaises(ValueError,check_disk,disk(),b)
 def test_disk_date(self):
  b=disk(162);b['game_date']='2028-06-22';self.assertRaises(ValueError,check_disk,disk(),b)
 def test_journal(self):
  r=[dict(status='PREFLIGHT_MATCH',plan_sha='a',players=64327,targets=1,writes=0,native_save_identity_verified=False,season_closure_verified=False,permanent_write_authorized=False),dict(status='PERSISTENCE_TRIAL_STARTED'),dict(status='INTENT',uid=14222108,field='pa',old=161,new=162),dict(status='PERSISTENCE_TRIAL_HELD_VERIFIED',writes=1,players=64327,permanent_write_authorized=False)]
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'n.jsonl';p.write_text('\n'.join(map(json.dumps,r)));self.assertEqual(check_held(p,{'plan_sha':'a'}),r);r[-1]['writes']=2;p.write_text('\n'.join(map(json.dumps,r)));self.assertRaises(ValueError,check_held,p,{'plan_sha':'a'})
 def test_patch_hashes(self):
  for n,h in PATCH_SOURCES.items():self.assertEqual(sha(ROOT/n),h)
if __name__=='__main__':unittest.main()
