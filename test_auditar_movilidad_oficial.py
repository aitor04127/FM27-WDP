import json
from pathlib import Path
from datetime import date
import unittest
from auditar_movilidad_oficial import audit
from participacion_fechada import observed_minutes
from test_beta_deportiva import fixture,match,START,END,DAY

E=Path(__file__).resolve().parent/'evidencia'
load=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))

class Mobility(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base=E/'motor_oficial_20261202/divisiones'
        cls.inputs=[load(base/(n+'.json')) for n in ('old_players','current_players','old_stats','current_stats')]
        cls.dated=load(E/'beta_deportiva_supervisada/girona.json')
    def test_historical_movers(self):
        r=audit(*self.inputs,self.dated)
        self.assertEqual((r['movers'],r['both_team_ids_present'],r['multi_club_bucket_evidence'],r['both_endpoint_team_activity_seen'],r['movers_with_dated_minutes']), (456,421,367,304,11))
        self.assertEqual(r['annual_stints_verified'],0);self.assertEqual(r['game_writes'],0)
        self.assertTrue(all('new_pa' not in x for x in r['rows']))
    def test_wrong_checkpoint(self):
        with self.assertRaisesRegex(ValueError,'CHECKPOINT'):audit(self.inputs[0],self.inputs[1],dict(self.inputs[2],sha='bad'),self.inputs[3],self.dated)
    def test_wrong_dated_report(self):
        with self.assertRaisesRegex(ValueError,'DATED_REPORT'):audit(*self.inputs,dict(self.dated,final='bad'))
    def test_runs_return_to_original_club(self):
        d2,d3=date(2028,4,12),date(2028,5,12)
        r=observed_minutes([fixture(),fixture(d2,300),fixture(d3)], [match(),match(d2,minutes=45),match(d3,minutes=60)],{7:(9001,'Uno')},{777:16},START,END)
        runs=r['observed_club_runs'][0]
        self.assertEqual([x['club_uid'] for x in runs['runs']],[100,300,100]);self.assertFalse(runs['full_stints_verified'])
        self.assertEqual(r['observed'][0]['minutes'],195)
        self.assertEqual(runs['runs'][1]['first_observed'],'2028-04-12')
    def test_other_competition_same_day_held(self):
        r=observed_minutes([fixture()], [match(),match(competition_id=88)],{7:(9001,'Uno')},{777:16},START,END)
        self.assertEqual(r['observed'],[]);self.assertEqual(r['held']['ambiguous_or_unusable_player_day'],1)
    def test_unordered_input_runs_sorted(self):
        later=date(2028,4,12)
        r=observed_minutes([fixture(later,300),fixture()], [match(later),match()],{7:(9001,'Uno')},{777:16},START,END)
        self.assertEqual([x['club_uid'] for x in r['observed_club_runs'][0]['runs']],[100,300])
