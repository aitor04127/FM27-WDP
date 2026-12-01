import unittest
from diagnostico_0982 import difference,index,inventory,sha,execute
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

def s(*p,**kwargs):return dict(schema=1,build='test',game_date=20280621,saves_loaded=1,players=list(p))|kwargs
def player(u=1,ca=100,pa=110,**kwargs):return dict(uid=u,currentAbility=ca,potentialAbility=pa,**kwargs)
class Tests(unittest.TestCase):
 def test_same(self):self.assertTrue(difference(s(player(),player(2)),s(player(2),player()))['identical'])
 def test_changed(self):self.assertEqual(difference(s(player()),s(player(pa=111)))['changed_fields'],{'potentialAbility':1})
 def test_context(self):self.assertEqual(difference(s(player(age=20)),s(player(age=21)))['changed_fields'],{'age':1})
 def test_duplicate(self):self.assertFalse(difference(s(player(),player()),s(player()))['identical'])
 def test_missing(self):self.assertEqual(difference(s(player(),player(2)),s(player()))['missing'],1)
 def test_invalid(self):self.assertEqual(index(s(player(pa=90)))[1]['invalid_ability'],1)
 def test_load(self):self.assertFalse(difference(s(player()),s(player(),saves_loaded=2))['identical'])
 def test_inventory(self):
  with TemporaryDirectory() as t:
   p=Path(t);f=p/'a.fm';f.write_bytes(b'123');(p/'ignored.txt').write_text('x');self.assertEqual(inventory(p),{'a.fm':sha(f)})
 def test_stderr(self):
  r=execute([sys.executable,'-c','import sys; print("example full exception",file=sys.stderr);sys.exit(1)'],10);self.assertEqual(r['exit'],1);self.assertIn('example full exception',r['stderr'])
if __name__=='__main__':unittest.main()
