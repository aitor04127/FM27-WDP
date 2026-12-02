import copy
import json
from pathlib import Path
import unittest
from unittest.mock import patch
import beta_anual_nativa as native
from transaccion_anual import BUILD, native_digest


class SportsNative(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cur=native.load(native.SAMPLE/'current_players.json')
        rows={p['uid']:dict(uid=p['uid'],dateOfBirth=dict(zip(('year','month','day'),
                     map(int,p['birth'].split('-')))),currentAbility=p['ca'],potentialAbility=p['pa'],name=p['name'],fullName=p['name'],age=25,clubUid=1,nationUid=1,positions=[],contractExpires=None)
              for p in cur['players'] if p['uid'] and p['birth'] and 1<=p['ca']<=p['pa']<=200}
        cls.snapshot=dict(schema=1,build=BUILD,game_date=20280621,saves_loaded=1,players=list(rows.values()))
        cls.state=dict(status='KNOWN_STATE_READ_ONLY',local_enabled=True,write_authorized=False,
                       career=native.w.pf.CAREER,checkpoint=native.w.pf.CURRENT,date=20280621,loads=1,count=len(rows))
        cls.schedule=dict(policy='ANNUAL_GAME_DATE',status='DATE_REACHED_READ_ONLY',write_authorized=False,
                          closure_required=False,career=cls.state['career'],checkpoint=cls.state['checkpoint'],
                          month=6,day=20,cycle_year=2028,game_date='2028-06-21',
                          first_registered_date='2027-06-21',due_date='2028-06-20')

    def prepare(self):
        # Archived sports population is a subset, not the native 64,327 players.
        with patch.object(native,'NATIVE_COUNT',self.state['count']):
            return native.prepare_sports(self.schedule,self.state,self.snapshot,copy.deepcopy(self.snapshot))

    def test_exact_native_contract_and_rust_fixture(self):
        plan,report=self.prepare()
        self.assertEqual(len(plan['changes']),13)
        self.assertEqual(native_digest(plan['changes']),native.TARGET_SHA)
        self.assertEqual(sum(r['new_pa']-r['pa'] for r in plan['changes']),37)
        self.assertTrue(all(r['ca']==r['new_ca'] for r in plan['changes']))
        self.assertFalse(plan['write_authorized'])
        self.assertEqual(report['game_writes'],0)
        path=native.w.pf.MOTOR/'native_source/crates/wdp-annual-preflight/fixtures/sports_targets.json'
        self.assertEqual(json.loads(path.read_text()),plan['changes'])

    def test_population_count_gate(self):
        with self.assertRaisesRegex(ValueError,'Plan deportivo distinto'):
            native.prepare_sports(self.schedule,self.state,self.snapshot,self.snapshot)

    def test_two_snapshots_must_match(self):
        second=copy.deepcopy(self.snapshot);second['players'][0]['potentialAbility']+=1
        with self.assertRaisesRegex(ValueError,'Lecturas nativas distintas'):
            native.prepare_sports(self.schedule,self.state,self.snapshot,second)

    def test_wrong_checkpoint(self):
        state=dict(self.state,checkpoint='a'*64)
        with patch('ensayar_beta_anual.build_report', side_effect=AssertionError('No calcular estadísticas')) as compute:
            with self.assertRaisesRegex(ValueError,'otro guardado'):
                native.prepare_sports(self.schedule,state,self.snapshot,self.snapshot)
            compute.assert_not_called()

    def test_wrong_date_and_cycle_rejected_before_statistics(self):
        cases = ((self.schedule,dict(self.state,date=20280622),'otra fecha'),
                 (dict(self.schedule,cycle_year=2029),self.state,'otro ciclo anual'))
        for schedule,state,error in cases:
            with self.subTest(error=error):
                with patch('ensayar_beta_anual.build_report', side_effect=AssertionError('No calcular estadísticas')) as compute:
                    with self.assertRaisesRegex(ValueError,error):
                        native.prepare_sports(schedule,state,self.snapshot,self.snapshot)
                    compute.assert_not_called()

    def test_calculated_report_still_checked(self):
        for result,error in ((dict(final='a'*64,ventana=['2027-06-21','2028-06-21']),'otro guardado'),
                             (dict(final=self.state['checkpoint'],ventana=['2027-06-21','2028-06-22']),'otra fecha')):
            with self.subTest(error=error):
                with patch('ensayar_beta_anual.build_report', return_value=result) as compute:
                    with self.assertRaisesRegex(ValueError,error):
                        native.prepare_sports(self.schedule,self.state,self.snapshot,self.snapshot)
                    compute.assert_called_once()

    def test_rejects_recomputed_but_different_valid_targets(self):
        plan,_=self.prepare()
        from contrato_nativo_anual import compact_plan
        changes=copy.deepcopy(plan['changes']);changes[0]['new_pa']-=1
        bad=compact_plan(self.schedule,self.state,self.snapshot,changes)
        with patch.object(native,'NATIVE_COUNT',self.state['count']):
            with self.assertRaisesRegex(ValueError,'Plan deportivo distinto'):
                native.check_sports_plan(bad)

    def test_historical_anchor_uses_actual_previous_journal(self):
        journal=native.w.pf.ROOT/'evidencia/beta_5f64d6f/native.jsonl'
        rows=[json.loads(line) for line in journal.read_text(encoding='utf-8-sig').splitlines()]
        self.assertEqual(native.load(native.HISTORICAL_INTENTS),rows[1:-1])
        self.assertEqual(rows[0]['expected_sha'],rows[-1]['expected_sha'])
        self.assertEqual(rows[-1]['expected_sha'],native.HISTORICAL_AFTER_SHA)
        self.assertEqual(len(rows[1:-1]),184)

    def test_historical_projection_does_not_mutate_and_rejects_stale_pa(self):
        source=[dict(uid=1,potentialAbility=150)]
        intent=dict(uid=1,field='pa',status='INTENT',old=150,new=151)
        self.assertEqual(native.historical_projection(source,[intent]),native_digest([dict(uid=1,potentialAbility=151)]))
        self.assertEqual(source,[dict(uid=1,potentialAbility=150)])
        for bad in ([dict(intent,old=149)], [intent,intent]):
            with self.assertRaises(ValueError):native.historical_projection(source,bad)

    def test_feature_does_not_replace_old_gate(self):
        root=native.w.pf.MOTOR/'native_source/crates/wdp-annual-preflight'
        source=(root/'src/disposable_trial.rs').read_text()
        self.assertIn(native.TARGET_SHA,source)
        self.assertIn(native.HISTORICAL_AFTER_SHA,source)
        self.assertIn('sports-copy-trial = ["disposable-trial"]',(root/'Cargo.toml').read_text())
        self.assertIn('trial_plan(&raw,m,before)?',source)
        self.assertIn('registered_gate(m,&original,&copy,&root)?',source)
        self.assertIn('beta_deportiva_nativa',source)

if __name__=='__main__':unittest.main()
