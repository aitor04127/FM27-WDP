import ast,tempfile,unittest,subprocess,sys,os
from pathlib import Path
import preparar_menu_beta as w
class Staging(unittest.TestCase):
    def test_isolated_payload(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'stage';payload=w.stage_sources(p)
            self.assertTrue((payload/'menu'/'menu_bridge.py').is_file())
            self.assertTrue((payload/'menu'/'identidad_carrera.py').is_file())
            self.assertTrue((payload/'menu'/'eventos_guardado.py').is_file())
            self.assertTrue((payload/'menu'/'diagnostico_sesion.py').is_file())
            self.assertTrue((payload/'menu'/'registro_observado.py').is_file())
            for name in w.RESIDENT_ROOT_FILES:
                self.assertEqual((payload/'menu'/(name+'.py')).read_bytes(),(w.ROOT/(name+'.py')).read_bytes())
            self.assertTrue((payload/'engine'/'integrado_0969.py').is_file())
            self.assertTrue((payload/'menu'/'evidencia_0982'/'escritura.json').is_file())
            self.assertFalse(any(f.suffix in ('.fm','.sqlite3','.exe','.dll') for f in p.rglob('*') if f.is_file()))
            self.assertFalse(any(f.name.startswith('ensayar_pa') for f in p.rglob('*.py')))
            for f in p.rglob('*.py'):ast.parse(f.read_text(encoding='utf-8-sig'))
            env=dict(os.environ,PYTHONPATH=str(payload/'menu'))
            subprocess.run([sys.executable,'-B','-c','import auditar_identidad_local; assert callable(auditar_identidad_local.observe_resident)'],cwd=payload/'menu',env=env,check=True,capture_output=True)
            with self.assertRaises(FileExistsError):w.stage_sources(p)
