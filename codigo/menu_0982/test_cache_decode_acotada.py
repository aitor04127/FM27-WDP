import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from wdp_cache_0982 import DiskCache

class CacheDecode(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.paths=[self.root/f'{i}.fm' for i in range(8)]
        self.hashes={p:f'{i+1:064x}' for i,p in enumerate(self.paths)};self.calls=[];self.rows=3
        class Disk:
            def decode(_,path): self.calls.append(path);return dict(sha=self.hashes[path],rows=[None]*self.rows)
        self.cache=DiskCache(lambda *a,**kw:None,scan=lambda p:{h:[p] for p,h in self.hashes.items()},disk_factory=lambda t:Disk())
    def cycle(self):
        def factory(reg,folder,*,decode_file,read_header,scan,preferred_name):
            def guard(*a):
                scan(folder)
                for path in self.paths: decode_file(path)
                return {'status':'AMBIGUOUS_SAVED_POPULATION'}
            return guard
        with patch('wdp_cache_0982.make_guard',factory):return self.cache(None,self.root)(None,None)
    def test_second_cycle_reuses_eight_distinct_decodes(self):
        self.cycle();self.cycle();self.assertEqual(len(self.calls),8);self.assertEqual(len(self.cache.decoded),8)
    def test_changed_hash_cannot_use_old_decode(self):
        self.cycle();self.hashes[self.paths[0]]='a'*64;self.cycle();self.assertEqual(len(self.calls),9)
    def test_row_budget(self):
        self.cache.MAX_DECODED_ROWS=7;self.cycle();self.assertLessEqual(sum(len(x['rows']) for x in self.cache.decoded.values()),7)
    def test_oversized_value_not_retained(self):
        self.cache.MAX_DECODED_ROWS=2;self.cycle();self.assertEqual(len(self.cache.decoded),0)
    def test_file_budget(self):
        self.cache.MAX_DECODED_FILES=3;self.cycle();self.assertEqual(len(self.cache.decoded),3)
