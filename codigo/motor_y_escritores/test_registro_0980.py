import tempfile,unittest,sqlite3
from pathlib import Path
from registro_0980 import *
class Tests(unittest.TestCase):
 def setUp(self):
    self.tmp=tempfile.TemporaryDirectory();self.p=Path(self.tmp.name)/'test.sqlite3';self.l=Ledger(self.p)
    self.b=make_batch(SCOPE,2027,'a'*64,'b'*64,[dict(uid=1,birth=20000101,ca=100,pa=110,new_ca=100,new_pa=111),dict(uid=2,birth=20010101,ca=101,pa=120,new_ca=101,new_pa=119)])
 def tearDown(self):self.l.close();self.tmp.cleanup()
 def test_pending_reopen(self):
    self.assertEqual(self.l.reserve(self.b)['status'],'RESERVED_SIMULATION_ONLY');self.l.close();self.l=Ledger(self.p);self.assertEqual(self.l.reserve(self.b)['status'],'BLOCKED_PENDING_REVIEW')
 def test_checkpoint_change(self):
    self.l.reserve(self.b);r=self.l.reserve(dict(self.b,checkpoint='c'*64));self.assertEqual((r['status'],r['overlap']),('BLOCKED_OVERLAPPING_BATCH',2))
 def test_partial_conflict_atomic(self):
    self.l.reserve(self.b);t=[self.b['targets'][0],dict(self.b['targets'][1],uid=3)];r=self.l.reserve(dict(self.b,targets=t));self.assertEqual(r['overlap'],1);self.assertEqual(self.l.db.execute('select count(*) from locks').fetchone()[0],2)
 def test_birth_conflict(self):
    self.l.reserve(self.b);r=self.l.reserve(dict(self.b,targets=[dict(self.b['targets'][0],birth=20000102)]));self.assertEqual(r['overlap'],1)
 def test_no_production_scope(self):
    with self.assertRaises(ValueError):self.l.reserve(dict(self.b,scope='real'))
 def test_no_other_season(self):
    with self.assertRaises(ValueError):self.l.reserve(dict(self.b,season=2028))
 def test_ca_change(self):
    with self.assertRaises(ValueError):self.l.reserve(dict(self.b,targets=[dict(self.b['targets'][0],new_ca=101)]))
 def test_duplicate_uid(self):
    with self.assertRaises(ValueError):self.l.reserve(dict(self.b,targets=[self.b['targets'][0]]*2))
 def test_missing_lock(self):
    self.l.reserve(self.b);self.l.db.execute('delete from locks where uid=1');
    with self.assertRaises(ValueError):self.l.reserve(self.b)
 def test_flags(self):
    self.assertFalse(self.l.reserve(self.b)['permanent_write_authorized'])
 def test_fake_receipt(self):
    p=Path(self.tmp.name)/'fake.json';p.write_text('{}');
    with self.assertRaises(ValueError):self.l.record_verified(p,p)
 def test_second_connection(self):
    l2=Ledger(self.p)
    try:self.l.reserve(self.b);self.assertEqual(l2.reserve(self.b)['status'],'BLOCKED_PENDING_REVIEW')
    finally:l2.close()
if __name__=='__main__':unittest.main()
