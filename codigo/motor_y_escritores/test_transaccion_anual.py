import copy
import tempfile
import sys
import unittest
from pathlib import Path
from transaccion_anual import (BUILD, MemoryBackend, RehearsalLedger, prepare,
                               rehearse, native_digest)
from registro_0980 import load_evidence

CAREER = 'fa9aeba8-7eac-5abc-adb3-7f614495edc7'
OTHER = '11111111-2222-4333-8444-555555555555'


def fixture(n=3, year=2028, career=CAREER, checkpoint='a'*64, day=20):
    date = year*10000+625
    state = dict(status='KNOWN_STATE_READ_ONLY', local_enabled=True, write_authorized=False,
                 career=career, checkpoint=checkpoint, date=date, count=n, loads=1)
    sched = dict(policy='ANNUAL_GAME_DATE', status='DATE_REACHED_READ_ONLY',
                 write_authorized=False, closure_required=False, career=career,
                 checkpoint=checkpoint, month=6, day=day, cycle_year=year,
                 game_date=f'{year}-06-25', first_registered_date='2026-07-13',
                 due_date=f'{year}-06-{day:02d}')
    rows = [dict(uid=i, dateOfBirth=dict(year=2000, month=1, day=1),
                 currentAbility=100, potentialAbility=150, name='Jugador '+str(i)) for i in range(1,n+1)]
    snap = dict(schema=1, build=BUILD, game_date=date, saves_loaded=1, players=rows)
    ts = [dict(uid=i, birth=20000101, ca=100, pa=150, new_ca=100, new_pa=151) for i in range(1,n+1)]
    return sched,state,snap,ts


