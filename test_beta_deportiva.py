from datetime import date
from types import SimpleNamespace
import unittest

from beta_deportiva import evaluate, SAMPLE, CALENDAR
from participacion_fechada import observed_minutes

START = date(2027,6,21)
END = date(2028,6,21)
DAY = date(2028,3,14)


def fixture(day=DAY, club=100, **kw):
    fields = dict(played=True, date=day, stage_id=777, competition_id=16,
                  home_team_id=10, away_team_id=20, home_club_uid=club,
                  away_club_uid=200, home_team_slot=0, away_team_slot=0)
    return SimpleNamespace(**(fields | kw))


def match(day=DAY, **kw):
    fields = dict(player_uid=7, player_name='Uno', has_stats=True, date=day,
                  competition_id=16, opponent_team_id=20, stats_in_range=True, minutes=90)
    return SimpleNamespace(**(fields | kw))


class DatedEvidence(unittest.TestCase):
    def observed(self, fixtures, matches):
        return observed_minutes(fixtures,matches,{7:(9001,'Uno')},{777:16},START,END)['observed']

    def test_move_counts_minimum_once_per_day(self):
        later = date(2028,4,12)
        self.assertEqual(self.observed([fixture(),fixture(later,300)], [match(),match(later,minutes=45)]),
                         [dict(uid=9001,clubs={100:90,300:45},minutes=135)])

    def test_conflicts_and_reserves(self):
        for fixtures,matches in (([fixture(),fixture(club=300)],[match()]),
                ([fixture()],[match(),match()]), ([fixture(home_team_slot=1)],[match()]),
                ([fixture()],[match(stats_in_range=False)]), ([fixture()],[match(player_name='Otro')]),
                ([fixture(stage_id=16,competition_id=777)],[match()])):
            with self.subTest(fixtures=fixtures,matches=matches):
                self.assertEqual(self.observed(fixtures,matches),[])

    def test_missing_and_boundary_records(self):
        self.assertEqual(self.observed([fixture(START),fixture(END),fixture()],
            [match(START),match(END),match(has_stats=False)]),[])

    def test_real_archived_preview_explains_every_bound_player(self):
        r=evaluate(SAMPLE,CALENDAR)
        self.assertEqual((r['clubes'],r['vinculados'],r['evaluados']),(48,500,230))
        self.assertEqual(sum(r['retenidos_motor'].values()),270)
        self.assertEqual(sum(r['retenidos_identidad'].values()),2)
        self.assertEqual(sum(x['pa_propuesta'] is None for x in r['jugadores']),270)
        for p in r['jugadores']:
            self.assertEqual(bool(p['motivo_retencion']),p['pa_propuesta'] is None)
        self.assertEqual(r['game_writes'],0)


class DeclaredScope(unittest.TestCase):
    def setUp(self):
        from beta_deportiva import load
        self.calendar = load(CALENDAR)

    def test_rollover_uses_only_clubs_present_in_both_seasons(self):
        from capturar_beta_deportiva import choose_clubs
        fixtures=[fixture(competition_id=124,season_start_year=2027),
                  fixture(competition_id=124,season_start_year=2028,away_club_uid=300)]
        self.assertEqual(choose_clubs(self.calendar,fixtures,[124]),[(100,124)])

    def test_repeated_or_unknown_ref_fails(self):
        from capturar_beta_deportiva import choose_clubs
        for refs in ([],[51,51],[987654]):
            with self.assertRaises(ValueError):
                choose_clubs(self.calendar,[],refs)


class ConsoleBeta(unittest.TestCase):
    def test_existing_report_survives_retry(self):
        import subprocess
        import sys
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)/'previa.json'
            target.write_bytes(b'previo')
            run=subprocess.run([sys.executable,'-B',str(Path(__file__).with_name('beta_deportiva.py')),
                                '--salida',str(target)],capture_output=True)
            self.assertNotEqual(run.returncode,0)
            self.assertEqual(target.read_bytes(),b'previo')

    def test_partial_inputs_are_rejected(self):
        import subprocess
        import sys
        from pathlib import Path
        run=subprocess.run([sys.executable,'-B',str(Path(__file__).with_name('beta_deportiva.py')),
                            '--capturas',str(SAMPLE)],capture_output=True)
        self.assertEqual(run.returncode,2)


