import copy
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from contrato_nativo_anual import compact_plan
from test_transaccion_anual import fixture
from transaccion_anual import native_digest
from registro_diario_nativo import NativeStagingLedger, checked_plan, classify_journal


def data(n=3,year=2031):
    p=compact_plan(*fixture(n=n,year=year))
    r=dict(status='ANNUAL_LIVE_PREFLIGHT_MATCH',plan_sha=p['plan_sha'],players=len(p['baseline']),targets=n,batches=(n+255)//256,writes=0,native_save_identity_verified=False,write_authorized=False,permanent_write_authorized=False)
    start=dict(status='ANNUAL_INTENT_START',plan_sha=p['plan_sha'],career=p['career'],cycle_year=p['cycle_year'],checkpoint=p['checkpoint'],targets=n,expected_sha=p['expected_sha'],applied=False)
    intents=[dict(status='INTENT',uid=t['uid'],field='pa',old=t['pa'],new=t['new_pa']) for t in p['changes']]
    end=dict(status='ANNUAL_HELD_NOT_PERSISTED',plan_sha=p['plan_sha'],targets=n,expected_sha=p['expected_sha'],applied=False)
    return p,r,[start,*intents,end]

class StagingTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/'native_annual_staging.sqlite3';self.l=NativeStagingLedger(self.path)
    def tearDown(self):self.l.close();self.tmp.cleanup()
    def test_held_is_not_applied_and_survives_reopen(self):
        p,r,j=data(257);self.assertEqual(self.l.reserve(p,r)['status'],'RESERVED_STAGING_ONLY');result=self.l.record_journal(p,j);self.assertEqual(result['status'],'HELD_PENDING_PERSISTENCE');self.assertFalse(result['applied']);self.l.close();self.l=NativeStagingLedger(self.path);self.assertEqual(self.l.reserve(p,r)['status'],'BLOCKED_EXISTING_UNRESOLVED_TRANSACTION');self.assertEqual(self.l.record_journal(p,j),result)
    def test_pending_blocks_next_cycle(self):
        p,r,_=data();self.l.reserve(p,r);p2,r2,_=data(year=2032);self.assertEqual(self.l.reserve(p2,r2)['status'],'BLOCKED_EXISTING_UNRESOLVED_TRANSACTION')
    def test_reject_foreign_receipt(self):
        p,r,_=data();r['plan_sha']='a'*64
        with self.assertRaises(ValueError):self.l.reserve(p,r)
        self.assertEqual(self.l.db.execute('SELECT count(*) FROM native_annual_staging').fetchone()[0],0)
    def test_offline_preflight_rejected(self):
        p,r,_=data();r['status']='ANNUAL_CONTRACT_VALIDATED_OFFLINE'
        with self.assertRaises(ValueError):self.l.reserve(p,r)
    def test_reject_ca_even_resigned(self):
        p,r,_=data();p['changes'][0]['new_ca']=101;p.pop('plan_sha');p['plan_sha']=native_digest(p);r['plan_sha']=p['plan_sha']
        with self.assertRaises(ValueError):self.l.reserve(p,r)
    def test_reject_partial_held(self):
        p,r,j=data();self.l.reserve(p,r)
        with self.assertRaises(ValueError):self.l.record_journal(p,[j[0],j[1],j[-1]])
        self.assertEqual(self.l.db.execute('SELECT state FROM native_annual_staging').fetchone()[0],'RESERVED')
    def test_truncated_journal_blocks(self):
        p,r,j=data();self.l.reserve(p,r);self.assertEqual(self.l.record_journal(p,j[:2])['status'],'RECOVERY_REQUIRED')
    def test_verified_restore_needs_review(self):
        p,r,j=data();self.l.reserve(p,r);terminal=dict(status='ANNUAL_RESTORED_VERIFIED',plan_sha=p['plan_sha'],attempted=1,applied=False,error='test');self.assertEqual(self.l.record_journal(p,[*j[:2],terminal])['status'],'RESTORED_BLOCKED');self.assertEqual(self.l.reserve(p,r)['status'],'BLOCKED_EXISTING_UNRESOLVED_TRANSACTION')
    def test_reject_wrong_intent(self):
        p,r,j=data();self.l.reserve(p,r);j[1]['field']='ca'
        with self.assertRaises(ValueError):self.l.record_journal(p,j)
    def test_reject_fake_applied(self):
        p,r,j=data();self.l.reserve(p,r);j[-1]['applied']=True
        with self.assertRaises(ValueError):self.l.record_journal(p,j)
    def test_reject_missing_reservation(self):
        p,r,j=data()
        with self.assertRaises(ValueError):self.l.record_journal(p,j)
    def test_reject_changed_terminal(self):
        p,r,j=data();self.l.reserve(p,r);self.l.record_journal(p,j)
        with self.assertRaises(ValueError):self.l.record_journal(p,j[:2])
    def test_reject_foreign_database(self):
        p=Path(self.tmp.name)/'native_annual_staging_other.sqlite3';c=sqlite3.connect(p);c.execute('CREATE TABLE unrelated(a)');c.close()
        with self.assertRaises(ValueError):NativeStagingLedger(p)

if __name__=='__main__':unittest.main()
