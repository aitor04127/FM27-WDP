import unittest
from copy import deepcopy
from diagnosticar_perfil_carrera import compare

class TestProfile(unittest.TestCase):
    def setUp(self):
        self.a=dict(file='A',sha='a'*64,date='2026-07-13',clubs=[dict(uid=1736,name='Real Madrid')],settings=[dict(nation_code=755,sex='MALE',division_label='Bundesliga',raw_values=[0,0],playable_mode='UNKNOWN')],population=15941,playable_modes_verified=False)
        self.b=deepcopy(self.a);self.b.update(file='B',sha='b'*64)
    def test_equal_profile_not_identity(self):
        r=compare(self.a,self.b);self.assertEqual(r['status'],'INDISTINGUISHABLE_OBSERVED_PROFILE');self.assertFalse(r['write_authorized']);self.assertFalse(r['registration_authorized']);self.assertFalse(r['modes_verified'])
    def test_count_diff(self):
        self.b['population']=15938;self.assertEqual(compare(self.a,self.b)['status'],'DIFFERENT_OBSERVED_PROFILE')
    def test_unknown_population(self):
        self.b['population']=None;self.assertEqual(compare(self.a,self.b)['status'],'INCOMPLETE_OBSERVED_PROFILE')
    def test_date_diff(self):
        self.b['date']='2026-07-14';self.assertFalse(compare(self.a,self.b)['fields']['date'])
    def test_club_change(self):
        self.b['clubs'][0]['uid']=814089;self.assertFalse(compare(self.a,self.b)['fields']['clubs'])
    def test_league_change(self):
        self.b['settings'][0]['division_label']='LaLiga';self.assertFalse(compare(self.a,self.b)['fields']['settings'])
    def test_same_bytes(self):
        self.b['sha']=self.a['sha'];self.assertEqual(compare(self.a,self.b)['status'],'EXACT_FILE_BYTES')
    def test_same_bytes_contradiction(self):
        self.b['sha']=self.a['sha'];self.b['population']=15938;self.assertEqual(compare(self.a,self.b)['status'],'INCONSISTENT_SAME_DIGEST')