class AnnualBridge(unittest.TestCase):
    def test_girona_rehearsal_reserves_once_and_rejects_stale_checkpoint(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from beta_deportiva import load
        from ensayar_beta_anual import rehearse_beta
        from transaccion_anual import RehearsalLedger, BUILD

        old, cur, before, after, selection = [load(SAMPLE / (name + '.json')) for name in
            ('old_players', 'current_players', 'old_stats', 'current_stats', 'selection')]
        inputs = old, cur, before, after, load(CALENDAR), selection
        # The source player values are real; the session and annual ledger are simulated.
        rows = [dict(uid=p['uid'], dateOfBirth=dict(zip(('year','month','day'),
                     map(int,p['birth'].split('-')))), currentAbility=p['ca'],
                     potentialAbility=p['pa']) for p in cur['players']
                if p['uid'] and p['birth'] and 1 <= p['ca'] <= p['pa'] <= 200]
        rows = list({p['uid']:p for p in rows}.values())
        career = 'fa9aeba8-7eac-5abc-adb3-7f614495edc7'
        snapshot = dict(schema=1, build=BUILD, game_date=20280621, saves_loaded=1, players=rows)
        state = dict(status='KNOWN_STATE_READ_ONLY', local_enabled=True, write_authorized=False,
                     career=career, checkpoint=cur['sha'], date=20280621, loads=1, count=len(rows))
        schedule = dict(policy='ANNUAL_GAME_DATE', status='DATE_REACHED_READ_ONLY',
                        write_authorized=False, closure_required=False, career=career,
                        checkpoint=cur['sha'], month=6, day=20, cycle_year=2028,
                        game_date='2028-06-21', first_registered_date='2027-06-21',
                        due_date='2028-06-20')
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'annual_rehearsal.sqlite3'
            ledger = RehearsalLedger(path)
            try:
                with self.assertRaisesRegex(ValueError, 'otro guardado'):
                    rehearse_beta(ledger,schedule,dict(state,checkpoint='a'*64),snapshot,*inputs)
                result = rehearse_beta(ledger,schedule,state,snapshot,*inputs)
                self.assertEqual(result['status'],'VERIFIED_SIMULATION_ONLY')
                self.assertEqual(result['game_writes'],0)
                self.assertEqual(result['targets'],13)
            finally:
                ledger.close()
            ledger = RehearsalLedger(path)
            try:
                self.assertEqual(rehearse_beta(ledger,schedule,state,snapshot,*inputs)['status'],
                                 'BLOCKED_CYCLE_ALREADY_REHEARSED')
            finally:
                ledger.close()

class CandidateTargets(unittest.TestCase):
    def test_shared_conversion_validates_current_player_and_never_changes_ca(self):
        from beta_deportiva import candidate_pa_changes
        cur=dict(sha='b',game_date='2027-06-20',players=[dict(uid=1,birth='2001-01-02',ca=100,pa=120)])
        row=dict(uid=1,ca=100,pa_actual=120,pa_propuesta=123)
        report=dict(estado='PREVISUALIZACION_SUPERVISADA',write_authorized=False,game_writes=0,
            final='b',ventana=['2026-07-13','2027-06-20'],jugadores=[row])
        self.assertEqual(candidate_pa_changes(report,cur),[dict(uid=1,birth=20010102,ca=100,pa=120,new_ca=100,new_pa=123)])
        for changed in (dict(row,pa_propuesta=119),dict(row,ca=101),dict(row,pa_propuesta=201)):
            with self.assertRaises(ValueError):candidate_pa_changes(dict(report,jugadores=[changed]),cur)
        with self.assertRaises(ValueError):candidate_pa_changes(dict(report,jugadores=[row,row]),cur)
        with self.assertRaises(ValueError):candidate_pa_changes(report,dict(cur,players=cur['players']*2))
        with self.assertRaises(ValueError):candidate_pa_changes(dict(report,final='other'),cur)
