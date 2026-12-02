import copy
import hashlib
import tempfile
import unittest
from pathlib import Path
from test_registro_diario_nativo import data
from recuperacion_anual import assess, inspect, read_journal, FLAGS
from registro_copia_anual import CopyCycleLedger
import sqlite3

class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.p,self.r,self.j=data()
        self.s=dict(schema=1,build=self.p['build'],game_date=self.p['date'],saves_loaded=self.p['loads'],players=copy.deepcopy(self.p['baseline']))
    def check(self,status,rows=None,state='RESERVED',stored=None):
        result=assess(self.p,self.r,self.j if rows is None else rows,self.s,reservation_state=state,stored_journal=stored)
        self.assertEqual(result['status'],status,result)
        for k,v in FLAGS.items():self.assertEqual(result[k],v)
        return result
    def change(self,*indices):
        for i in indices:self.s['players'][i]['potentialAbility']=151
    def test_no_intent_baseline(self):self.check('OBSERVED_BASELINE_BLOCKED',[])
    def test_partial(self):
        self.change(0);r=self.check('OBSERVED_PARTIAL_PA_BLOCKED',self.j[:2]);self.assertEqual((r['targets_old'],r['targets_new']),(2,1))
    def test_all_intents_no_terminal(self):
        self.change(0,1,2);self.check('OBSERVED_ALL_TARGET_PA_BLOCKED',self.j[:-1])
    def test_held(self):
        self.change(0,1,2);self.check('OBSERVED_ALL_TARGET_PA_BLOCKED',state='HELD_PENDING_PERSISTENCE',stored=self.j)
    def test_held_contradiction(self):self.check('BLOCKED_INCONSISTENT_RECOVERY_EVIDENCE')
    def test_unlogged_change(self):
        self.change(1);self.check('BLOCKED_INCONSISTENT_RECOVERY_EVIDENCE',self.j[:2])
    def test_unexpected_pa(self):
        self.s['players'][0]['potentialAbility']=155;self.check('BLOCKED_INCONSISTENT_RECOVERY_EVIDENCE',self.j[:2])
    def test_changed_ca(self):
        self.s['players'][0]['currentAbility']=101;self.check('BLOCKED_INCONSISTENT_RECOVERY_EVIDENCE',[])
    def test_changed_birth(self):
        self.s['players'][0]['dateOfBirth']['day']=2;self.check('BLOCKED_INCONSISTENT_RECOVERY_EVIDENCE',[])
    def test_changed_load(self):
        self.s['saves_loaded']+=1;self.check('BLOCKED_INCONSISTENT_RECOVERY_EVIDENCE',[])
    def test_changed_date(self):
        self.s['game_date']+=1;self.check('BLOCKED_INCONSISTENT_RECOVERY_EVIDENCE',[])
    def test_missing_player(self):
        self.s['players'].pop();self.check('BLOCKED_INCONSISTENT_RECOVERY_EVIDENCE',[])
    def test_duplicate_player(self):
        self.s['players'].append(self.s['players'][0]);self.check('BLOCKED_INCONSISTENT_RECOVERY_EVIDENCE',[])
    def test_foreign_journal(self):
        self.j[0]['career']='other';self.check('BLOCKED_INCONSISTENT_RECOVERY_EVIDENCE')
    def test_stored_journal_mismatch(self):
        self.change(0,1,2);self.check('BLOCKED_INCONSISTENT_RECOVERY_EVIDENCE',state='HELD_PENDING_PERSISTENCE',stored=self.j[:-1])
    def test_restored(self):
        rows=self.j[:2]+[dict(status='ANNUAL_RESTORED_VERIFIED',plan_sha=self.p['plan_sha'],attempted=1,applied=False,error='test')]
        self.check('OBSERVED_BASELINE_BLOCKED',rows,'RESTORED_BLOCKED',rows)
        self.change(0);self.check('BLOCKED_INCONSISTENT_RECOVERY_EVIDENCE',rows,'RESTORED_BLOCKED',rows)
    def test_recovery_required(self):
        rows=self.j[:3]+[dict(status='ANNUAL_RECOVERY_REQUIRED',plan_sha=self.p['plan_sha'],attempted=2,applied=False,error='test')]
        self.change(1);self.check('OBSERVED_PARTIAL_PA_BLOCKED',rows,'RECOVERY_REQUIRED',rows)
    def test_readonly_reservation(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'registered_copy_cycles.sqlite3';l=CopyCycleLedger(path);reg=sqlite3.connect(':memory:')
            reg.executescript('CREATE TABLE career(id,enabled); CREATE TABLE checkpoint(sha,career,parent,date,build,count);')
            reg.execute('INSERT INTO career VALUES(?,1)',(self.p['career'],))
            reg.execute('INSERT INTO checkpoint VALUES(?,?,NULL,?,?,?)',(self.p['checkpoint'],self.p['career'],self.p['date'],self.p['build'],3))
            self.assertEqual(l.reserve(self.p,self.r,reg)['status'],'RESERVED_STAGING_ONLY');l.close();reg.close()
            before=hashlib.sha256(path.read_bytes()).hexdigest()
            self.assertEqual(inspect(path,self.p['plan_sha'],[],self.s)['status'],'OBSERVED_BASELINE_BLOCKED')
            self.assertEqual(inspect(path,'b'*64,[],self.s)['status'],'BLOCKED_RECOVERY_LEDGER_ERROR')
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),before)
    def test_missing_database_not_created(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'registered_copy_cycles.sqlite3';self.assertEqual(inspect(p,self.p['plan_sha'],[],self.s)['status'],'BLOCKED_RECOVERY_LEDGER_ERROR');self.assertFalse(p.exists())
    def test_torn_journal(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'native.jsonl';p.write_bytes(b'{"status":"INTENT"}')
            with self.assertRaises(ValueError):read_journal(p)

if __name__=='__main__':unittest.main()
