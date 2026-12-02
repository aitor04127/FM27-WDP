import copy,json,unittest
from pathlib import Path
from diagnosticar_limites_liga import fixture_bounds,report
ROOT=Path(__file__).parent/'evidencia'
class FixtureBounds(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
        cls.old=load(ROOT/'alcance_ventana_20261202/clubes_2027.json')
        cls.cur=load(ROOT/'alcance_ventana_20261202/clubes_2028.json')
        cls.calendar=load(ROOT/'fases_periodos_20261202/Girona_2028.json')
        cls.capture=load(ROOT/'limites_competicion_20261202/calendario_clubes.json')
    def test_real_counts(self):
        r=report(self.old,self.cur,self.calendar,self.capture,[(814087,51),(158,293),(322,124)])
        self.assertEqual([(x['bounds']['annual'],x['compatible'],x['held'].get('HOLD_COUNT_CONTRADICTION',0)) for x in r['clubs']],[(38,19,0),(32,20,0),(36,3,16)])
        for c in r['clubs']:
            self.assertEqual(c['compatible']+sum(c['held'].values()),c['examined'])
            for row in c['rows']:
                self.assertFalse(row['write_authorized']);self.assertFalse(row['period_verified']);self.assertFalse(row['division_verified'])
    def test_wrong_girona_reference_rejected(self):
        with self.assertRaisesRegex(ValueError,'Club absent'):fixture_bounds(self.capture,self.calendar,814087,52,5633)
    def test_real_brazil_segments(self):
        r=report(self.old,self.cur,self.calendar,self.capture,[(322,124)])['clubs'][0]
        self.assertEqual(r['bounds']['played_inside'],{'2027':24,'2028':12});self.assertEqual(r['bounds']['played_before'],{'2027':14,'2028':0})
        h=next(x for x in r['rows'] if x['player_name']=='Hugo Souza');self.assertEqual(h['appearances'],46);self.assertEqual(h['fixture_status'],'HOLD_COUNT_CONTRADICTION');self.assertIn('CURRENT_COUNT_EXCEEDS_CLUB_FIXTURES',h['fixture_issues']);self.assertIn('ARCHIVE_COUNT_EXCEEDS_CLUB_FIXTURES',h['fixture_issues'])
    def test_wrong_capture(self):
        with self.assertRaisesRegex(ValueError,'checkpoint'):fixture_bounds(dict(self.capture,sha='wrong'),self.calendar,322,124,268)
    def test_team_mismatch(self):
        with self.assertRaisesRegex(ValueError,'team'):fixture_bounds(self.capture,self.calendar,322,124,133)
    def edit_fixture(self,**kw):
        c=copy.deepcopy(self.capture);r=next(x for x in c['fixtures'] if x['club_uid']==322 and x['competition']==124 and x['season']==2027 and x['played']);r.update(kw);return c
    def test_boundary(self):
        with self.assertRaisesRegex(ValueError,'boundary'):fixture_bounds(self.edit_fixture(date=self.calendar['start']),self.calendar,322,124,268)
    def test_unknown_stage(self):
        with self.assertRaisesRegex(ValueError,'fixture identity'):fixture_bounds(self.edit_fixture(stage=-1),self.calendar,322,124,268)
    def test_duplicate(self):
        c=copy.deepcopy(self.capture);c['fixtures'].append(next(x for x in c['fixtures'] if x['club_uid']==322 and x['competition']==124 and x['season']==2027))
        with self.assertRaisesRegex(ValueError,'Duplicate'):fixture_bounds(c,self.calendar,322,124,268)
    def test_unknown_date(self):
        with self.assertRaisesRegex(ValueError,'fixture identity'):fixture_bounds(self.edit_fixture(date=None),self.calendar,322,124,268)
    def test_no_matches_for_season(self):
        c=copy.deepcopy(self.capture);c['fixtures']=[x for x in c['fixtures'] if not(x['club_uid']==322 and x['competition']==124 and x['season']==2028)]
        with self.assertRaisesRegex(ValueError,'Club absent'):fixture_bounds(c,self.calendar,322,124,268)
    def test_future_played(self):
        with self.assertRaisesRegex(ValueError,'boundary'):fixture_bounds(self.edit_fixture(date='2028-07-01'),self.calendar,322,124,268)
