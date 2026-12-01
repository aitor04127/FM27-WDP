import json, tempfile, subprocess, unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from wdp_read_guard_0978 import BoundedDisk,Trace,traced_gate
import instalar_0978 as installer

class ReaderTests(unittest.TestCase):
 def test_valid_header(self):
  log=[]
  def run(args,**kw):
   self.assertEqual(args[2:4],['--child','header']);self.assertLessEqual(kw['timeout'],30);Path(args[-1]).write_text('20280621');return SimpleNamespace(returncode=0)
  self.assertEqual(BoundedDisk(lambda s,**v:log.append(s),runner=run).header('test.fm'),20280621)
  self.assertEqual(log,['disk_header_start','disk_header_ok'])
 def test_valid_decode(self):
  def run(args,**kw):
   Path(args[-1]).write_text('{"rows":[]}');return SimpleNamespace(returncode=0)
  self.assertEqual(BoundedDisk(lambda *a,**k:None,runner=run).decode('test.fm'),{'rows':[]})
 def test_timeout_is_uncertain_not_success(self):
  log=[]
  def run(args,**kw):raise subprocess.TimeoutExpired(args,kw['timeout'])
  with self.assertRaises(TimeoutError):BoundedDisk(lambda s,**v:log.append(s),runner=run).decode('test.fm')
  self.assertEqual(log[-1],'disk_decode_timeout')
 def test_budget(self):
  t=[0];d=BoundedDisk(lambda *a,**k:None,budget=2,clock=lambda:t[0],runner=lambda *a,**k:self.fail('Unexpected process'))
  t[0]=3
  with self.assertRaises(TimeoutError):d.header('test.fm')
 def test_bad_output(self):
  def run(args,**kw):Path(args[-1]).write_text('[]');return SimpleNamespace(returncode=0)
  with self.assertRaises(ValueError):BoundedDisk(lambda *a,**k:None,runner=run).header('test.fm')
 def test_trace(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'trace.log';Trace(p)('example',file='a.fm');self.assertEqual(json.loads(p.read_text())['stage'],'example')
 def test_gate_preserves_block(self):
  log=[]
  with patch('identificar_guardado.make_guard',return_value=lambda r,s:{'status':'UNRESOLVED_FILES','uncertain':[{'error':'timeout'}]}):
   result=traced_gate(lambda s,**v:log.append((s,v)))(None,None)(None,None)
  self.assertEqual(result['status'],'UNRESOLVED_FILES');self.assertEqual(log[-1][1]['uncertain'],[{'error':'timeout'}])
class InstallerTests(unittest.TestCase):
 def test_install_restore_and_no_database_change(self):
  with tempfile.TemporaryDirectory() as d:
   game=Path(d);f=game/'BepInEx'/'plugins'/'FM27WDPMenu';f.mkdir(parents=True);(game/'fm.exe').touch()
   for name,value in [('menu_bridge.py','original'),('wdp_menu_adapter.py','adapter'),('identificar_guardado.py','identity'),('carreras.sqlite3','db')]: (f/name).write_text(value)
   with patch.multiple(installer,ORIGINAL=installer.sha(f/'menu_bridge.py'),ADAPTER=installer.sha(f/'wdp_menu_adapter.py'),IDENTITY=installer.sha(f/'identificar_guardado.py')):
    installer.install(game);installer.install(game);installer.install(game,True);installer.install(game)
    self.assertEqual((f/'carreras.sqlite3').read_text(),'db')
    self.assertEqual((game/'BepInEx'/'WDP-backups'/'bridge-0978-original.py').read_text(),'original')
 def test_refuses_unrecognized_source(self):
  with tempfile.TemporaryDirectory() as d:
   game=Path(d);f=game/'BepInEx'/'plugins'/'FM27WDPMenu';f.mkdir(parents=True);(game/'fm.exe').touch()
   for n in ('menu_bridge.py','wdp_menu_adapter.py','identificar_guardado.py'):(f/n).write_text('unknown')
   with self.assertRaises(ValueError):installer.install(game)
   self.assertEqual((f/'menu_bridge.py').read_text(),'unknown')
if __name__=='__main__':unittest.main()
