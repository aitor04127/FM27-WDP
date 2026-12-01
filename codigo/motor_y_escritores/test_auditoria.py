import unittest
from auditar_avanzado import medical_audit,enrich

def p(uid=1,reader=5,birth='2005-01-01',ca=100,pa=145):return dict(uid=uid,reader=reader,birth=birth,ca=ca,pa=pa,name='Prueba')
def rec(kind='HISTORY',date='2028-01-01',sev='MAJOR',reader=5):return dict(kind=kind,date=date,severity=sev,reader=reader)
def state(date,players,injuries=()):return dict(game_date=date,players=players,injuries=injuries)
class Audit(unittest.TestCase):
 def setUp(self):self.old=state('2027-06-21',[p()]);self.cur=state('2028-06-21',[p(ca=102)])
 def audit(self,rs):self.cur['injuries']=rs;return medical_audit(self.old,self.cur)
 def test_typed_not_major(self):
  a=self.audit([rec('TYPED',sev=None)]);self.assertEqual(a['players_with_major_history'],0);self.assertEqual(a['players_with_typed_records'],1)
 def test_dates_dedup(self):
  a=self.audit([rec(),rec(),rec(date='2028-02-01')]);self.assertEqual(a['players_with_multiple_major_dates'],1);self.assertEqual(a['examples'][0]['major_distinct_dates'],2)
 def test_outside(self):self.assertEqual(self.audit([rec(date='2026-03-01')])['players_with_major_history'],0)
 def test_missing(self):self.assertEqual(self.audit([rec(date=None)])['players_with_uncertain_history'],1)
 def test_unknown_reader(self):self.assertEqual(self.audit([rec(reader=99)])['counts']['unmatched_records'],1)
 def test_ambiguous_reader(self):
  self.cur['players'].append(p(uid=2));self.assertEqual(self.audit([rec()])['players_with_major_history'],0)
 def test_no_medical_authorization(self):self.assertFalse(self.audit([rec()])['medical_penalties_authorized'])
 def test_initial_pa(self):
  data={'rows':[dict(uid=1,birth='2005-01-01')],'inactivity_candidates':[]};y=enrich(data,self.old,self.cur)['rows'][0];self.assertEqual(y['start_pa'],145);self.assertTrue(y['baseline_pa_verified']);self.assertFalse(y['advanced_verified']);self.assertNotIn('medical',y)
 def test_birth_conflict(self):
  data={'rows':[dict(uid=1,birth='2004-01-01')]};self.assertNotIn('start_pa',enrich(data,self.old,self.cur)['rows'][0])
if __name__=='__main__':unittest.main()
