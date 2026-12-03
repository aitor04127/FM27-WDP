import ast,tempfile,unittest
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
            self.assertTrue((payload/'engine'/'integrado_0969.py').is_file())
            self.assertTrue((payload/'menu'/'evidencia_0982'/'escritura.json').is_file())
            self.assertFalse(any(f.suffix in ('.fm','.sqlite3','.exe','.dll') for f in p.rglob('*') if f.is_file()))
            self.assertFalse(any(f.name.startswith('ensayar_pa') for f in p.rglob('*.py')))
            for f in p.rglob('*.py'):ast.parse(f.read_text(encoding='utf-8-sig'))
            with self.assertRaises(FileExistsError):w.stage_sources(p)
