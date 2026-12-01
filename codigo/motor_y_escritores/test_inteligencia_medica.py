import datetime as dt, unittest
from unittest.mock import patch
from inteligencia_medica import injury_index,major_dates,medical_audit,union_days,evidence_from_confirmed,scenario_lab
from extraer_temporada import date

START=date('2027-06-21');END=date('2028-06-21')
def player(uid=1,reader=10,ca=120,team=2):return dict(uid=uid,reader=reader,ca=ca,pa=160,team=team,birth='2005-01-01',name='Test',position='MC')
def hist(when='2028-01-01',sev='MAJOR',reader=10):return dict(reader=reader,kind='HISTORY',severity=sev,date=when)
def typed(when='2028-07-01',reader=10):return dict(reader=reader,kind='TYPED',severity=None,date=when,type_id=1)
def state(rows,players=None,day='2028-06-21'):return dict(players=players or [player()],injuries=rows,game_date=day)
def episode(**kw):return dict(verified=True,actual_return_verified=True,start='2027-07-01',actual_return='2028-01-01',severity='MAJOR')|kw
PRE=dict(verified=True,residual=.2,minutes=1200,end='2027-06-30');POST=dict(verified=True,residual=-.5,minutes=1000,start='2028-01-01',end='2028-06-21')
def evidence(episodes=None,pre=PRE,post=POST,**kwargs):return evidence_from_confirmed({'season':2028},START,END,episodes if episodes is not None else [episode()],pre,post,**({'coverage_complete':True}|kwargs))

class MedicalTests(unittest.TestCase):
 def test_return_not_occurrence(self):
  x,_=injury_index(state([typed('2028-02-01')]));self.assertFalse(major_dates(x[1],START,END));self.assertEqual(len(x[1]['typed']),1)
 def test_duplicate_day(self):
  x,_=injury_index(state([hist(),hist()]));self.assertEqual(len(major_dates(x[1],START,END)),1)
 def test_conflicting_day(self):
  x,_=injury_index(state([hist(),hist(sev='MINOR')]));self.assertFalse(major_dates(x[1],START,END))
 def test_future_history(self):
  x,_=injury_index(state([hist('2028-07-01')]));self.assertTrue(x[1]['uncertain']);self.assertFalse(major_dates(x[1],START,END))
 def test_invalid_date(self):
  x,_=injury_index(state([hist(None)]));self.assertTrue(x[1]['uncertain'])
 def test_ambiguous_reader(self):
  x,c=injury_index(state([hist()],players=[player(),player(2)]));self.assertFalse(x);self.assertEqual(c['unmatched'],1)
 def test_period_boundary(self):
  x,_=injury_index(state([hist('2027-06-21'),hist('2028-06-21')]));self.assertEqual(major_dates(x[1],START,END),[END])
 def test_union_overlap(self):
  a,b,c=map(date,['2028-01-01','2028-01-10','2028-01-20']);self.assertEqual(union_days([(a,c),(b,c),(a,b)],START,END),19)
 def test_union_clipping(self):
  self.assertEqual(union_days([(date('2027-06-01'),date('2027-07-01'))],START,END),10)
 def test_union_bad_interval(self):
  with self.assertRaises(ValueError):union_days([(END,START)],START,END)
 def test_confirmed(self):
  r=evidence();self.assertEqual(r['days_out'],184);self.assertEqual(r['major_episodes'],1)
 def test_no_coverage(self):self.assertIsNone(evidence(coverage_complete=False))
 def test_no_actual_return(self):self.assertIsNone(evidence([episode(actual_return_verified=False)]))
 def test_post_overlap(self):self.assertIsNone(evidence(post=POST|{'start':'2027-12-01'}))
 def test_pre_overlap(self):self.assertIsNone(evidence(pre=PRE|{'end':'2027-08-01'}))
 def test_future_return(self):self.assertIsNone(evidence([episode(actual_return='2028-07-01')]))
 def test_lab(self):
  x={r['case']:r for r in scenario_lab()};self.assertEqual(x['recurrent_persistent_decline']['delta_pa'],-6);self.assertEqual(x['fm_already_reduced_pa']['delta_pa'],-3);self.assertEqual(x['full_recovery']['delta_pa'],0);self.assertEqual(x['too_early_to_assess']['delta_pa'],0);self.assertEqual(x['single_long_with_decline']['delta_pa'],-3);self.assertTrue(all(not r['write_authorized'] for r in x.values()))
 def test_audit_no_penalty_and_scope(self):
  old=state([hist('2027-01-01',reader=5)],players=[player(reader=5,ca=130),player(2,20,team=99)],day='2027-06-21')
  cur=state([hist('2027-01-01'),hist('2027-07-01'),hist('2028-01-01'),typed(),hist(reader=20)],players=[player(),player(2,20,team=99)])
  with patch('inteligencia_medica.decisions',return_value=([],{})):
   r=medical_audit(old,cur,{2:{51}},[],{})
  self.assertEqual(r['counts']['roster'],1);self.assertEqual(r['counts']['major_dates_in_consecutive_intervals'],1);self.assertEqual(r['counts']['multiple_major_dates'],1);self.assertEqual(r['actual_medical_penalties'],0);self.assertEqual(r['priority_review'][0]['annual_ca_delta'],-10);self.assertFalse(r['priority_review'][0]['actual_duration_verified']);self.assertEqual(len(r['priority_review'][0]['typed_expected_dates']),1)
 def test_audit_no_crossmatch_on_birth(self):
  old=state([hist('2027-01-01')],day='2027-06-21');cur=state([hist()],players=[player()|{'birth':'2006-01-01'}])
  with patch('inteligencia_medica.decisions',return_value=([],{})):r=medical_audit(old,cur,{2:{51}},[],{})
  self.assertEqual(r['counts']['missing_baseline_identity'],1);self.assertFalse(r['priority_review'])
if __name__=='__main__':unittest.main()
