import copy
import unittest
from perfil_alcance_anual import create_profile,reuse_profile
from test_alcance_configurable import inv

class Profiles(unittest.TestCase):
    def setUp(self):
        self.cid='11111111-2222-4333-8444-555555555555';self.settings=[dict(nation_code=755,division_label='Bundesliga',raw_values=[0,0])];self.row=inv();self.row['database_id_candidate']=136543
        for t in self.row['teams']:t['clubs'][0].update(nation_code=755,gender='MEN',slot=0)
        self.profile=create_profile(self.cid,self.settings,[self.row],{'901:2030':('Bundesliga',4)})
    def test_new_ids(self):
        self.row.update(key='999:2031');s,h=reuse_profile(self.profile,self.cid,self.settings,[self.row]);self.assertEqual(s,{'999:2031':('Bundesliga',4)});self.assertFalse(h)
    def test_other_career(self):
        with self.assertRaises(ValueError):reuse_profile(self.profile,'11111111-2222-4333-8444-555555555556',self.settings,[self.row])
    def test_changed_settings(self):
        with self.assertRaises(ValueError):reuse_profile(self.profile,self.cid,[],[self.row])
    def test_ambiguous_year(self):
        r=copy.deepcopy(self.row);r['key']='901:2031';s,h=reuse_profile(self.profile,self.cid,self.settings,[self.row,r]);self.assertFalse(s);self.assertEqual(h[0]['matches'],2)
    def test_female(self):
        self.row['teams'][0]['clubs'][0]['gender']='WOMEN';self.assertFalse(reuse_profile(self.profile,self.cid,self.settings,[self.row])[0])
    def test_other_db(self):
        self.row['database_id_candidate']=555;self.assertFalse(reuse_profile(self.profile,self.cid,self.settings,[self.row])[0])
    def test_missing_db(self):
        self.row['database_id_candidate']=None
        with self.assertRaises(ValueError):create_profile(self.cid,self.settings,[self.row],{'901:2030':('Bundesliga',4)})
    def test_missing_country_create(self):
        self.settings.append(dict(nation_code=796,division_label='LaLiga',raw_values=[0,0]))
        with self.assertRaises(ValueError):create_profile(self.cid,self.settings,[self.row],{'901:2030':('Bundesliga',4)})
    def test_missing_country_reuse(self):
        self.settings.append(dict(nation_code=796,division_label='LaLiga',raw_values=[0,0]))
        with self.assertRaises(ValueError):reuse_profile(self.profile,self.cid,self.settings,[self.row])
    def test_two_db_ids_same_local_comp(self):
        other=copy.deepcopy(self.row);other.update(key='901:2031',database_id_candidate=136544)
        self.profile['divisions'].append(dict(self.profile['divisions'][0],database_id=136544))
        with self.assertRaises(ValueError):reuse_profile(self.profile,self.cid,self.settings,[self.row,other])
    def test_no_authorization(self):
        self.assertFalse(self.profile['write_authorized']);self.profile['write_authorized']=True
        with self.assertRaises(ValueError):reuse_profile(self.profile,self.cid,self.settings,[self.row])

class DepthCoverage(unittest.TestCase):
    setUp=Profiles.setUp
    def test_partial_depth_create(self):
        self.settings[0]['raw_values']=[1,0]
        with self.assertRaisesRegex(ValueError,'profundidad'):create_profile(self.cid,self.settings,[self.row],{'901:2030':('Bundesliga',4)})
    def test_partial_depth_reuse(self):
        self.settings[0]['raw_values']=[1,0]
        self.profile['settings']=self.settings
        with self.assertRaisesRegex(ValueError,'profundidad'):reuse_profile(self.profile,self.cid,self.settings,[self.row])
    def test_groups_do_not_claim_tiers(self):
        from perfil_alcance_anual import depth_coverage
        self.settings[0]['raw_values']=[1,0]
        rows=[dict(nation_code=755,database_id=1),dict(nation_code=755,database_id=1),dict(nation_code=755,database_id=2)]
        r=depth_coverage(self.settings,rows)[0]
        self.assertEqual(r['distinct_competitions'],2);self.assertEqual(r['missing_minimum'],0);self.assertFalse(r['tier_mapping_verified'])
    def test_depth_unavailable(self):
        from perfil_alcance_anual import depth_coverage
        r=depth_coverage([dict(nation_code=755)],[])[0]
        self.assertIsNone(r['minimum_levels_candidate']);self.assertIsNone(r['missing_minimum'])
    def test_scope_reports_missing_levels(self):
        from integrado_0969 import scope_coverage
        self.settings[0]['raw_values']=[2,0]
        r=scope_coverage(self.settings,{'1:2026':('test',4)},{1:dict(status='annual_membership_candidate',nation_code=755)},[])
        self.assertEqual(r['status'],'SCOPE_PARTIAL_OR_UNAVAILABLE');self.assertEqual(r['missing_level_candidates'][0]['missing_minimum'],2)
