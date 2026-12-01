import ast, json, sqlite3, tempfile, unittest, shutil
from pathlib import Path
from unittest.mock import patch
import coordinador_0981 as c
from registro_0980 import Ledger
class Tests(unittest.TestCase):
 def setUp(self):
    self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.db=self.root/'guard.sqlite3'
 def tearDown(self):self.tmp.cleanup()
 def run_guard(self,file=None):return c.assess(file,self.db)
 def test_exact_reports(self):
    r=self.run_guard();self.assertEqual(r['duplicate']['overlap'],184);self.assertEqual(r['alternate_checkpoint_overlap']['overlap'],184);self.assertEqual(r['record'],'RECORDED_VERIFIED_DISPOSABLE')
 def test_restart(self):
    self.run_guard();self.assertEqual(self.run_guard()['record'],'ALREADY_RECORDED')
 def test_no_production_flags(self):
    r=self.run_guard();self.assertFalse(r['writer_started']);self.assertFalse(r['compile_started']);self.assertFalse(r['permanent_write_authorized']);self.assertFalse(r['native_save_identity_verified']);self.assertFalse(r['season_closure_verified']);self.assertEqual(r['game_writes'],0)
 def test_closure(self):
    self.assertEqual(self.run_guard()['closure'],dict(official_verified=False,active_round_robin_and_table_targets=184,archive_unverified_targets=24))
 def test_unknown_file(self):
    p=self.root/'GIRONA_TEST_2028v086.fm';p.write_bytes(b'unknown');r=self.run_guard(p);self.assertEqual(r['file']['status'],'UNKNOWN_CHECKPOINT');self.assertFalse(r['writer_started'])
 def test_known_hash_not_native_identity(self):
    p=self.root/'renamed.fm';p.write_bytes(b'fixture')
    for h,status in c.KNOWN.items():
      with patch.object(c,'sha_file',return_value=h):
        r=self.run_guard(p);self.assertEqual(r['file']['status'],status);self.assertFalse(r['file']['loaded_identity_verified']);self.assertFalse(r['writer_started'])
 def test_no_file(self):self.assertEqual(self.run_guard()['file']['status'],'NO_FILE_SELECTED')
 def test_bad_evidence(self):
    e=self.root/'e';shutil.copytree(c.EVIDENCE_DIR,e);(e/'recarga.json').write_text('{}');
    with self.assertRaises(ValueError):c.assess(None,self.db,e)
    self.assertFalse(self.db.exists())
 def test_bad_preflight(self):
    e=self.root/'e';shutil.copytree(c.EVIDENCE_DIR,e);(e/'preflight.json').write_text('{}');
    with self.assertRaises(ValueError):c.assess(None,self.db,e)
 def test_corrupt_database(self):
    self.db.write_bytes(b'not a database')
    with self.assertRaises(sqlite3.DatabaseError):self.run_guard()
 def test_missing_locks(self):
    self.run_guard();l=Ledger(self.db);l.db.execute('delete from locks where uid=(select min(uid) from locks)');l.close()
    with self.assertRaises(ValueError):self.run_guard()
 def test_legacy_entry_point(self):
    p=c.ROOT/'lote_pa_0976.py';tree=ast.parse(p.read_text());main=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='main');self.assertEqual(len(main.body),2);self.assertEqual(main.body[0].module,'coordinador_0981');self.assertEqual(main.body[1].value.func.id,'stop_legacy_trial');self.assertNotIn('compile_trial(',ast.unparse(main));self.assertNotIn('subprocess',ast.unparse(main))
 def test_legacy_cmd(self):
    s=(c.ROOT/'PROBAR_LOTE_PA.cmd').read_text();self.assertIn('coordinador_0981.py',s);self.assertNotIn('lote_pa_0976.py',s);self.assertNotIn('cargo',s.lower())
if __name__=='__main__':unittest.main()
