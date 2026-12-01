import unittest
from diagnosticar_archivos import archive_audit, peer_audit

def player(uid=1,team=2,reader=10):return dict(uid=uid,team=team,reader=reader,birth='2000-01-01',ca=100,pa=130,name='test')
def row(**kw):return dict(dict(reader=10,team=2,year=2027,comp=16,minutes=1800,rated=20,goals=4,assists=3,rating=7.1,apps=20),**kw)
def check(archive,old_rows=(),cur_rows=(),members=None,activity=None):
    old=dict(players=[player()],league=list(old_rows));cur=dict(players=[player()],league=list(cur_rows),activity=activity or {})
    return archive_audit(old,cur,archive,{2:{16}} if members is None else members)['by_competition'].get('16',{})
class ArchiveTest(unittest.TestCase):
    def test_exact(self):self.assertEqual(check([row()])['unique_year_and_comp_candidate'],1)
    def test_unknown(self):self.assertEqual(check([row(comp=65535)])['ambiguous_or_unmapped_year_candidate'],1)
    def test_duplicates(self):self.assertEqual(check([row(),row()])['ambiguous_or_unmapped_year_candidate'],1)
    def test_different_year(self):self.assertEqual(check([row(year=2026)])['no_2027_archive_candidate'],1)
    def test_prior_not_current(self):self.assertEqual(check([row()],old_rows=[row()])['prior_snapshot_matching_rows'],1)
    def test_wrong_team(self):self.assertEqual(check([row(team=4)])['no_2027_archive_candidate'],1)
    def test_active(self):self.assertEqual(check([row()],cur_rows=[row()])['active_league_row'],1)
    def test_excluded(self):self.assertEqual(check([row()],members={}),{})
    def test_other_activity(self):self.assertEqual(check([],activity={10:[[3,200]]})['other_positive_activity'],1)
    def test_peer_empty(self):self.assertEqual(peer_audit([])['counts'],{})
    def test_peer_small(self):
        x=dict(uid=1,competition=16,position='MC',start_ca=100,ca=105,pa=130,age=25,age_start=24,league_matches=20,league_minutes=1800,fixture_count=34,league_rating=7.0)
        self.assertEqual(peer_audit([x])['counts'],{'small_competition_sample':1})
    def test_invalid_sample(self):
        x=dict(uid=1,competition=16,position='MC',start_ca=100,ca=105,pa=130,age=25,age_start=24,league_matches=3,league_minutes=180,fixture_count=34,league_rating=7.0)
        self.assertEqual(peer_audit([x])['counts'],{'invalid_engine_input':1})
if __name__=='__main__':unittest.main()
