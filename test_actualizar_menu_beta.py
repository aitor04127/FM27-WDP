import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import actualizar_menu_beta as w
import instalar_menu_beta as old
import preparar_menu_beta as stage

class Upgrade(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.game=self.root/'game';self.plugin=self.game/'BepInEx/plugins/FM27WDPMenu';self.plugin.mkdir(parents=True)
        self.protected={self.plugin/'version.txt':b'0.9.49\n',self.plugin/'menu_config.json':b'{}',self.plugin/'carreras.sqlite3':b'local DB',self.plugin/'menu_bridge.py':b'old bridge',self.root/'original.fm':b'original save'}
        for p,b in self.protected.items():p.write_bytes(b)
        (self.plugin/w.DLL).write_bytes(b'original DLL');self.closed=lambda:None
        self.initial=self.make('initial',b'candidate 1',native=False);old.install(self.game,self.initial,self.closed)
        self.folder=self.make('new',b'candidate 2');self.payload=self.plugin/w.PAYLOAD
    def make(self,name,dll,native=True):
        folder=self.root/name;payload=stage.stage_sources(folder)
        (folder/w.DLL).write_bytes(dll);(folder/'build.log').write_text('build fixture')
        if native:
            n=payload/'native';n.mkdir();exe=n/'wdp-annual-preflight-readonly.exe';exe.write_bytes(b'native simulated '+dll)
            (n/'readonly_manifest.json').write_text(json.dumps(dict(schema=1,scope='READ_ONLY_NO_TRIAL_FEATURES',sha256=stage.sha(exe))))
        self.manifest(folder);return folder
    def manifest(self,folder):
        files={p.relative_to(folder).as_posix():stage.sha(p) for p in folder.rglob('*') if p.is_file() and p.name!='manifest.json'}
        (folder/'manifest.json').write_text(json.dumps(dict(status='MENU_CANDIDATE_STAGED_NOT_INSTALLED',files=files,game_writes=0,write_authorized=False,installation_performed=False)))
    def protected_ok(self):
        for p,b in self.protected.items():self.assertEqual(p.read_bytes(),b)
    def test_upgrade_restore(self):
        r=w.upgrade(self.game,self.folder,self.closed);self.assertEqual(r['status'],'MENU_UPGRADE_INSTALLED_READ_ONLY');self.assertTrue(r['native_preflight_installed']);self.assertEqual((self.plugin/w.DLL).read_bytes(),b'candidate 2');self.assertTrue((self.payload/'native/readonly_manifest.json').is_file());self.protected_ok()
        self.assertEqual(w.restore_latest(self.game,self.closed)['status'],'MENU_UPGRADE_RESTORED');self.assertEqual((self.plugin/w.DLL).read_bytes(),b'candidate 1');self.assertFalse((self.payload/'native').exists());self.protected_ok()
    def test_sequential_upgrades(self):
        w.upgrade(self.game,self.folder,self.closed);third=self.make('third',b'candidate 3');w.upgrade(self.game,third,self.closed)
        w.restore_latest(self.game,self.closed);self.assertEqual((self.plugin/w.DLL).read_bytes(),b'candidate 2');w.restore_latest(self.game,self.closed);self.assertEqual((self.plugin/w.DLL).read_bytes(),b'candidate 1');self.protected_ok()
    def test_duplicate(self):
        w.upgrade(self.game,self.folder,self.closed)
        with self.assertRaises(ValueError):w.upgrade(self.game,self.folder,self.closed)
    def test_old_pycache_preserved_on_restore(self):
        p=self.payload/'menu/__pycache__';p.mkdir();(p/'a.pyc').write_bytes(b'cache')
        w.upgrade(self.game,self.folder,self.closed);w.restore_latest(self.game,self.closed);self.assertEqual((p/'a.pyc').read_bytes(),b'cache')
    def test_old_changed(self):
        (self.payload/'menu/menu_bridge.py').write_text('altered')
        with self.assertRaises(ValueError):w.upgrade(self.game,self.folder,self.closed)
        self.assertEqual((self.plugin/w.DLL).read_bytes(),b'candidate 1')
    def test_bad_native_manifest(self):
        (self.folder/w.PAYLOAD/'native/readonly_manifest.json').write_text('{"scope":"WRITER"}');self.manifest(self.folder)
        with self.assertRaises(ValueError):w.upgrade(self.game,self.folder,self.closed)
    def test_extra_writer_rejected_even_rehashed(self):
        (self.folder/w.PAYLOAD/'native/writer.exe').write_bytes(b'writer');self.manifest(self.folder)
        with self.assertRaises(ValueError):w.upgrade(self.game,self.folder,self.closed)
    def test_rename_failure_rollback(self):
        real=w.os.rename
        def fail(src,dst):
            if Path(src).name=='new_payload':raise OSError('denied')
            return real(src,dst)
        with patch.object(w.os,'rename',side_effect=fail):
            with self.assertRaises(OSError):w.upgrade(self.game,self.folder,self.closed)
        self.assertTrue(self.payload.is_dir());self.assertEqual((self.plugin/w.DLL).read_bytes(),b'candidate 1');self.protected_ok();w.active_candidate(self.game)
    def test_dll_failure_rollback(self):
        with patch.object(old,'atomic_copy',side_effect=OSError('denied')):
            with self.assertRaises(OSError):w.upgrade(self.game,self.folder,self.closed)
        self.assertEqual((self.plugin/w.DLL).read_bytes(),b'candidate 1');self.assertFalse((self.payload/'native').exists());w.active_candidate(self.game);self.protected_ok()
    def test_interrupted_after_rename_recover(self):
        calls=[]
        def closed():
            calls.append(1)
            if len(calls)>=3:raise ValueError('FM running')
        with self.assertRaises(ValueError):w.upgrade(self.game,self.folder,closed)
        self.assertFalse(self.payload.exists())
        with self.assertRaises(ValueError):w.upgrade(self.game,self.folder,self.closed)
        w.restore_latest(self.game,self.closed);self.assertTrue(self.payload.is_dir());self.protected_ok()
    def test_restore_refuses_tampered_backup(self):
        r=w.upgrade(self.game,self.folder,self.closed);(Path(r['backup'])/'previous.dll').write_bytes(b'altered')
        with self.assertRaises(ValueError):w.restore_latest(self.game,self.closed)
        self.assertEqual((self.plugin/w.DLL).read_bytes(),b'candidate 2')
    def test_restore_refuses_unknown_active_files(self):
        w.upgrade(self.game,self.folder,self.closed);(self.payload/'native/writer.exe').write_bytes(b'unknown')
        with self.assertRaises(ValueError):w.restore_latest(self.game,self.closed)
        self.assertEqual((self.plugin/w.DLL).read_bytes(),b'candidate 2')
    def test_concurrent_upgrade_lock(self):
        with w.exclusive_operation(self.game):
            with self.assertRaises(OSError):w.upgrade(self.game,self.folder,self.closed)
        w.upgrade(self.game,self.folder,self.closed)
        self.protected_ok()
    def test_same_dll_different_payload(self):
        # C# need not change when only the native reader or Python payload changes.
        f=self.make('same',b'candidate 1');w.upgrade(self.game,f,self.closed);self.assertTrue((self.payload/'native').exists());w.restore_latest(self.game,self.closed);self.assertFalse((self.payload/'native').exists())
if __name__=='__main__':unittest.main()
