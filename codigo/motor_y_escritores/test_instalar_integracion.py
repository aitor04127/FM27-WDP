import tempfile,unittest,json,hashlib
from pathlib import Path
from unittest.mock import patch
import instalar_integracion as i
class Installer(unittest.TestCase):
    def setup_fake(self,root):
        game=root/'game';f=game/'BepInEx'/'plugins'/'FM27WDPMenu';f.mkdir(parents=True)
        (game/'fm.exe').touch();(f/'FM27WDPMenu.dll').write_bytes(b'dll');(f/'version.txt').write_text('0.9.49\n');(f/'menu_bridge.py').write_bytes(b'old bridge');(f/'carreras.sqlite3').write_bytes(b'registry');(f/'fmlibre-probe.exe').write_bytes(b'reader');(root/'python.exe').touch();(f/'menu_config.json').write_text(json.dumps({'python':str(root/'python.exe')}))
        for line in (i.ROOT/'MOTOR_SHA256.txt').read_text().splitlines():
            _,n=line.split();(f/n).write_bytes((i.ROOT/n).read_bytes())
        return game,f
    def test_install_restore_and_preservation(self):
        with tempfile.TemporaryDirectory() as d:
            game,f=self.setup_fake(Path(d))
            with patch.object(i,'STABLE',hashlib.sha256(b'old bridge').hexdigest()),patch.object(i.subprocess,'run'):
                i.install(game);self.assertEqual((f/'menu_bridge.py').read_bytes(),(i.ROOT/'menu_patch'/'menu_bridge.py').read_bytes());self.assertTrue((f/'wdp0969_engine'/'integrado_0969.py').exists())
                self.assertEqual((f/'carreras.sqlite3').read_bytes(),b'registry');self.assertEqual((f/'FM27WDPMenu.dll').read_bytes(),b'dll');self.assertEqual((f/'fmlibre-probe.exe').read_bytes(),b'reader')
                with self.assertRaises(ValueError):i.install(game)
                i.restore(game);self.assertEqual((f/'menu_bridge.py').read_bytes(),b'old bridge')
    def test_wrong_version_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            game,f=self.setup_fake(Path(d))
            with self.assertRaises(ValueError):i.install(game)
            self.assertEqual((f/'menu_bridge.py').read_bytes(),b'old bridge')
