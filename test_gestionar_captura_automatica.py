import json
import unittest
from pathlib import Path
from unittest.mock import patch
import gestionar_captura_automatica as g
import actualizar_menu_beta as w
import preparar_menu_beta as stage
import test_actualizar_menu_beta as fixtures


class Capture(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.Upgrade('test_upgrade_restore')
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        f = self.fixture
        self.game = f.game
        self.saves = f.root / 'games'; self.saves.mkdir()
        (f.plugin / 'menu_config.json').write_text(json.dumps({'saves': str(self.saves)}))
        self.root = f.root / 'local' / 'observed'
        self.flag = self.root / g.FLAG
        w.upgrade(f.game, f.folder, f.closed)
        self.event_flag = f.plugin / 'wdp_observar_guardados.flag'
        self.event_flag.write_text('DIAGNOSTIC_ONLY:' + stage.sha(f.plugin / w.DLL))

    def manage(self, action='enable'):
        return g.manage(self.game, self.root, action, lambda: None)

    def test_enable_disable_idempotent_preserves_db(self):
        self.root.mkdir(parents=True)
        db = self.root / 'wdp_linaje_observado.sqlite3'; db.write_bytes(b'preserve')
        self.assertEqual(self.manage()['status'], 'AUTOMATIC_OBSERVATION_ENABLED')
        self.assertEqual(self.flag.read_bytes(), g.TOKEN)
        self.manage(); self.manage('disable'); self.manage('disable')
        self.assertFalse(self.flag.exists()); self.assertEqual(db.read_bytes(), b'preserve')

    def test_wrong_event_flag(self):
        self.event_flag.write_text('wrong')
        with self.assertRaises(ValueError): self.manage()
        self.assertFalse(self.flag.exists())

    def test_wrong_source(self):
        with patch.object(g.stage, 'sha', wraps=stage.sha) as sha:
            real = sha._mock_wraps
            sha.side_effect = lambda p: '0'*64 if p == stage.MENU / 'menu_bridge.py' else real(p)
            with self.assertRaises(ValueError): self.manage()
        self.assertFalse(self.flag.exists())

    def test_unknown_marker(self):
        self.root.mkdir(parents=True); self.flag.write_bytes(b'unknown')
        for action in ('enable','disable'):
            with self.assertRaises(ValueError): self.manage(action)
        self.assertEqual(self.flag.read_bytes(), b'unknown')

    def test_overlapping_root(self):
        with self.assertRaises(ValueError): g.manage(self.game, self.saves / 'observed', 'enable', lambda: None)
        self.assertFalse((self.saves / 'observed').exists())

    def test_game_running(self):
        def running(): raise ValueError('FM running')
        with self.assertRaises(ValueError): g.manage(self.game, self.root, 'enable', running)
        self.assertFalse(self.flag.exists())
