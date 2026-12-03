import copy
import datetime as dt
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from division_fases import regular_stage, regular_clubs, stage_candidates
from capturar_beta_deportiva import automatic_references, choose_clubs
from auditar_niveles_division import audit

ROOT=Path(__file__).resolve().parent/'evidencia'
load=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))

class Stages(unittest.TestCase):
    def setUp(self):
        self.cal=load(ROOT/'fases_periodos_20261202/Girona_2028.json')
        g=next(g for g in self.cal['groups'] if g['competition']==52 and g['season']==2027)
        self.g=copy.deepcopy(g); self.g.update(teams=5,fixtures=13,played=13,played_strictly_inside=13,stage_count=2,first='2027-08-13',last='2028-06-18')
        a,b=self.g['stages'][:2];a.update(teams=4,fixtures=12,played=12,first='2027-08-13',last='2028-06-04');b.update(teams=2,fixtures=1,played=1,first='2028-06-18',last='2028-06-18');self.g['stages']=[a,b]
        self.cal['groups']=[self.g]
        def fixture(x,y,stage,date):return SimpleNamespace(competition_id=52,season_start_year=2027,stage_id=stage,date=dt.date.fromisoformat(date),played=True,home_team_id=x,away_team_id=y,home_club_uid=100+x,away_club_uid=100+y,home_team_slot=0,away_team_slot=0)
        self.fs=[fixture(x,y,a['stage'],'2027-08-13' if x==1 else '2028-06-04') for x in range(1,5) for y in range(1,5) if x!=y]+[fixture(1,5,b['stage'],'2028-06-18')]
    def test_external_playoff_club_excluded_from_supervised_roster(self):
        self.assertEqual(choose_clubs(self.cal,self.fs,[52]),[(101,52),(102,52),(103,52),(104,52)])
    def test_missing_stage_fixture(self):
        with self.assertRaises(ValueError):choose_clubs(self.cal,self.fs[:-1],[52])
    def test_duplicate_regular_pair(self):
        self.fs[1]=copy.copy(self.fs[0]);self.fs[1].date=dt.date(2028,6,4)
        with self.assertRaises(ValueError):choose_clubs(self.cal,self.fs,[52])
    def test_ambiguous_stage_club(self):
        self.fs[-1].home_club_uid=999
        with self.assertRaises(ValueError):choose_clubs(self.cal,self.fs,[52])
    def test_stage_summary_mismatch(self):
        self.fs[-1].played=False
        with self.assertRaises(ValueError):choose_clubs(self.cal,self.fs,[52])
    def test_equal_size_phases_not_resolved(self):
        self.g['stages'][1].update(teams=4,fixtures=12,double_round_robin_shape=True)
        self.assertIsNone(regular_stage(self.g))
        with self.assertRaisesRegex(ValueError,'AMBIGUOUS_REGULAR_STAGE'):choose_clubs(self.cal,self.fs,[52])
    def test_real_archived_candidates_not_auto_selected(self):
        cal=load(ROOT/'fases_periodos_20261202/Girona_2028.json'); refs,held=automatic_references(cal)
        rows={r['reference']:r for r in stage_candidates(cal,held)}
        self.assertEqual(refs,[7,22,51,124]);self.assertEqual(rows[52]['regular_teams'],22);self.assertEqual(rows[8]['regular_fixtures'],552)
        self.assertEqual(rows[11]['other_team_count'],1);self.assertIn(491,rows);self.assertFalse(rows[491]['division_verified'])

class Tiers(unittest.TestCase):
    def setUp(self):
        self.cal=load(ROOT/'fases_periodos_20261202/Girona_2028.json');self.h=load(ROOT/'evaluacion_jugable_20261201_115150_532879.json');self.m=load(ROOT/'niveles_divisiones_20261203/mapeo_declarado.json');self.settings=[r for r in load(ROOT/'configuracion_ligas_girona.json')[self.cal['sha']] if r['sex']=='MALE']
    def result(self):return audit(self.cal,self.h,self.m,self.settings)
    def test_real_archive_grouped_levels(self):
        r=self.result();self.assertEqual((r['matched_references'],r['represented_levels'],r['represented_countries']),(17,12,8));self.assertEqual(len(r['missing_database_ids']),8);self.assertFalse(r['division_scope_verified']);self.assertEqual(r['game_writes'],0)
        sp=next(x for x in r['countries'] if x['nation_code']==796);self.assertEqual([len(x['groups']) for x in sp['levels']],[1,1,2,5])
    def test_other_sha(self):
        self.cal['sha']='a'*64
        with self.assertRaises(ValueError):self.result()
    def test_group_collision(self):
        self.m['divisions'][-1]['group']=1
        with self.assertRaises(ValueError):self.result()
    def test_missing_group_not_complete(self):
        self.cal['groups']=[g for g in self.cal['groups'] if g['competition']!=6400];r=self.result();sp=next(x for x in r['countries'] if x['nation_code']==796);self.assertFalse(sp['levels'][-1]['all_declared_groups_contrasted']);self.assertEqual(r['matched_references'],16)
