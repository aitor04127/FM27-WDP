import sqlite3, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import registro
from test_guardado_nuevo import PairEvidence
original_create=registro.create
original_cleanup=tempfile.TemporaryDirectory.cleanup
connections={}
def tracked_create(path):
    conn=original_create(path)
    connections[Path(path).parent.resolve()]=conn
    return conn
def checked_cleanup(self):
    conn=connections.get(Path(self.name).resolve())
    if conn is not None:
        try: conn.execute('SELECT 1')
        except sqlite3.ProgrammingError:
            print('PASS: SQLite cerrada antes de borrar directorio temporal',flush=True)
        else:
            raise AssertionError('SQLite sigue abierta al borrar directorio temporal')
    return original_cleanup(self)
with patch.object(registro,'create',tracked_create), patch.object(tempfile.TemporaryDirectory,'cleanup',checked_cleanup):
    result=unittest.TextTestRunner(verbosity=2).run(PairEvidence('test_integrated_registered_event_history_real_replay'))
    if not result.wasSuccessful(): raise SystemExit(1)
    assert connections, 'No se observo conexion'
