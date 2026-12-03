import copy
import gzip
import hashlib
import json
import unittest
from pathlib import Path
from contrastar_partidos_acumulados import audit, relation, load, BASE, CALENDAR, MAPPING, PREVIEW
from diagnosticar_oficiales import ZERO

E=Path(__file__).resolve().parent/'evidencia/contraste_partidos_acumulados_20261203'

class CrossCheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw=gzip.decompress((E/'windows_partidos.json.gz').read_bytes())
        cls.dated=json.loads(cls.raw)
        cls.replay=load(BASE/'resultado.json')
        cls.old=load(BASE/'old_players.json');cls.cur=load(BASE/'current_players.json')
        cls.calendar=load(CALENDAR);cls.mapping=load(MAPPING);cls.preview=load(PREVIEW)

    def run_audit(self, dated=None, replay=None):
        return audit(self.dated if dated is None else dated,self.replay if replay is None else replay,
                     self.old,self.cur,self.calendar,self.mapping,self.preview)

    def test_real_windows_report(self):
        self.assertEqual(hashlib.sha256(self.raw).hexdigest(),'f770060df3e2ffe1d7dd4d62d54851db322981a763426fb82ab8c7a8a63fb346')
        r=self.run_audit(); saved=load(E/'resultado.json');saved.pop('source_report_sha256')
        self.assertEqual(r,saved)
        self.assertEqual((r['rows'],r['distinct_players'],r['distinct_fixture_keys']),(1052,114,483))
        self.assertEqual(r['league_comparisons'],{'PARTIAL_COUNTERS_ONLY':54,'EXACT_COUNTERS_ONLY':3})
        self.assertEqual((r['league_minutes_retained'],r['league_minutes_candidate']),(26890,84727))
        self.assertEqual((r['first_team_unclassified_rows'],r['other_team_unclassified_rows']),(94,84))
        self.assertEqual(len(r['multi_club_activity']),3)
        self.assertEqual(len(r['unknown_references']),17)
        self.assertFalse(r['complete_annual_coverage']);self.assertFalse(r['write_authorized']);self.assertEqual(r['game_writes'],0)
        self.assertTrue(all(not x['category_verified'] for x in r['unknown_references']))

    def test_wrong_checkpoint_and_authority_rejected(self):
        for change in (dict(checkpoint='wrong'),dict(complete_annual_coverage=True),dict(write_authorized=True),dict(game_writes=1),dict(build='wrong')):
            with self.subTest(change=change), self.assertRaises(ValueError):self.run_audit(dict(self.dated,**change))

    def test_duplicate_day_rejected(self):
        r=dict(self.dated,rows=self.dated['rows']+[self.dated['rows'][0]])
        with self.assertRaisesRegex(ValueError,'DUPLICATE_APPEARANCE'):self.run_audit(r)

    def test_unknown_not_promoted(self):
        r=copy.deepcopy(self.dated);row=next(x for x in r['rows'] if x['category']=='UNCLASSIFIED');row['category']='DECLARED_LEAGUE_CANDIDATE'
        with self.assertRaisesRegex(ValueError,'CATEGORY'):self.run_audit(r)

    def test_mover_flag_and_invalid_window(self):
        for change in (dict(mover=not self.dated['rows'][0]['mover']),dict(date=self.dated['window'][0])):
            r=dict(self.dated,rows=[dict(self.dated['rows'][0],**change)]+self.dated['rows'][1:])
            with self.assertRaisesRegex(ValueError,'INVALID_OR_DUPLICATE'):self.run_audit(r)

    def test_summary_mismatch(self):
        with self.assertRaisesRegex(ValueError,'DATED_SUMMARY'):self.run_audit(dict(self.dated,matched_rows=1))

    def test_mismatched_replay_total(self):
        r=copy.deepcopy(self.replay);r['bound_rows'][0]['combined']['minutes']+=1
        with self.assertRaisesRegex(ValueError,'REPLAY_TOTAL'):self.run_audit(replay=r)

    def test_counter_relation(self):
        a=dict(ZERO,starts=1,minutes=90,rated_appearances=1,rating_tenths=70)
        b=dict(a,minutes=80)
        self.assertEqual(relation(a,a)['status'],'EXACT_COUNTERS_ONLY')
        self.assertEqual(relation(b,a)['status'],'PARTIAL_COUNTERS_ONLY')
        self.assertEqual(relation(a,b)['excess_fields'],['minutes'])
        with self.assertRaisesRegex(ValueError,'INVALID_COUNTER_FIELDS'):relation(dict(a,extra=0),b)

    def test_other_team_rows_not_counted_as_official(self):
        r=self.run_audit()
        self.assertEqual(sum(x['league_rows'] for x in r['comparisons']),477)
        self.assertEqual(r['unclassified_capacity_comparisons'],{'PARTIAL_COUNTERS_ONLY':9})
        self.assertTrue(all(not x['coverage_verified'] for x in r['comparisons']))
        self.assertTrue(all(not x['annual_stints_verified'] for x in r['multi_club_activity']))

if __name__=='__main__':unittest.main()
