import copy,json,tempfile,unittest
from pathlib import Path
from lote_pa_0976 import select_batch,expected_after,check_disk,check_held,ROOT,PATCH_SOURCES,sha

def target(u=1,pa=150,new=151):return dict(uid=u,birth=20000101,ca=100,pa=pa,new_ca=100,new_pa=new)
def disk():return dict(game_date='2028-06-21',build='test',players=[dict(uid=i,birth='2000-01-01',ca=100,pa=150) for i in range(1,63517)])
class Tests(unittest.TestCase):
 def test_scope(self):
  r=dict(annual=dict(rows=[dict(uid=i,source='active' if i<=184 else 'archive_unverified',competition=1 if i<=184 else 2) for i in range(1,3568)]),scope={'1':dict(status='round_robin_and_table'),'2':dict(status='observed_regular_round_robin')});f=dict(changes=[target(i) for i in range(1,209)])
  m,h=select_batch(f,r);self.assertEqual(len(m['changes']),184);self.assertEqual(len(h),24);self.assertEqual(len(f['changes']),208)
  r['annual']['rows'][0]['source']='archive_unverified';self.assertRaises(ValueError,select_batch,f,r)
 def test_expected(self):
  d=dict(year=2000,month=1,day=1);b={1:(d,100,150),2:(d,100,150),3:(d,100,150)};a=expected_after(b,[target(),target(2,new=148)]);self.assertEqual([a[i][2] for i in (1,2,3)],[151,148,150]);self.assertEqual(b[1][2],150)
 def test_duplicate(self):self.assertRaises(ValueError,expected_after,{1:(dict(year=2000,month=1,day=1),100,150)},[target(),target()])
 def test_ca(self):self.assertRaises(ValueError,expected_after,{1:(dict(year=2000,month=1,day=1),100,150)},[dict(target(),new_ca=101)])
 def test_stale(self):self.assertRaises(ValueError,expected_after,{1:(dict(year=2000,month=1,day=1),100,151)},[target()])
 def test_limits(self):
  for p,n in [(150,144),(150,159),(190,192),(180,184),(150,150)]:self.assertRaises(ValueError,expected_after,{1:(dict(year=2000,month=1,day=1),100,p)},[target(pa=p,new=n)])
 def test_disk(self):
  a=disk();b=copy.deepcopy(a);b['players'][0]['pa']=151;b['players'][1]['pa']=148;ts=[target(),target(2,new=148)];self.assertEqual(check_disk(a,b,ts)['net_pa'],-1)
  b['players'][2]['pa']=151;self.assertRaises(ValueError,check_disk,a,b,ts)
 def test_disk_missing_target(self):
  a=disk();b=copy.deepcopy(a);b['players'][0]['pa']=151;self.assertRaises(ValueError,check_disk,a,b,[target(),target(2)])
 def test_journal(self):
  ts=[target(),target(2,new=148)];r=[dict(status='PREFLIGHT_MATCH',plan_sha='a',players=64327,targets=2,writes=0,native_save_identity_verified=False,season_closure_verified=False,permanent_write_authorized=False),dict(status='PERSISTENCE_TRIAL_STARTED')]+[dict(status='INTENT',uid=t['uid'],field='pa',old=t['pa'],new=t['new_pa']) for t in ts]+[dict(status='PERSISTENCE_TRIAL_HELD_VERIFIED',writes=2,players=64327,permanent_write_authorized=False)]
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'n.jsonl';p.write_text('\n'.join(map(json.dumps,r)));self.assertEqual(check_held(p,dict(plan_sha='a',changes=ts)),r);r[2]['new']=152;p.write_text('\n'.join(map(json.dumps,r)));self.assertRaises(ValueError,check_held,p,dict(plan_sha='a',changes=ts))
 def test_hashes(self):
  for n,h in PATCH_SOURCES.items():self.assertEqual(sha(ROOT/n),h)
