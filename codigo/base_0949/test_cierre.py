import unittest,copy
from cierre_competiciones import review,classify_preview,BUILD
from planificador import scheduling_state

def sample():
 teams=list(range(1,7)); fs=[dict(comp=5,season=2027,stage=9,date='2028-05-01',home=u,away=v,played=True,hg=1,ag=0) for u in teams for v in teams if u!=v]
 rows=[dict(team=u,played=10,won=5,drawn=0,lost=5,gf=5,ga=5,rounds=5,matches=[dict(side=s,opponent=v,gf=int(s=='home'),ga=int(s=='away')) for v in teams if u!=v for s in ('home','away')]) for u in teams]
 return dict(schema=1,checkpoint='test',build=BUILD,date='2028-06-21',fixtures=fs,tables=[dict(comp=5,count=6,rows=rows)],stages=[dict(id=9,comp=5,round=None,group=None)],warnings={})
def status(x):return review(x)['groups'][0]['status']
class TestClosure(unittest.TestCase):
 def test_valid(self):
  x=review(sample());self.assertEqual(x['counts'],{'ROUND_ROBIN_CROSSCHECKED_UNVERIFIED':1});self.assertFalse(x['season_closure_verified']);self.assertFalse(x['write_authorized'])
 def test_unplayed(self):
  x=sample();x['fixtures'][0]['played']=False;self.assertEqual(status(x),'PENDING_FIXTURES')
 def test_future(self):
  x=sample();x['fixtures'][0]['date']='2028-07-01';self.assertEqual(status(x),'PENDING_FIXTURES')
 def test_wait(self):
  x=sample();x['date']='2028-05-04';self.assertEqual(status(x),'WAITING_SETTLEMENT')
 def test_missing(self):
  x=sample();x['fixtures'].pop();self.assertEqual(status(x),'FIXTURE_COVERAGE_MISMATCH')
 def test_duplicate(self):
  x=sample();x['fixtures'].append(copy.deepcopy(x['fixtures'][0]));self.assertEqual(status(x),'FIXTURE_COVERAGE_MISMATCH')
 def test_score(self):
  x=sample();x['fixtures'][0]['hg']=2;self.assertEqual(status(x),'FIXTURE_SCORE_MISMATCH')
 def test_no_score(self):
  x=sample();x['fixtures'][0]['hg']=None;self.assertEqual(status(x),'FIXTURE_SCORE_MISSING')
 def test_table_incomplete(self):
  x=sample();x['tables'][0]['rows'][0]['played']=9;self.assertEqual(status(x),'TABLE_INCOMPLETE')
 def test_table_invalid(self):
  x=sample();x['tables'][0]['rows'][0]['matches'][0]['opponent']=None;self.assertEqual(status(x),'TABLE_SLOT_INVALID')
 def test_totals(self):
  x=sample();x['tables'][0]['rows'][0]['gf']=10;self.assertEqual(status(x),'TABLE_TOTAL_MISMATCH')
 def test_ambiguous(self):
  x=sample();x['tables'].append(copy.deepcopy(x['tables'][0]));self.assertEqual(status(x),'TABLE_MISSING_OR_AMBIGUOUS')
 def test_playoff(self):
  x=sample();x['fixtures'][0]['stage']=10;self.assertEqual(status(x),'MULTIPLE_OR_UNKNOWN_STAGES')
 def test_round(self):
  x=sample();x['stages'][0]['round']=19;self.assertEqual(status(x),'STAGE_NOT_LEAGUE_SHAPED')
 def test_duplicate_season(self):
  x=sample();x['fixtures']+= [dict(f,season=2026,date='2027-05-01') for f in x['fixtures']];self.assertEqual(review(x)['counts'],{'AMBIGUOUS_TABLE_SEASON':2})
 def test_no_date(self):
  x=sample();x['fixtures'][0]['date']=None;self.assertEqual(status(x),'INVALID_DATE')
 def test_unknown_comp(self):
  x=sample();x['fixtures'][0]['comp']=None;self.assertEqual(review(x)['unknown_fixture_rows'],1);self.assertEqual(status(x),'FIXTURE_COVERAGE_MISMATCH')
 def test_wrong_build(self):
  x=sample();x['build']='other';self.assertRaises(ValueError,review,x)
class TestCoordinator(unittest.TestCase):
 def setUp(self):
  self.cal=review(sample());self.report=dict(checkpoint='test',end='2028-06-21',players=60,write_authorized=False);self.prop=dict(rows=[dict(uid=1,competition=5,season_start=2027,status='preview_only',delta_ca=1,delta_pa=2,write_authorized=False)]);self.state=dict(status='KNOWN_STATE_READ_ONLY',checkpoint='test',date=20280621,count=60,local_enabled=True,write_authorized=False)
 def runstate(self):return scheduling_state(self.state,self.cal,self.report,self.prop)
 def test_match(self):
  r=self.runstate();self.assertEqual(r['crosschecked'],1);self.assertEqual(r['proposed_fields_crosschecked'],2);self.assertFalse(r['write_authorized'])
 def test_disabled(self):
  self.state['local_enabled']=False;self.assertEqual(self.runstate()['status'],'DISABLED')
 def test_stale(self):
  self.state['checkpoint']='other';self.assertEqual(self.runstate()['status'],'STALE_OR_DIFFERENT_CHECKPOINT')
 def test_unsafe(self):
  self.prop['rows'][0]['write_authorized']=True;self.assertEqual(self.runstate()['status'],'INVALID_PREVIEW')
 def test_wrong_date(self):
  self.state['date']=20280622;self.assertEqual(self.runstate()['status'],'STALE_OR_DIFFERENT_CHECKPOINT')
 def test_unknown(self):
  self.state['status']='UNREGISTERED';self.assertEqual(self.runstate()['status'],'WAITING_KNOWN_STATE')
 def test_other_season(self):
  self.prop['rows'][0]['season_start']=2026;self.assertEqual(self.runstate()['held'],1)
if __name__=='__main__':unittest.main()
