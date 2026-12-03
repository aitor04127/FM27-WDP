import copy,json,unittest
from pathlib import Path
from diagnosticar_oficiales import aggregate, report, summarize, subtract, ZERO
ROOT=Path(__file__).parent/'evidencia'

def row(kind,n=2,rating=7.0,**extra):
    return dict(player_uid=1,club_uid=2,team_id=3,team_slot=0,player_name='Sample',kind=kind,starts=n,substitute_appearances=0,minutes=90*n,rated_appearances=n,average_rating=rating if n else None,goals=n,assists=0,**extra)

class Official(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
        p=ROOT/'oficiales_20261202'
        cls.old=load(p/'clubes_2027.json');cls.cur=load(p/'clubes_2028.json');cls.calendar=load(ROOT/'fases_periodos_20261202/Girona_2028.json');cls.expected=load(p/'resultado.json')
    def run_report(self,old=None,cur=None,calendar=None):
        return report(old or self.old,cur or self.cur,calendar or self.calendar,[(814087,51),(158,293),(322,124)])
    def test_real_replay(self):self.assertEqual(self.run_report(),self.expected)
    def test_real_coverage(self):
        x=self.run_report();self.assertEqual([(c['examined'],c['candidate_count']) for c in x['clubs']],[(36,19),(30,20),(31,19)])
        for c in x['clubs']:self.assertEqual(c['examined'],c['candidate_count']+sum(c['held'].values()))
    def test_real_official_examples(self):
        for c,n,name,rating in zip(self.run_report()['clubs'],(36,36,69),('Luka Sučić','Gaoussou Diakité','Hugo Souza'),(6.942857142857143,6.9527777777777775,6.988405797101449)):
            x=next(r for r in c['rows'] if r['player_name']==name);self.assertEqual(x['appearances'],n);self.assertAlmostEqual(x['average_rating'],rating);self.assertFalse(x['write_authorized']);self.assertFalse(x['period_verified'])
    def test_exclude_friendlies_national_and_calendar(self):
        parts,t=aggregate([row('league'),row('cup'),row('continental'),row('overall',6),row('non_competitive',20),row('international',20),row('calendar_year_overall',6),row('calendar_year_international',20)],active=True)
        self.assertEqual(t['starts'],6);self.assertEqual(set(parts),{'league','cup','continental'})
    def test_weighted_rating(self):
        parts,t=aggregate([row('league',2,6),row('cup',1,9),row('overall',3,7)],active=True)
        self.assertEqual(summarize(parts)['average_rating'],7)
    def test_absent_current_bucket_controlled(self):
        parts,t=aggregate([row('league'),row('overall')],active=True);self.assertEqual(parts['cup'],ZERO)
    def test_missing_overall(self):
        with self.assertRaisesRegex(ValueError,'OVERALL'):aggregate([row('league')],active=True)
    def test_missing_part(self):
        with self.assertRaisesRegex(ValueError,'OVERALL'):aggregate([row('league'),row('overall',3)],active=True)
    def test_duplicate(self):
        with self.assertRaisesRegex(ValueError,'DUPLICATE'):aggregate([row('league'),row('league'),row('overall',4)],active=True)
    def test_archive_aggregate(self):
        a={'season_year':2027,'competition_reference':51};p,t=aggregate([row('league',**a),row('cup',**a),row('continental',**a),row('non_competitive',**a)],active=False);self.assertEqual(t['starts'],6)
    def test_archive_mixed_refs(self):
        with self.assertRaisesRegex(ValueError,'MIXED_ARCHIVE'):aggregate([row('league',season_year=2027,competition_reference=51),row('cup',season_year=2027,competition_reference=52)],active=False)
    def test_archive_overall_rejected(self):
        with self.assertRaisesRegex(ValueError,'ARCHIVE_TOTAL'):aggregate([row('overall',season_year=2027,competition_reference=51)],active=False)
    def test_subtraction_negative(self):
        with self.assertRaisesRegex(ValueError,'INVALID_TOTALS'):subtract(ZERO,dict(ZERO,starts=1))
    def test_wrong_checkpoint(self):
        with self.assertRaisesRegex(ValueError,'CHECKPOINT'):self.run_report(cur=dict(self.cur,sha='wrong'))
    def test_transfer_hold(self):
        x=copy.deepcopy(self.cur);r=next(r for r in x['current'] if r['player_name']=='Hugo Souza' and r['kind']=='league');x['current'].append(dict(r,club_uid=999,team_id=999))
        c=self.run_report(cur=x)['clubs'][2];self.assertEqual(c['held']['OTHER_TEAM_ACTIVITY'],1);self.assertFalse(any(r['player_name']=='Hugo Souza' for r in c['rows']))
    def test_overlap_hold(self):
        x=copy.deepcopy(self.cur);r=next(r for r in x['history'] if r['player_name']=='Luka Sučić' and r['kind']=='league');x['history'].append(dict(r,club_uid=814087,team_id=next(z['team_id'] for z in x['current'] if z['player_name']=='Luka Sučić'),season_year=2027,competition_reference=51))
        c=self.run_report(cur=x)['clubs'][0];self.assertFalse(any(r['player_name']=='Luka Sučić' for r in c['rows']))
    def test_activity_in_different_historical_year_only_blocks_relevant_window(self):
        x=copy.deepcopy(self.cur)
        for name in ('Hugo Souza','Luka Sučić'):
            r=next(r for r in x['current'] if r['player_name']==name and r['kind']=='league')
            x['history'].append(dict(r,club_uid=999,team_id=999,season_year=2028,competition_reference=124))
        c=self.run_report(cur=x)['clubs']
        self.assertTrue(any(r['player_name']=='Luka Sučić' for r in c[0]['rows']))
        self.assertEqual(c[2]['held']['OTHER_TEAM_ACTIVITY'],1)
        self.assertFalse(any(r['player_name']=='Hugo Souza' for r in c[2]['rows']))
    def test_active_reserve_activity_still_blocks(self):
        x=copy.deepcopy(self.cur);r=next(r for r in x['current'] if r['player_name']=='Hugo Souza' and r['kind']=='league')
        x['current'].append(dict(r,team_slot=1,team_id=999))
        c=self.run_report(cur=x)['clubs'][2]
        self.assertEqual(c['held']['OTHER_TEAM_ACTIVITY'],1)
    def test_history_iterated_once_for_multiple_clubs(self):
        class Counted(list):
            scans=0
            def __iter__(self):
                self.scans+=1
                return super().__iter__()
        x=dict(self.cur,history=Counted(self.cur['history']))
        self.assertEqual(self.run_report(cur=x),self.expected)
        self.assertEqual(x['history'].scans,1)
class ShortFirstSeason(unittest.TestCase):
    def inputs(self):
        # Synthetic 342-day window: full league season, no baseline activity.
        from diagnosticar_ventana_liga import FIRST_SEASON
        start,end='2026-07-13','2027-06-20'
        g=dict(competition=51,season=2026,issues=[],played_on_start=0,played_on_end=0,
            played_undated=0,played_after_end=0,played_strictly_inside=38,played_before_start=0,
            all_stage_links_candidate=True,database_id_candidate=111,nation_code=1,
            first='2026-08-15',last='2027-05-30',played=38,fixtures=38)
        cal=dict(start=start,end=end,build='test',sha='b',groups=[g],first_season_window=dict(
            policy=FIRST_SEASON,reference_date=start,due_date=end))
        old=dict(build='test',sha='a',game_date=start,clubs=[2],current=[row('league',0),row('overall',0)],history=[])
        cur=dict(build='test',sha='b',game_date=end,clubs=[2],current=[row('league',30),row('cup',5),row('overall',35)],history=[])
        return old,cur,cal

    def test_full_bucket_in_short_window(self):
        old,cur,cal=self.inputs();c=report(old,cur,cal,[(2,51)])['clubs'][0]
        self.assertEqual(c['candidate_count'],1)
        self.assertEqual(c['rows'][0]['combined']['minutes'],3150)
        self.assertTrue(c['plan']['first_season_only'])
        self.assertFalse(c['rows'][0]['write_authorized'])

    def test_nonzero_baseline_is_held(self):
        old,cur,cal=self.inputs();old['current']=[row('cup',1),row('overall',1)]
        c=report(old,cur,cal,[(2,51)])['clubs'][0]
        self.assertEqual(c['held'],{'FIRST_SEASON_BASELINE_ACTIVITY':1})

    def test_prior_archived_activity_is_held(self):
        old,cur,cal=self.inputs();old['history']=[row('cup',1,season_year=2026,competition_reference=51)]
        c=report(old,cur,cal,[(2,51)])['clubs'][0]
        self.assertEqual(c['held'],{'FIRST_SEASON_BASELINE_ACTIVITY':1})

    def test_incomplete_or_boundary_calendar_rejected(self):
        for changes in (dict(played=37),dict(played_on_start=1),dict(first='2026-07-01')):
            old,cur,cal=self.inputs();cal['groups'][0].update(changes)
            with self.assertRaises(ValueError):report(old,cur,cal,[(2,51)])

    def test_no_implicit_short_window(self):
        old,cur,cal=self.inputs();cal.pop('first_season_window')
        with self.assertRaisesRegex(ValueError,'Annual window'):report(old,cur,cal,[(2,51)])

    def test_wrong_reference_date_rejected(self):
        old,cur,cal=self.inputs();cal['first_season_window']['reference_date']='2026-07-14'
        with self.assertRaisesRegex(ValueError,'INVALID_FIRST_SEASON'):report(old,cur,cal,[(2,51)])

if __name__=='__main__':unittest.main()
