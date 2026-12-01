import unittest
from contrastar_historial import audit

def player(reader,birth='2000-01-01'):
    return dict(uid=1,reader=reader,birth=birth,ca=100,pa=130,name='A')
def row(reader,**changes):
    return dict(dict(reader=reader,team=2,minutes=1500,rated=20,goals=3,assists=4,rating=7.1,year=2026,comp=7),**changes)
def run(rows, baseline=None,birth='2000-01-01'):
    return audit(dict(players=[player(10)],league=baseline if baseline is not None else [row(10)]),dict(players=[player(20,birth)]),rows)
class Tests(unittest.TestCase):
    def test_exact(self):
        a=run([row(20)])
        self.assertEqual(a['crossmatched_unique_players'],1)
        self.assertEqual(a['candidate_year_counts'],{'2026':1})
        self.assertFalse(a['write_authorized'])
        self.assertFalse(a['prior_history_enabled'])
    def test_reader_changed(self):
        self.assertEqual(run([row(10)])['crossmatched_unique_players'],0)
    def test_birth_conflict(self):
        self.assertEqual(run([row(20)],birth='2001-01-01')['crossmatched_unique_players'],0)
    def test_duplicates(self):
        self.assertEqual(run([row(20),row(20)])['counts']['ambiguous_archive_matches'],1)
    def test_baseline_duplicates(self):
        self.assertEqual(run([row(20)],[row(10),row(10)])['counts']['ambiguous_baseline_rows'],1)
    def test_minutes_mismatch(self):
        self.assertEqual(run([row(20,minutes=1600)])['counts']['no_archive_match'],1)
    def test_rating_tolerance(self):
        self.assertEqual(run([row(20,rating=7.104)])['crossmatched_unique_players'],1)
        self.assertEqual(run([row(20,rating=7.11)])['crossmatched_unique_players'],0)
    def test_low_sample(self):
        self.assertEqual(run([row(20)],[row(10,rated=3)])['eligible_unique_players'],0)
    def test_different_team(self):
        self.assertEqual(run([row(20,team=3)])['crossmatched_unique_players'],0)
    def test_null_rating(self):
        self.assertEqual(run([row(20,rating=None)])['crossmatched_unique_players'],0)
if __name__=='__main__':unittest.main()
