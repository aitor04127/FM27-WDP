import datetime as dt
import unittest
from diagnosticar_periodos import phase_report, analyze

START=dt.date(2027,6,21); END=dt.date(2028,6,21)
def fixture(a=1,b=2,date='2027-07-01',played=True,stage=5,comp=10,season=2027):
    return dict(home=a,away=b,date=date,played=played,stage=stage,comp=comp,season=season)

class PeriodEvidence(unittest.TestCase):
    def test_boundaries(self):
        fs=[fixture(date=d) for d in ('2027-06-20','2027-06-21','2027-06-22','2028-06-21','2028-06-22')]
        r=phase_report(fs,[],START,END)
        self.assertEqual([r[k] for k in ('played_before_start','played_on_start','played_strictly_inside','played_on_end','played_after_end')],[1,1,1,1,1]);self.assertIn('FUTURE_PLAYED',r['issues'])
    def test_unplayed(self):
        r=phase_report([fixture(played=False)],[],START,END);self.assertEqual(r['played'],0)
    def test_undated(self):
        r=phase_report([fixture(date=None)],[],START,END);self.assertEqual(r['played_undated'],1);self.assertIn('UNDATED_FIXTURE',r['issues'])
    def test_duplicates(self):
        r=phase_report([fixture(),fixture()],[],START,END);self.assertIn('DUPLICATE_FIXTURE_CANDIDATE',r['issues'])
    def test_bad_team(self):
        r=phase_report([fixture(a=1,b=1)],[],START,END);self.assertIn('INVALID_FIXTURE',r['issues'])
    def test_round_robin(self):
        fs=[fixture(a,b) for a in range(1,5) for b in range(1,5) if a!=b];r=phase_report(fs,[[1,2,3,4]],START,END)
        self.assertTrue(r['double_round_robin_shape']);self.assertEqual(r['exact_table_memberships'],1);self.assertFalse(r['division_verified'])
    def test_split(self):
        fs=[fixture(a,b) for a in range(1,5) for b in range(1,5) if a!=b]+[fixture(1,2,date='2028-03-21',stage=6)]
        self.assertFalse(phase_report(fs,[],START,END)['double_round_robin_shape'])
    def test_empty(self):
        with self.assertRaises(ValueError):phase_report([],[],START,END)
    def test_window(self):
        with self.assertRaises(ValueError):phase_report([fixture()],[],END,START)
    def test_scope_and_phases(self):
        settings=[dict(nation_code=755,sex='MALE',division_label='Bundesliga')]
        teams={i:[dict(nation=755,gender='MEN',slot=0,name=str(i))] for i in range(1,5)}
        teams[7]=[dict(nation=755,gender='WOMEN',slot=0,name='W')];teams[8]=teams[7]
        fs=[fixture(),fixture(2,1,stage=6),fixture(7,8,comp=11)]
        r=analyze(settings,teams,fs,[dict(comp=10,teams=[1,2])],{10:dict(database_id=999,stage_ids=[5])},START,END)
        self.assertEqual(len(r['groups']),1);g=r['groups'][0];self.assertEqual(g['stage_count'],2);self.assertFalse(g['all_stage_links_candidate']);self.assertEqual(g['database_id_candidate'],999);self.assertFalse(r['write_authorized']);self.assertFalse(r['period_player_stats_verified'])
    def test_unknown_stage(self):
        settings=[dict(nation_code=755,sex='MALE',division_label='Bundesliga')]
        teams={i:[dict(nation=755,gender='MEN',slot=0,name=str(i))] for i in (1,2)}
        r=analyze(settings,teams,[fixture(stage=None)],[],{},START,END)
        self.assertFalse(r['groups'][0]['all_stage_links_candidate'])

class SplitEvidence(unittest.TestCase):
    def make(self,overlap=False,extra=False):
        from diagnosticar_periodos import split_shape
        groups={5:[fixture(a,b,stage=5) for a in range(1,9) for b in range(1,9) if a!=b],
                6:[fixture(a,b,date='2028-03-01',stage=6) for a in range(1,5) for b in range(1,5) if a!=b],
                7:[fixture(a,b,date='2028-03-01',stage=7) for a in (4,6,7,8) if overlap for b in (4,6,7,8) if a!=b] if overlap else [fixture(a,b,date='2028-03-01',stage=7) for a in range(5,9) for b in range(5,9) if a!=b],
                8:[fixture(1,2,date='2028-05-01',stage=8)]}
        if extra:groups[9]=[dict(f,stage=9) for f in groups[7]]
        reports=[dict(phase_report(fs,[],START,END),stage=s,stage_membership_candidate=True) for s,fs in groups.items()]
        return split_shape(groups,reports)
    def test_partition(self):
        r=self.make();self.assertEqual(r['status'],'SPLIT_SHAPE_CANDIDATE');self.assertEqual(r['main_stage'],5);self.assertEqual(r['split_fixtures'],24);self.assertEqual(r['other_fixtures'],1);self.assertFalse(r['division_verified'])
    def test_overlap(self):self.assertEqual(self.make(overlap=True)['status'],'NO_SPLIT_SHAPE')
    def test_ambiguity(self):self.assertEqual(self.make(extra=True)['status'],'AMBIGUOUS_SPLIT_SHAPE')
