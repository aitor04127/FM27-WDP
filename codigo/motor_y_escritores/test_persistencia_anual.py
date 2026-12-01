import copy
import unittest
from test_registro_diario_nativo import data
from persistencia_anual import disk_audit, SAVE_BUILD

class GeneralDisk(unittest.TestCase):
    def fixture(self,n=3,year=2031):
        p,_,_=data(n,year);base=dict(game_date=f'{year}-06-25',build=SAVE_BUILD,sha=p['checkpoint'],players=[dict(uid=i,birth='2000-01-01',ca=100,pa=150,reader=i) for i in range(1,n+1)],warnings={});after=copy.deepcopy(base);after['sha']='b'*64
        for x in after['players']:x['pa']=151
        return p,base,after
    def test_any_year_and_257_targets(self):
        self.assertEqual(disk_audit(*self.fixture(257,2035))['changed'],257)
    def test_no_ca(self):
        p,a,b=self.fixture();b['players'][0]['ca']=99
        with self.assertRaises(ValueError):disk_audit(p,a,b)
    def test_missing_target(self):
        p,a,b=self.fixture();a['players'].pop();b['players'].pop()
        with self.assertRaises(ValueError):disk_audit(p,a,b)
    def test_wrong_birth(self):
        p,a,b=self.fixture();b['players'][0]['birth']='2000-01-02'
        with self.assertRaises(ValueError):disk_audit(p,a,b)
    def test_wrong_origin(self):
        p,a,b=self.fixture();a['sha']='c'*64
        with self.assertRaises(ValueError):disk_audit(p,a,b)
    def test_wrong_date(self):
        p,a,b=self.fixture();b['game_date']='2032-06-25'
        with self.assertRaises(ValueError):disk_audit(p,a,b)
    def test_missing_change(self):
        p,a,b=self.fixture();b['players'][0]['pa']=150
        with self.assertRaises(ValueError):disk_audit(p,a,b)
    def test_warning_change(self):
        p,a,b=self.fixture();b['warnings']={'UnknownBuildWarning':1}
        with self.assertRaises(ValueError):disk_audit(p,a,b)
if __name__=='__main__':unittest.main()
