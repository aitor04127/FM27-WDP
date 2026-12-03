import unittest
from datetime import date
from types import SimpleNamespace as N
from unittest.mock import patch
from contextlib import nullcontext
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from auditar_partidos_fechados import audit, identity_lookup, declared_leagues, load, BASE, MAPPING, capture, historical_scope, CALENDAR, PREVIEW
from test_beta_deportiva import fixture, match, START, END, DAY


def f(day=DAY, **kw):
    return fixture(day,**(dict(season_start_year=2027)|kw))


def m(day=DAY, **kw):
    return match(day,**(dict(opponent_club_uid=200,opponent_team_slot=0,entered_at_minute=None,goals=1,assists=2,rating=7.1)|kw))


class DatedAudit(unittest.TestCase):
    def run_audit(self, fs, ms, stages=None):
        return audit(fs,ms,stages if stages is not None else [N(id=777,competition_id=16)],{7:(9001,'Uno',True)}, {(16,2027)},START,END)

    def test_stats_and_substitute(self):
        day=date(2028,4,12)
        r=self.run_audit([f(),f(day,home_club_uid=300)], [m(),m(day,minutes=30,entered_at_minute=60,rating=None,goals=0,assists=0)])
        self.assertEqual((r['matched_rows'],r['movers_with_multiple_clubs'],r['declared_league_rows']), (2,1,2))
        self.assertEqual(r['by_reference'][0]['counters'],dict(starts=1,substitute_appearances=1,minutes=120,goals=1,assists=2,rated_appearances=1,rating_tenths=71))
        self.assertFalse(r['complete_annual_coverage']);self.assertFalse(r['write_authorized']);self.assertEqual(r['game_writes'],0)

    def test_stage_space_candidate(self):
        r=self.run_audit([f()],[m(competition_id=777)])
        self.assertEqual(r['join_modes'],{'STAGE':1})

    def test_equal_ids_not_double_counted(self):
        r=self.run_audit([f(stage_id=16)],[m()], [N(id=16,competition_id=16)])
        self.assertEqual(r['join_modes'],{'BOTH':1})

    def test_conflicting_namespaces_hold(self):
        r=self.run_audit([f(),f(stage_id=16,competition_id=50,home_club_uid=301)],[m()], [N(id=777,competition_id=16),N(id=16,competition_id=50)])
        self.assertEqual(r['matched_rows'],0);self.assertEqual(r['held']['NO_UNIQUE_VALID_FIXTURE'],1)

    def test_duplicate_stage_held(self):
        self.assertEqual(self.run_audit([f()],[m()],[N(id=777,competition_id=16)]*2)['matched_rows'],0)

    def test_duplicate_player_day_across_competitions_held(self):
        r=self.run_audit([f()],[m(),m(competition_id=999)])
        self.assertEqual(r['held']['DUPLICATE_OR_CONFLICTING_PLAYER_DAY'],2)

    def test_undeclared_and_reserve_not_official(self):
        day=date(2028,4,12)
        r=self.run_audit([f(home_team_slot=1),f(day,competition_id=80,stage_id=900)], [m(),m(day,competition_id=80)], [N(id=777,competition_id=16),N(id=900,competition_id=80)])
        self.assertEqual((r['unclassified_rows'],r['declared_league_rows']),(2,0));self.assertEqual(r['matched_rows'],2)

    def test_boundaries_and_no_stats(self):
        r=self.run_audit([f(START),f(END),f()],[m(START),m(END),m(has_stats=False)])
        self.assertEqual(r['coverage']['boundary_rows'],2);self.assertEqual(r['matched_rows'],0)

    def test_invalid_counters_and_wrong_opponent(self):
        for fields in (dict(minutes=0),dict(goals=-1),dict(assists=None),dict(rating=float('nan')),dict(rating=7.12),dict(opponent_club_uid=201),dict(opponent_team_slot=1),dict(player_name='Otro')):
            with self.subTest(fields=fields):self.assertEqual(self.run_audit([f()],[m(**fields)])['matched_rows'],0)

    def test_different_season_not_classified(self):
        self.assertEqual(self.run_audit([f(season_start_year=2028)],[m()])['unclassified_rows'],1)

    def test_real_archived_mapping_and_movers(self):
        old,cur=map(load,(BASE/'old_players.json',BASE/'current_players.json'))
        refs=declared_leagues(load(MAPPING),old,cur)
        self.assertEqual(len(refs),17);self.assertIn((0,2027),refs)
        lookup=identity_lookup(old,cur)
        self.assertEqual(sum(mover for uid,name,mover in lookup.values()),456)
        with self.assertRaisesRegex(ValueError,'MAPPING_CHECKPOINT'):declared_leagues(load(MAPPING),old,dict(cur,sha='bad'))

    def test_wrong_file_rejected_before_reader(self):
        old,cur=map(load,(BASE/'old_players.json',BASE/'current_players.json'))
        with TemporaryDirectory() as d:
            p=Path(d)/'dummy.fm';p.write_bytes(b'not a save')
            with self.assertRaisesRegex(ValueError,'CHECKPOINT_MISMATCH'):capture(p,old,cur,load(MAPPING))
            self.assertEqual(p.read_bytes(),b'not a save')

    def test_capture_mock_reader_and_changed_file(self):
        with TemporaryDirectory() as d:
            p=Path(d)/'dummy.fm';p.write_bytes(b'fake save')
            digest=hashlib.sha256(p.read_bytes()).hexdigest()
            player=dict(uid=9001,reader=7,name='Uno',birth='2000-01-01',team=10)
            old=dict(sha='old',build='test-build',game_date=START.isoformat(),players=[dict(player,team=30)])
            cur=dict(sha=digest,build='test-build',game_date=END.isoformat(),players=[player])
            mapping=dict(baseline='old',checkpoint=digest,build='test-build',divisions=[dict(reference=16,season=2027)])
            save=N(info=N(game='FM27',build='test-build',game_date=END),fixtures=lambda:[f()],stages=lambda:[N(id=777,competition_id=16)],player_match_stats=lambda:[m()])
            reader=N(open=lambda path,strict:nullcontext(save))
            with patch.dict('sys.modules',{'fmsave':reader}):
                result=capture(p,old,cur,mapping)
                self.assertEqual((result['checkpoint'],result['matched_rows']),(digest,1))
                self.assertEqual(result['mover_activity'][0]['counters']['minutes'],90)
                self.assertEqual(p.read_bytes(),b'fake save')
                def changed():
                    p.write_bytes(b'changed by simulated external process')
                    return [m()]
                save.player_match_stats=changed
                with self.assertRaisesRegex(ValueError,'SAVE_CHANGED'):capture(p,old,cur,mapping)

    def test_unresolved_reference_and_row_balance(self):
        r=self.run_audit([f()],[m(competition_id=999)])
        self.assertEqual(r['unresolved_references'],[dict(raw_reference=999,reason='NO_UNIQUE_VALID_FIXTURE',rows=1)])
        self.assertEqual(r['matched_rows']+sum(r['held'].values()),r['coverage']['linked_rows_in_window'])

    def test_historical_scope_preserves_rollover(self):
        old,cur=map(load,(BASE/'old_players.json',BASE/'current_players.json'))
        refs=historical_scope(load(MAPPING),old,cur,load(CALENDAR),load(PREVIEW))
        self.assertEqual(len(refs),20)
        self.assertTrue({(124,2027),(124,2028),(293,2027),(51,2027)} <= refs)
        with self.assertRaisesRegex(ValueError,'HISTORICAL_SCOPE_MISMATCH'):
            historical_scope(load(MAPPING),old,cur,dict(load(CALENDAR),sha='bad'),load(PREVIEW))
