import unittest
from integrado_0969 import make_result, selected_from_report, FLAGS
from equilibrio_anual import annual_preview
class Integrated(unittest.TestCase):
    def test_result_binds_identity(self):
        r=dict(uid=1,competition=51,age_start=21,ca=90,pa=130,birth='2006-01-01',season_start=2027,name='Test')
        p=dict(uid=1,competition=51,new_pa=134,new_ca=91,delta_pa=4,delta_ca=1)
        a=annual_preview([r],[p],{51});z=make_result({},a,[r],{51:{}},mode='test')
        self.assertEqual(z['annual']['rows'][0]['birth'],r['birth']);self.assertEqual(z['annual']['rows'][0]['new_ca'],90);self.assertFalse(z['write_authorized']);self.assertFalse(z['native_save_identity_verified'])
    def test_outside(self):
        with self.assertRaises(ValueError):make_result({},dict(rows=[dict(uid=1,competition=51,write_authorized=False)]),[dict(uid=1)],{})
    def test_duplicate(self):
        with self.assertRaises(ValueError):make_result({},dict(rows=[]),[dict(uid=1)]*2,{})
    def test_selection_not_reusable(self):
        with self.assertRaises(ValueError):selected_from_report({}, {}, {}, [])
    def test_selection_wrong_hash(self):
        s=dict(tool='WDP 0.9.68 configurable scope',scope_source='manual_confirmation_current_pair',write_authorized=False,extraction=dict(baseline='a',checkpoint='b',start='s',end='e'))
        with self.assertRaises(ValueError):selected_from_report(s,dict(sha='x',game_date='s'),dict(sha='b',game_date='e'),[])
