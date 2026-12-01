import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import instalar_menu_beta as w
import preparar_menu_beta as stage

class Installer(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.game=self.root/'game';self.folder=self.root/'stage'
        self.plugin=self.game/'BepInEx/plugins/FM27WDPMenu';self.plugin.mkdir(parents=True)
        for n,data in {w.DLL:b'original DLL','version.txt':b'0.9.49\n','menu_config.json':b'{}','carreras.sqlite3':b'preserve DB','menu_bridge.py':b'old bridge'}.items(): (self.plugin/n).write_bytes(data)
        self.save=self.root/'games/a.fm';self.save.parent.mkdir();self.save.write_bytes(b'original save')
        stage.stage_sources(self.folder);(self.folder/w.DLL).write_bytes(b'candidate DLL');(self.folder/'build.log').write_text('build fixture')
        self.manifest=dict(status='MENU_CANDIDATE_STAGED_NOT_INSTALLED',files={p.relative_to(self.folder).as_posix():stage.sha(p) for p in self.folder.rglob('*') if p.is_file()},game_writes=0,write_authorized=False,installation_performed=False)
        self.write_manifest();self.closed=lambda:None
    def write_manifest(self): (self.folder/'manifest.json').write_text(json.dumps(self.manifest))
    def verify_original_data(self):
        self.assertEqual((self.plugin/'carreras.sqlite3').read_bytes(),b'preserve DB')
        self.assertEqual((self.plugin/'menu_bridge.py').read_bytes(),b'old bridge')
        self.assertEqual((self.plugin/'menu_config.json').read_bytes(),b'{}')
        self.assertEqual(self.save.read_bytes(),b'original save')
    def test_install_restore_and_no_duplicate(self):
        r=w.install(self.game,self.folder,self.closed);self.assertEqual(r['status'],'MENU_CANDIDATE_INSTALLED_READ_ONLY')
        self.assertEqual((self.plugin/w.DLL).read_bytes(),b'candidate DLL');self.verify_original_data()
        with self.assertRaises(ValueError):w.install(self.game,self.folder,self.closed)
        self.assertEqual(w.restore(self.game,self.closed)['status'],'MENU_ORIGINAL_RESTORED')
        self.assertEqual((self.plugin/w.DLL).read_bytes(),b'original DLL');self.verify_original_data()
        w.restore(self.game,self.closed)
    def test_corrupt_payload(self):
        (self.folder/w.PAYLOAD/'menu/menu_bridge.py').write_text('modified')
        with self.assertRaises(ValueError):w.install(self.game,self.folder,self.closed)
        self.assertEqual((self.plugin/w.DLL).read_bytes(),b'original DLL')
    def test_modified_source_rehashed(self):
        n=w.PAYLOAD+'/menu/menu_bridge.py';(self.folder/n).write_text('modified');self.manifest['files'][n]=stage.sha(self.folder/n);self.write_manifest()
        with self.assertRaises(ValueError):w.install(self.game,self.folder,self.closed)
    def test_extra_executable(self):
        (self.folder/'writer.exe').write_bytes(b'writer')
        with self.assertRaises(ValueError):w.install(self.game,self.folder,self.closed)
    def test_path_traversal(self):
        self.manifest['files']['../outside']= 'bad';self.write_manifest()
        with self.assertRaises(ValueError):w.install(self.game,self.folder,self.closed)
    def test_link(self):
        p=self.folder/'build.log';p.unlink();p.symlink_to(self.save)
        with self.assertRaises(ValueError):w.install(self.game,self.folder,self.closed)
    def test_fm_opens_before_switch(self):
        calls=[]
        def closed():
            calls.append(1)
            if len(calls)==3:raise ValueError('FM running')
        with self.assertRaises(ValueError):w.install(self.game,self.folder,closed)
        self.assertEqual((self.plugin/w.DLL).read_bytes(),b'original DLL');self.verify_original_data()
        w.restore(self.game,self.closed)
    def test_atomic_switch_failure(self):
        with patch.object(w,'atomic_copy',side_effect=OSError('denied')):
            with self.assertRaises(OSError):w.install(self.game,self.folder,self.closed)
        self.assertEqual((self.plugin/w.DLL).read_bytes(),b'original DLL');w.restore(self.game,self.closed);self.verify_original_data()
    def test_restore_refuses_unknown_dll(self):
        w.install(self.game,self.folder,self.closed);(self.plugin/w.DLL).write_bytes(b'other DLL')
        with self.assertRaises(ValueError):w.restore(self.game,self.closed)
        self.assertEqual((self.plugin/w.DLL).read_bytes(),b'other DLL')
    def test_restore_refuses_corrupt_backup(self):
        w.install(self.game,self.folder,self.closed);_,backup=w.locations(self.game);(backup/w.DLL).write_bytes(b'bad backup')
        with self.assertRaises(ValueError):w.restore(self.game,self.closed)
        self.assertEqual((self.plugin/w.DLL).read_bytes(),b'candidate DLL')
    def test_existing_payload_blocks(self):
        (self.plugin/w.PAYLOAD).mkdir()
        with self.assertRaises(ValueError):w.install(self.game,self.folder,self.closed)
        self.assertEqual((self.plugin/w.DLL).read_bytes(),b'original DLL')
