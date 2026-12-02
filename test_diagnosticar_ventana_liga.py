import copy,json,unittest
from pathlib import Path
from diagnosticar_ventana_liga import build,club_report,plan_calendar
ROOT=Path(__file__).parent/'evidencia'
class AnnualBucket(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
        p=ROOT/'alcance_ventana_20261202'
        cls.old=load(p/'clubes_2027.json');cls.cur=load(p/'clubes_2028.json');cls.calendar=load(ROOT/'fases_periodos_20261202/Girona_2028.json')
    def run_club(self,club,ref,cur=None,old=None,calendar=None):return club_report(old or self.old,cur or self.cur,calendar or self.calendar,club,ref)
    def test_real_three_models(self):
        result=build(self.old,self.cur,self.calendar,[(814087,52),(158,293),(322,124)])
        self.assertEqual([(r['examined'],r['candidate_count']) for r in result['clubs']],[(34,19),(30,20),(31,19)])
        self.assertEqual([next(iter(r['sources'])) for r in result['clubs']],['ACTIVE_COMPLETE_SEASON_CANDIDATE','ARCHIVE_WITH_ZERO_ACTIVE','ARCHIVE_MINUS_BASELINE_PLUS_ACTIVE'])
        for r in result['clubs']:
            self.assertFalse(r['period_verified']);self.assertFalse(r['division_verified']);self.assertFalse(r['write_authorized']);self.assertEqual(r['examined'],r['candidate_count']+sum(r['held'].values()))
    def test_real_three_players(self):
        for c,ref,name,n,rating in [(814087,52,'Luka Sučić',36,6.942857142857143),(158,293,'Gaoussou Diakité',27,6.933333333333334),(322,124,'Hugo Souza',46,6.967391304347826)]:
            x=next(r for r in self.run_club(c,ref)['rows'] if r['player_name']==name);self.assertEqual(x['appearances'],n);self.assertAlmostEqual(x['average_rating'],rating)
    def test_boundary_rejected(self):
        r=copy.deepcopy(self.calendar);next(x for x in r['groups'] if x['competition']==124)['played_on_start']=1
        with self.assertRaises(ValueError):plan_calendar(r,124)
    def test_wrong_checkpoint(self):
        with self.assertRaises(ValueError):self.run_club(158,293,cur=dict(self.cur,sha='wrong'))
    def test_duplicate_active(self):
        cur=copy.deepcopy(self.cur);r=next(x for x in cur['current'] if x['player_name']=='Hugo Souza');cur['current'].append(r)
        z=self.run_club(322,124,cur=cur);self.assertEqual(z['candidate_count'],18);self.assertNotIn('Hugo Souza',[x['player_name'] for x in z['rows']])
    def test_other_archive_ref(self):
        cur=copy.deepcopy(self.cur);r=next(x for x in cur['history'] if x['player_name']=='Hugo Souza' and x['season_year']==2027);r['competition_reference']=99
        z=self.run_club(322,124,cur=cur);self.assertEqual(z['held']['OTHER_ARCHIVE_REFERENCE'],1)
    def test_active_archive_overlap(self):
        cur=copy.deepcopy(self.cur);r=next(x for x in cur['current'] if x['player_name']=='Gaoussou Diakité');r.update(starts=1,minutes=90,rated_appearances=1,average_rating=7.0)
        z=self.run_club(158,293,cur=cur);self.assertEqual(z['held']['ACTIVE_ARCHIVE_OVERLAP'],1)
    def test_missing_current_not_zero(self):
        cur=copy.deepcopy(self.cur);cur['current']=[x for x in cur['current'] if x['player_name']!='Gaoussou Diakité'];z=self.run_club(158,293,cur=cur);self.assertEqual(z['candidate_count'],19)
    def test_incomplete_prior_season(self):
        r=copy.deepcopy(self.calendar);next(x for x in r['groups'] if x['competition']==124 and x['season']==2027)['fixtures']+=1
        with self.assertRaises(ValueError):plan_calendar(r,124)
    def test_name_changed(self):
        cur=copy.deepcopy(self.cur);next(x for x in cur['current'] if x['player_name']=='Hugo Souza')['player_name']='Changed';z=self.run_club(322,124,cur=cur);self.assertEqual(z['held']['PLAYER_NAME_CHANGED_OR_AMBIGUOUS'],1)
    def test_duplicate_clubs(self):
        with self.assertRaises(ValueError):build(self.old,self.cur,self.calendar,[(158,293),(158,293)])
    def test_nonannual_dates(self):
        with self.assertRaises(ValueError):plan_calendar(dict(self.calendar,start='2028-01-01'),124)
