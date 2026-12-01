import unittest
from comparar import comparison, summary

def player(uid,ca,pa,birth='2005-01-01'):
 return dict(uid=uid,birth=birth,ca=ca,pa=pa)
def state(date,rows):return dict(game_date=date,sha=date,players=rows)
class TestCompare(unittest.TestCase):
 def test_changes(self):
  a=state('2027-06-21',[player(1,100,150),player(2,120,170),player(3,90,120)])
  b=state('2028-06-21',[player(1,110,155),player(2,115,165),player(4,90,120)])
  r=comparison(a,b);self.assertEqual(r['overall']['matched'],2);self.assertEqual(r['overall']['ca']['net'],5);self.assertEqual(r['overall']['pa']['net'],0);self.assertEqual(r['only_in_end_valid'],1)
 def test_birth_conflict(self):
  r=comparison(state('2027-06-21',[player(1,100,150)]),state('2028-06-21',[player(1,100,150,'2004-01-01')]))
  self.assertEqual(r['overall']['matched'],0);self.assertEqual(r['same_uid_birth_conflict'],1)
 def test_duplicate_exclusion(self):
  p=player(1,100,150);r=comparison(state('2027-06-21',[p,p]),state('2028-06-21',[p]));self.assertEqual(r['overall']['matched'],0)
 def test_empty(self):self.assertIsNone(summary([])['mean'])
if __name__=='__main__':unittest.main()
