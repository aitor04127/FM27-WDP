import json, tempfile, unittest
from pathlib import Path
from datetime import date
from types import SimpleNamespace as N
from extract_v07 import *

def p(uid=100,unique=101): return dict(reader_uid=uid,unique_id=unique,name='Dani Fernández',club_name='Girona F.C.',birth_date='2008-01-01',age=19,ca=132,pa=146)
def s(uid=100,kind='OVERALL',rated=21,minutes=1500): return dict(player_uid=uid,kind=kind,starts=18,substitute_appearances=3,minutes=minutes,rated_appearances=rated,average_rating=7.62,goals=4,assists=5)
def snap(uid=101): return dict(game_date=20270630,players=[dict(uid=uid,dateOfBirth=dict(year=2008,month=1,day=1),age=19,currentAbility=132,potentialAbility=146)])
class ExtractTests(unittest.TestCase):
    def test_no_double_count(self):
        r,c,k=aggregate({100:p()},[s(),s(kind='LEAGUE')]); self.assertEqual(r[0]['rated_matches'],21); self.assertFalse(r[0]['closed']); self.assertIsNone(r[0]['level'])
    def test_multi(self): self.assertEqual(aggregate({100:p()},[s(),s()])[0][0]['status'],'multiple_overall_requires_scope_validation')
    def test_invalid(self): self.assertEqual(aggregate({100:p()},[s(rated=22)])[0][0]['status'],'invalid_stats')
    def test_missing(self): self.assertEqual(aggregate({100:p()},[])[0][0]['status'],'no_overall')
    def test_minute(self): self.assertEqual(aggregate({100:p()},[s(minutes=899)])[0][0]['status'],'insufficient_sample')
    def test_duplicate(self):
        with self.assertRaises(ValueError): unique_players([p(),p()])
    def test_crossmatch(self): self.assertEqual(crossmatch({100:p()},snap(),20270630)[0][0]['live_uid'],101)
    def test_wrong_space(self): self.assertIsNone(crossmatch({100:p()},snap(100),20270630)[0][0]['live_uid'])
    def test_ambiguous(self): self.assertEqual(crossmatch({100:p(),102:p(102)},snap(),20270630)[1]['missing_or_ambiguous_unique_id'],2)
    def test_wrong_date(self):
        with self.assertRaises(ValueError): crossmatch({100:p()},snap(),20270629)
    def test_wrong_birth(self):
        q=snap(); q['players'][0]['dateOfBirth']['day']=2; self.assertIsNone(crossmatch({100:p()},q,20270630)[0][0]['live_uid'])
    def test_orphan(self): self.assertEqual(aggregate({100:p()},[s(123)])[1]['orphan_rows'],1)
    def test_adapter(self):
        class Fake:
            info=N(game='FM27',build='test',known_build=False,game_date=date(2027,6,30))
            def __enter__(self): return self
            def __exit__(self,*a): pass
            def players(self): return [N(uid=100,unique_id=101,name='Dani Fernández',birth_date=date(2008,1,1),age=19,club_name='Girona F.C.',ability=N(current=132,potential=146))]
            def player_season_stats(self): return [N(**s())]
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'test.fm'; path.write_bytes(b'fake'); out=Path(d)/'out'
            report=extract(path,out,snap(),N(__name__='fake',open=lambda *a,**k:Fake()))
            self.assertEqual(report['status'],'decoded_not_validated'); self.assertFalse(report['write_authorized']); self.assertEqual(report['dani_reference'][0]['minutes'],1500); self.assertEqual(report['optional']['history']['status'],'unavailable'); self.assertEqual(path.read_bytes(),b'fake')
