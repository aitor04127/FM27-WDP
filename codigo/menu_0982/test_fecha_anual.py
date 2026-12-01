import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fecha_anual import schedule, load_settings, assess_date
from wdp_safety_0982 import UnifiedWorker

class AnnualDate(unittest.TestCase):
    def test_before_first_date(self):
        r=schedule(20280619,20270621)
        self.assertEqual((r['status'],r['cycle_year'],r['due_date']),('WAITING_FIRST_ANNUAL_DATE',None,'2028-06-20'))
    def test_exact(self):
        r=schedule(20280620,20270621)
        self.assertEqual((r['status'],r['cycle_year']),('DATE_REACHED_READ_ONLY',2028))
    def test_skipped_date(self):
        r=schedule(20280625,20270621)
        self.assertEqual((r['cycle_year'],r['due_date']),(2028,'2028-06-20'))
    def test_january_same_cycle(self):
        self.assertEqual(schedule(20290101,20270621)['cycle_year'],2028)
    def test_next_cycle(self):
        self.assertEqual(schedule(20290620,20270621)['cycle_year'],2029)
    def test_no_backfill(self):
        self.assertEqual(schedule(20300625,20270621)['cycle_year'],2030)
    def test_registered_late(self):
        self.assertIsNone(schedule(20280622,20280621)['cycle_year'])
    def test_registered_on_due_date(self):
        self.assertIsNone(schedule(20280620,20280620)['cycle_year'])
    def test_changed_day_same_cycle(self):
        self.assertEqual(schedule(20280701,20270621,6,25)['cycle_year'],2028)
    def test_no_authorization(self):
        r=schedule(20280621,20270621)
        for k in ('write_authorized','native_save_identity_verified','season_closure_verified','applied_ledger_verified','closure_required'):
            self.assertIs(r[k],False)
        self.assertEqual(r['production_eligible'],0)
    def test_invalid_dates(self):
        for args in [(20280230,20270621),(20280621,20290620),(20280621,20270621,2,29),(True,20270621),(20280621,20270621,True,20)]:
            with self.subTest(args=args), self.assertRaises((ValueError,TypeError)):schedule(*args)
    def test_settings(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'fecha_anual.json'
            self.assertEqual(load_settings(p),(6,20))
            p.write_text(json.dumps(dict(schema=1,month=7,day=1)))
            self.assertEqual(load_settings(p),(7,1))
            for bad in [dict(schema=True,month=6,day=20),dict(schema=1,month=2,day=29),dict(schema=1,month=6,day=31),dict(schema=1,month=6,day=True)]:
                p.write_text(json.dumps(bad))
                with self.assertRaises(ValueError):load_settings(p)
    def test_disabled(self):
        self.assertEqual(assess_date(None,{},Path('absent'))['status'],'WAITING_KNOWN_ENABLED_STATE')
    def test_projection_and_invalid_config(self):
        state=dict(status='KNOWN_STATE_READ_ONLY',local_enabled=True,write_authorized=False,checkpoint='h',career='x',date=20280621,count=10)
        chain=[dict(career='x',date=20280621,count=10),dict(career='x',date=20270621,count=10)]
        with tempfile.TemporaryDirectory() as d,patch('fecha_anual.ancestors',return_value=chain),patch('estado_ciclo_copia.ancestors',return_value=chain),patch('wdp_menu_adapter.Worker.__call__',return_value={'status':'WAITING_MANUAL_SCOPE','write_authorized':False}):
            root=Path(d)
            w=UnifiedWorker(root)
            r=w(None,None,None,None,state)
            self.assertEqual(r['annual_schedule']['cycle_year'],2028)
            self.assertEqual(r['status'],'WAITING_MANUAL_SCOPE')
            (root/'fecha_anual.json').write_text('{}')
            self.assertEqual(w(None,None,None,None,state)['annual_schedule']['status'],'BLOCKED_DATE_POLICY')
    def test_foreign_chain(self):
        state=dict(status='KNOWN_STATE_READ_ONLY',local_enabled=True,write_authorized=False,checkpoint='h',career='x',date=20280621,count=10)
        with patch('fecha_anual.ancestors',return_value=[dict(career='other',date=20280621,count=10)]):
            self.assertEqual(assess_date(None,state,Path('absent'))['status'],'BLOCKED_DATE_POLICY')
