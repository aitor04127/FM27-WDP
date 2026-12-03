import copy
import json
from pathlib import Path
import unittest
from perfil_grupos_sin_id import build_reference_report, compare_catalog, group_profile, match, profiles

E=Path(__file__).resolve().parent/'evidencia'
load=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))

class Groups(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cal=load(E/'fases_periodos_20261202/Girona_2028.json')
        cls.cat=load(E/'ligas_jugables_20261201_114745_066087.json')
        cls.h=load(E/'evaluacion_jugable_20261201_115150_532879.json')
        cls.m=load(E/'niveles_divisiones_20261203/mapeo_declarado.json')
        cls.settings=[r for r in load(E/'configuracion_ligas_girona.json')[cls.cal['sha']] if r['sex']=='MALE']
    def setUp(self):
        self.row=copy.deepcopy(next(r for r in self.cat['catalog'] if r['key']=='6026:2027'))
        self.group=copy.deepcopy(next(g for g in self.cal['groups'] if (g['competition'],g['season'])==(6026,2027)))
        self.ref=group_profile(self.row,self.group)
    def test_historical_eight(self):
        r=build_reference_report(self.cat,self.cal,self.h,self.m,self.settings)
        self.assertEqual((r['missing_id_declared'],r['exact_replays'],len(r['references'])),(8,8,8))
        self.assertFalse(r['division_scope_verified']);self.assertEqual(r['game_writes'],0)
        self.assertTrue(all(not p['reference']['gender_verified'] for p in r['references']))
    def test_local_reindex_simulated(self):
        self.row.update(key='99999:2027',competition=99999);self.group['competition']=99999
        for t in self.row['teams']:t['team']+=100000
        for t in self.row['table_candidates']:
            for r in t['teams']:r['team']+=100000
        p=group_profile(self.row,self.group)
        self.assertEqual(p['membership_digest'],self.ref['membership_digest'])
        self.assertEqual(match(self.ref,[p])['file_group_candidate'],'99999:2027')
    def test_duplicate_group_held(self):
        p=dict(self.ref,key='99999:2027')
        self.assertEqual(match(self.ref,[self.ref,p])['status'],'AMBIGUOUS_GROUP_PROFILE')
    def test_same_members_different_dates_held(self):
        p=dict(self.ref,key='99999:2027',membership_digest='a'*64)
        self.assertIsNone(match(self.ref,[self.ref,p])['file_group_candidate'])
    def test_adjacent_season_only_review(self):
        p=dict(self.ref,key='6026:2028',season=2028,membership_digest='a'*64)
        r=match(self.ref,[p]);self.assertIsNone(r['file_group_candidate']);self.assertEqual(len(r['adjacent_season_review']),1)
    def test_club_uid_conflict(self):
        self.row['teams'][1]['clubs'][0]['club_uid']=self.row['teams'][0]['clubs'][0]['club_uid']
        with self.assertRaisesRegex(ValueError,'AMBIGUOUS_CLUB'):group_profile(self.row,self.group)
    def test_incomplete_table(self):
        self.row['table_candidates'][0]['teams'][0]['played']-=1
        with self.assertRaisesRegex(ValueError,'TABLE'):group_profile(self.row,self.group)
    def test_other_sha(self):
        cal=dict(self.cal,sha='a'*64)
        with self.assertRaisesRegex(ValueError,'CHECKPOINT'):profiles(self.cat,cal)
    def test_country_and_reserve(self):
        for field,value in [('slot',1),('nation_code',123),('gender','WOMEN')]:
            row=copy.deepcopy(self.row);row['teams'][0]['clubs'][0][field]=value
            with self.assertRaises(ValueError):group_profile(row,self.group)

    def test_cross_catalog_build_mismatch(self):
        r=build_reference_report(self.cat,self.cal,self.h,self.m,self.settings)
        with self.assertRaisesRegex(ValueError,'BUILD'):compare_catalog(r,self.cat,dict(self.cal,build='other'))
    def test_cross_catalog_new_local_refs(self):
        r=build_reference_report(self.cat,self.cal,self.h,self.m,self.settings)
        cat=copy.deepcopy(self.cat);cal=copy.deepcopy(self.cal)
        cal['sha']='a'*64;cat['extraction']['checkpoint']=cal['sha']
        for row in cat['catalog']:
            if row['competition']==6026:row['competition']=99999;row['key']=f"99999:{row['season']}"
        for g in cal['groups']:
            if g['competition']==6026:g['competition']=99999
        result=compare_catalog(r,cat,cal)
        self.assertFalse(result['same_career_verified']);self.assertFalse(result['write_authorized'])
        self.assertEqual(next(x for x in result['results'] if x['reference_key']=='6026:2027')['file_group_candidate'],'99999:2027')