class AnnualTransaction(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name)/'annual_rehearsal.sqlite3'
        self.ledger = RehearsalLedger(self.path)
    def tearDown(self):
        self.ledger.close(); self.tmp.cleanup()
    def run_fixture(self, f):
        return rehearse(self.ledger, *f, MemoryBackend(f[2]))
    def test_existing_registry_and_date_policy(self):
        # Import actual menu-side calendar and registry, not a synthetic schedule.
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'menu_0982'))
        try:
            from registro import create, new_career, register, set_enabled
            from fecha_anual import assess_date
            f=list(fixture());state=f[1]
            reg=create(Path(self.tmp.name)/'carreras.sqlite3')
            try:
                new_career(reg,'test',CAREER)
                root='f'*64
                register(reg,root,CAREER,None,20260713,BUILD,'root.fm','explicit_new_root','c'*64,3)
                register(reg,state['checkpoint'],CAREER,root,state['date'],BUILD,'other.fm','explicit_descendant','d'*64,3)
                set_enabled(reg,CAREER,True)
                f[0]=assess_date(reg,state,Path(self.tmp.name)/'fecha_anual.json')
                self.assertEqual(f[0]['cycle_year'],2028)
                self.assertEqual(self.run_fixture(f)['status'],'VERIFIED_SIMULATION_ONLY')
                self.assertEqual(reg.execute('SELECT count(*) FROM history').fetchone()[0],0)
            finally:reg.close()
        finally:sys.path.pop(0)
    def test_exact_native_manifest_shape_and_hash(self):
        p, ms, after = prepare(*fixture())
        self.assertEqual(len(ms),1)
        m=ms[0]; h=m.pop('plan_sha')
        self.assertEqual(h,native_digest(m))
        self.assertEqual(set(m), {'schema','scope','write_authorized','native_save_identity_verified',
            'season_closure_verified','build','date','loads','baseline','changes'})
        self.assertEqual(after[1]['currentAbility'],100)
        self.assertEqual(after[1]['potentialAbility'],151)
    def test_cycle_reopen_duplicate(self):
        self.assertEqual(self.run_fixture(fixture())['status'],'VERIFIED_SIMULATION_ONLY')
        self.ledger.close();self.ledger=RehearsalLedger(self.path)
        self.assertEqual(self.run_fixture(fixture())['status'],'BLOCKED_CYCLE_ALREADY_REHEARSED')
    def test_other_checkpoint_same_career(self):
        self.run_fixture(fixture())
        self.assertEqual(self.run_fixture(fixture(checkpoint='b'*64))['status'],'BLOCKED_CYCLE_ALREADY_REHEARSED')
    def test_date_config_change(self):
        self.run_fixture(fixture())
        self.assertEqual(self.run_fixture(fixture(day=24))['status'],'BLOCKED_CYCLE_ALREADY_REHEARSED')
    def test_prior_year_blocked(self):
        self.run_fixture(fixture())
        self.assertEqual(self.run_fixture(fixture(year=2027))['status'],'BLOCKED_CYCLE_ALREADY_REHEARSED')
    def test_next_year(self):
        self.run_fixture(fixture())
        self.assertEqual(self.run_fixture(fixture(year=2029))['status'],'VERIFIED_SIMULATION_ONLY')
    def test_other_career(self):
        self.run_fixture(fixture())
        self.assertEqual(self.run_fixture(fixture(career=OTHER))['status'],'VERIFIED_SIMULATION_ONLY')
    def test_multiple_batches(self):
        f=fixture(257); original=copy.deepcopy(f[2]); r=self.run_fixture(f)
        self.assertEqual((r['batches'],r['targets'],r['game_writes']),(2,257,0))
        self.assertEqual(f[2],original)
    def test_duplicate_between_batches(self):
        f=fixture(257);f[3][-1]=f[3][0]
        with self.assertRaises(ValueError):prepare(*f)
    def test_ca_change_rejected(self):
        f=fixture();f[3][0]['new_ca']=101
        with self.assertRaises(ValueError):prepare(*f)
    def test_native_delta_minus_six_rejected_not_clamped(self):
        f=fixture();f[3][0]['new_pa']=144
        with self.assertRaises(ValueError):prepare(*f)
    def test_stale_target_rejected(self):
        f=fixture();f[3][0]['birth']=20000102
        with self.assertRaises(ValueError):prepare(*f)
    def test_date_not_due(self):
        f=fixture();f[0]['status']='WAITING_FIRST_ANNUAL_DATE'
        with self.assertRaises(ValueError):prepare(*f)
    def test_foreign_checkpoint(self):
        f=fixture();f[0]['checkpoint']='b'*64
        with self.assertRaises(ValueError):prepare(*f)
    def test_reject_actual_db_path(self):
        with self.assertRaises(ValueError):RehearsalLedger(Path(self.tmp.name)/'carreras.sqlite3')
    def test_interruption_blocks_after_reopen(self):
        class Interrupted(MemoryBackend):
            def hold(self,m):
                super().hold(m)
                raise RuntimeError('interrupted')
        f=fixture()
        with self.assertRaises(RuntimeError):rehearse(self.ledger,*f,Interrupted(f[2]))
        self.ledger.close();self.ledger=RehearsalLedger(self.path)
        self.assertEqual(self.run_fixture(f)['status'],'BLOCKED_PENDING_REVIEW')
        self.assertEqual(self.run_fixture(fixture(year=2029))['status'],'BLOCKED_PENDING_REVIEW')
    def test_two_connections_reservation(self):
        f=fixture();p,_,_=prepare(*f)
        self.assertEqual(self.ledger.reserve(p),'RESERVED_SIMULATION_ONLY')
        b=RehearsalLedger(self.path)
        try:self.assertEqual(b.reserve(p),'BLOCKED_PENDING_REVIEW')
        finally:b.close()
    def test_unrelated_population_change(self):
        class Corrupt(MemoryBackend):
            def hold(self,m):
                super().hold(m);self.snapshot['players'][-1]['currentAbility']+=1
        f=fixture();f[3].pop()
        with self.assertRaises(ValueError):rehearse(self.ledger,*f,Corrupt(f[2]))
        self.assertEqual(self.run_fixture(f)['status'],'BLOCKED_PENDING_REVIEW')
    def test_session_change_before_write(self):
        f=fixture();b=MemoryBackend(f[2]);b.snapshot['saves_loaded']=2
        with self.assertRaises(ValueError):rehearse(self.ledger,*f,b)
        self.assertEqual(b.calls,0)
    def test_persistence_mismatch_never_commits(self):
        class NoPersist(MemoryBackend):
            def reload(self):
                result=copy.deepcopy(f[2]);result['saves_loaded']+=1;return result
        f=fixture()
        with self.assertRaises(ValueError):rehearse(self.ledger,*f,NoPersist(f[2]))
        self.assertEqual(self.run_fixture(f)['status'],'BLOCKED_PENDING_REVIEW')
    def test_reload_without_new_load_rejected(self):
        class NoLoad(MemoryBackend):
            def reload(self):return self.read()
        f=fixture()
        with self.assertRaises(ValueError):rehearse(self.ledger,*f,NoLoad(f[2]))
        self.assertEqual(self.run_fixture(f)['status'],'BLOCKED_PENDING_REVIEW')
    def test_historical_real_target_fixture_not_real_receipt(self):
        here=Path(__file__).parent/'evidencia'
        batch,_=load_evidence(here/'escritura.json',here/'recarga.json')
        ts=batch['targets']; f=list(fixture(len(ts)))
        f[2]['players']=[dict(uid=t['uid'],currentAbility=t['ca'],potentialAbility=t['pa'],
              dateOfBirth=dict(year=t['birth']//10000,month=t['birth']//100%100,day=t['birth']%100)) for t in ts]
        f[3]=ts
        r=self.run_fixture(f)
        self.assertEqual((r['targets'],r['receipt']['kind'],r['game_writes']),(184,'SIMULATED_READBACK_ONLY',0))
        self.assertFalse(r['write_authorized'])

if __name__=='__main__':unittest.main()
