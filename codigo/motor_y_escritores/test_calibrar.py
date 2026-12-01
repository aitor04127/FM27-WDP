import unittest, copy
from calibrar import audit,bounded,MODES
from validar_historico import experiment
from test_avanzado import player
class Calibrate(unittest.TestCase):
 def data(self):
  rows=[player(i,position='GK',rating=6.9+(i%7)*.09) for i in range(1,45)]
  for x in rows:x.update(advanced_verified=False,advanced={'save_percent':60+x['uid']%30})
  return {'rows':rows,'inactivity_candidates':[]}
 def test_neutral(self):self.assertEqual(bounded(95,{'x':50},{'x':.38}),95)
 def test_bound(self):self.assertEqual(bounded(85,{'x':0},{'x':.38}),77);self.assertEqual(bounded(95,{'x':100},{'x':.38}),100)
 def test_missing(self):self.assertEqual(bounded(12,{},{}),12)
 def test_monotonic(self):self.assertLess(bounded(60,{'x':20},{'x':.3}),bounded(60,{'x':90},{'x':.3}))
 def test_population(self):
  d=self.data();r=audit(d);self.assertEqual(r['evaluated'],44);self.assertFalse(r['write_authorized']);self.assertEqual(set(r['variants']),set(MODES));self.assertTrue(all(sum(v['pa_transitions'].values())==44 for v in r['variants'].values()))
 def test_equivalent_controls(self):
  d=self.data();old=experiment(d);new=audit(d);self.assertEqual(old['control'],new['variants']['control']['metrics']);self.assertEqual(old['hypothetical'],new['variants']['blend_054']['metrics'])
 def test_immutable(self):
  d=self.data();old=copy.deepcopy(d);audit(d);self.assertEqual(d,old)
 def test_duplicate(self):
  d=self.data();d['rows'].append(d['rows'][0]);self.assertRaises(ValueError,audit,d)
 def test_empty(self):self.assertEqual(audit({'rows':[]})['evaluated'],0)
if __name__=='__main__':unittest.main()
