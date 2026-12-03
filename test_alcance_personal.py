import copy
import json
from pathlib import Path
import unittest
from collections import Counter
from alcance_personal import POLICY,validate_manifest,bind,resolve,table_totals
from diagnosticar_ventana_liga import plan_calendar,FIRST_SEASON

ROOT=Path(__file__).resolve().parent
EVIDENCE=ROOT/'evidencia/beta_personal_zaragoza_20261203'
CAREER='11111111-2222-4333-8444-555555555555'

class Personal(unittest.TestCase):
    def setUp(self):
        self.manifest=json.loads((EVIDENCE/'alcance_inicial.json').read_text(encoding='utf-8'))
        self.raw=json.loads((EVIDENCE/'lectura_inicial.json').read_text(encoding='utf-8'))
        self.initial=dict(sha=self.manifest['baseline'],date=self.manifest['date'],settings=self.manifest['settings'],groups={})
        for r in self.manifest['groups']:
            ids=r['clubs']; n=r['fixtures']//(len(ids)*(len(ids)-1))
            self.initial['groups'][r['ref']]=dict(r,pairs=[[a,b,n] for a in ids for b in ids if a!=b],played=0,table_totals_match=False)
        self.profile=bind(self.manifest,self.initial,CAREER,True)
        # Synthetic final: same clubs, full completed schedule, total table counts.
        self.final=copy.deepcopy(self.initial); self.final.update(sha='b'*64,date='2027-06-20')
        self.calendar=dict(start=self.initial['date'],end=self.final['date'],sha=self.final['sha'],first_season_window=dict(policy=FIRST_SEASON,reference_date=self.initial['date'],due_date=self.final['date']),groups=[])
        for ref,g in self.final['groups'].items():
            g.update(played=g['fixtures'],table_totals_match=True)
            self.calendar['groups'].append(dict(competition=ref,season=g['season'],nation_code=g['nation_code'],database_id_candidate=g['database_id'],issues=[],played_on_start=0,played_on_end=0,played_undated=0,played_after_end=0,played_strictly_inside=g['fixtures'],played=g['fixtures'],fixtures=g['fixtures'],all_stage_links_candidate=True,first=g['first'],last=g['last']))
    def check(self):return resolve(self.profile,CAREER,self.initial,self.final,self.calendar)
    def test_real_manifest_totals(self):
        rows=validate_manifest(self.manifest,self.initial);self.assertEqual((len(rows),sum(len(r['clubs']) for r in rows),sum(r['fixtures'] for r in rows)),(26,482,8820));self.assertEqual(sum(r['database_id'] is None for r in rows),8); self.assertIn(1748,next(r['clubs'] for r in rows if r['ref']==6027))
        self.assertEqual(self.raw['population']['decoded'],150984)
    def test_full_simulated_resolution(self):
        r=self.check();self.assertEqual(r['status'],'PERSONAL_SCOPE_COMPLETE_CANDIDATE');self.assertEqual(len(r['accepted']),26);self.assertEqual(sum(len(x['clubs']) for x in r['accepted']),482);self.assertFalse(r['write_authorized'])
    def test_missing_group_held(self):
        del self.final['groups'][6027];r=self.check();self.assertEqual(r['status'],'PERSONAL_SCOPE_HELD');self.assertEqual(r['held'][0]['initial_ref'],6027)
    def test_table_held(self):
        self.final['groups'][0]['table_totals_match']=False; self.assertEqual(self.check()['held'][0]['initial_ref'],0)
    def test_changed_membership_held(self):
        self.final['groups'][6027]['clubs'][0]=999999999;self.assertEqual(self.check()['held'][0]['initial_ref'],6027)
    def test_unplayed_held(self):
        self.final['groups'][6027]['played']-=1;self.assertEqual(self.check()['held'][0]['initial_ref'],6027)
    def test_ambiguous_group_held(self):
        self.final['groups'][9000]=dict(self.final['groups'][0],ref=9000);self.assertEqual(self.check()['held'][0]['initial_ref'],0)
    def test_incomplete_pairs_held(self):
        self.final['groups'][6027]['pairs'].pop(); self.assertEqual(self.check()['held'][0]['initial_ref'],6027)
    def test_changed_root_blocked(self):
        self.initial['sha']='c'*64;self.assertRaises(ValueError,self.check)
    def test_other_career_blocked(self):
        self.profile['career']='11111111-2222-4333-8444-555555555556';self.assertRaises(ValueError,self.check)
    def test_no_id_only_explicit(self):
        self.assertRaises(ValueError,plan_calendar,self.calendar,0)
        self.assertEqual(plan_calendar(dict(self.calendar,personal_first_season_refs=[0]),0)['mode'],'COMPLETE_SEASON_BUCKET_CANDIDATE')
    def test_not_first_season_blocked(self):
        del self.calendar['first_season_window'];self.assertRaises(ValueError,self.check)
    def test_confirm_required(self):self.assertRaises(ValueError,bind,self.manifest,self.initial,CAREER,False)
    def test_table_partition(self):
        ids={1,2,3,4}; played=Counter({1:4,2:4,3:4,4:4}); tabs=[dict(competition=0,rows=[dict(team=t,played=4) for t in grp]) for grp in ([1,2],[3,4])];self.assertTrue(table_totals(tabs,0,ids,played));tabs[1]['rows'][0]['played']=3;self.assertFalse(table_totals(tabs,0,ids,played))
    def test_wrong_profile_policy(self):
        self.profile['policy']='OTHER';self.assertRaises(ValueError,self.check)

if __name__=='__main__':unittest.main()
