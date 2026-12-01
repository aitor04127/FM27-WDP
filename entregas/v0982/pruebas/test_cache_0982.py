import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from wdp_cache_0982 import DiskCache
class Cache(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.p=Path(self.tmp.name)/'a.fm';self.p.touch();self.h='a'*64;self.calls=[];self.fail=False
  def reader(op,p):
   self.calls.append(op)
   if self.fail:raise ValueError('failure')
   return 20280621 if op=='header' else {'sha':self.h,'rows':[]}
  self.cache=DiskCache(lambda *a,**k:None,scan=lambda p:{self.h:[self.p]},disk_factory=lambda t:SimpleNamespace(header=lambda p:reader('header',p),decode=lambda p:reader('decode',p)),hasher=lambda p:(self.h,None))
 def tearDown(self):self.tmp.cleanup()
 def cycle(self):
  def fake(reg,folder,decode_file,read_header,scan):
   def run(reader,state):scan(folder);read_header(self.p);decode_file(self.p);scan(folder);return {'status':'REGISTERED_POPULATION_CANDIDATE'}
   return run
  with patch('wdp_cache_0982.make_guard',side_effect=fake):return self.cache(None,self.p.parent)(None,None)
 def test_reuse(self):self.cycle();self.cycle();self.assertEqual(self.calls,['header','decode'])
 def test_changed_hash(self):self.cycle();self.h='b'*64;self.cycle();self.assertEqual(self.calls,['header','decode','header','decode'])
 def test_no_cache_failure(self):
  self.fail=True;self.assertRaises(ValueError,self.cycle);self.fail=False;self.cycle();self.assertEqual(self.calls,['header','header','decode'])
 def test_capacity(self):
  for n in range(4):self.h=str(n)*64;self.cycle()
  self.assertEqual(len(self.cache.decoded),2);self.assertEqual(len(self.cache.headers),4)
 def test_wrong_hash(self):
  self.cache.hasher=lambda p:('b'*64,None);self.assertRaises(ValueError,self.cycle);self.assertFalse(self.cache.headers)
if __name__=='__main__':unittest.main()
