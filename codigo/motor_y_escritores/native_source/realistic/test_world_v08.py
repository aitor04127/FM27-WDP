import unittest
from world_v08 import scope, build_preview, report
from preflight_v08 import manifest

def player(): return dict(reader_uid=100,unique_id=101,name='Prueba',club_name='Club',birth_date='2008-01-01',age=19,ca=132,pa=146,team_id=5,club_uid=10,team_slot=0,natural_positions=['AMC'])
def stat(kind='OVERALL',n=21,minutes=1756,rating=7.6,team=5): return dict(player_uid=100,kind=kind,team_id=team,club_uid=10,team_slot=0,starts=n,substitute_appearances=0,rated_appearances=n,minutes=minutes,average_rating=rating,goals=4,assists=5)
def snapshot(): return dict(schema=1,build='test',saves_loaded=1,game_date=20270621,players=[dict(uid=101,dateOfBirth=dict(year=2008,month=1,day=1),age=19,currentAbility=132,potentialAbility=146)])
def diag(): return dict(mode='hypothetical_read_only',source_sha256='test',write_authorized=False,game_date='2027-06-21')
class WorldTests(unittest.TestCase):
    def test_scope(self): self.assertEqual(scope(player(),[stat(),stat('LEAGUE')])[0],'scope_reconciled')
    def test_calendar_not_double(self): self.assertEqual(scope(player(),[stat(),stat('LEAGUE'),stat('CALENDAR_YEAR_OVERALL')])[0],'scope_reconciled')
    def test_split_mismatch(self): self.assertEqual(scope(player(),[stat(),stat('LEAGUE',minutes=1757)])[0],'component_totals_mismatch')
    def test_wrong_team(self): self.assertEqual(scope(player(),[stat(),stat('LEAGUE',team=6)])[0],'team_scope_ambiguous')
    def test_two_overall(self): self.assertEqual(scope(player(),[stat(),stat()])[0],'multiple_overall')
    def test_wrong_rating(self): self.assertEqual(scope(player(),[stat(),stat('LEAGUE',rating=6.9)])[0],'rating_mismatch')
    def test_short(self): self.assertEqual(scope(player(),[stat(n=14)])[0],'insufficient_sample')
    def preview(self): return build_preview({100:player()},[stat(),stat('LEAGUE')],2027,.8)
    def test_preview(self):
        row=self.preview()[0]; self.assertEqual((row['new_ca'],row['new_pa']),(133,148)); self.assertFalse(row['write_authorized']); self.assertFalse(row['season_closed'])
    def test_duplicate_identity(self):
        other=player()|{'reader_uid':102}; r=build_preview({100:player(),102:other},[stat(),stat('LEAGUE')],2027,.8); self.assertEqual(report(r)['evaluated'],0)
    def test_preflight(self):
        m=manifest({100:player()},self.preview(),diag(),snapshot(),'test'); self.assertEqual(len(m['players']),1); self.assertFalse(m['write_authorized']); self.assertEqual(m['players'][0]['uid'],101)
    def test_mismatch(self):
        s=snapshot(); s['players'][0]['currentAbility']=133; m=manifest({100:player()},self.preview(),diag(),s,'test'); self.assertEqual(m['players'],[])
    def test_date(self):
        s=snapshot(); s['game_date']=20270622
        with self.assertRaises(ValueError): manifest({100:player()},self.preview(),diag(),s,'test')
    def test_tampered(self):
        rows=self.preview(); rows[0]['new_pa']=200
        with self.assertRaises(ValueError): manifest({100:player()},rows,diag(),snapshot(),'test')
    def test_no_authorization(self):
        rows=self.preview(); rows[0]['write_authorized']=True
        with self.assertRaises(ValueError): manifest({100:player()},rows,diag(),snapshot(),'test')
if __name__=='__main__': unittest.main()
