import copy,json,tempfile,unittest
from unittest.mock import patch
from pathlib import Path
from captura_save_temprana import capture_once,target_receipts,DIRECTORY
from eventos_guardado import latest_run, candidate_hint
from registro import sha_file
from identidad_carrera import FLAGS

ROOT=Path(__file__).resolve().parents[2]
FIX=ROOT/'evidencia/nombre_nuevo_real_20261202/eventos.jsonl'
REPORT=ROOT/'evidencia/save_temprano_20261203/windows_prueba_limpia.json'

class EarlySave(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.local=self.root/'local';self.games=self.root/'games';self.games.mkdir()
        self.trace=self.root/'events.jsonl';self.name='WDP_PRUEBA_NOMBRE_NUEVO_01.fm'
        self.save=self.games/self.name;self.save.write_bytes(b'disposable test save')
        self.rows=latest_run([json.loads(l) for l in FIX.read_text(encoding='utf-8-sig').splitlines()])[:6]
        self.t=self.rows[-1]['utc']//1000+1
        self.ch=dict(schema=1,pid=self.rows[0]['pid'],loads=1,nonce='a'*32,utc=self.t,observer_cursor=dict(run=self.rows[0]['run'],seq=6))
        self.enabled=True;self.write_rows()
    def write_rows(self): self.trace.write_text('\n'.join(map(json.dumps,self.rows))+'\n')
    def capture(self,**kw): return capture_once(self.local,self.games,self.trace,lambda:copy.deepcopy(self.ch),lambda:self.t,lambda:self.enabled,self.ch['pid'],**kw)
    def second_save(self):
        # New request without name evidence, separate from the two completion mirrors.
        extra=copy.deepcopy(self.rows[3:6]);base=self.rows[-1]['utc']+15000
        for i,row in enumerate(extra): row['seq']=7+i;row['utc']=base+i
        extra[0]['detail']['fields']=[];extra[0]['detail']['count']=0
        self.rows+=extra;self.write_rows();self.t=self.rows[-1]['utc']//1000+1
        self.ch.update(utc=self.t,observer_cursor=dict(run=self.ch['observer_cursor']['run'],seq=9))
    def test_receipt_survives_second_save_and_never_promotes(self):
        r=self.capture();self.assertEqual(r['sha'],sha_file(self.save)[0]);self.assertEqual(r['completion_seqs'],[5,6]);self.assertTrue(all(r[k]==v for k,v in FLAGS.items()))
        self.second_save();self.assertIsNone(self.capture())
        self.assertEqual(target_receipts(self.local,r['sha'],self.name),[r]);self.assertEqual(len(list((self.local/DIRECTORY).glob('*.json'))),1)
    def test_cursor_changes_during_hash_blocks_even_if_heartbeat_lags(self):
        def race(path):
            value=sha_file(path);old=copy.deepcopy(self.ch);self.second_save();self.ch=old;self.ch['utc']=self.t;return value
        self.assertIsNone(self.capture(hasher=race));self.assertFalse((self.local/DIRECTORY).exists())
    def test_disabled_no_reads_or_output(self):
        self.enabled=False;self.assertIsNone(self.capture(hasher=lambda p:self.fail('Unexpected hash')));self.assertFalse(self.local.exists())
    def test_same_event_not_rewritten(self):
        self.capture();self.assertIsNone(self.capture(hasher=lambda p:self.fail('Duplicate hash')))
    def test_ambiguous_names_fail_closed(self):
        # Simulate ambiguous enumeration independently of filesystem case policy.
        with patch.object(Path,'iterdir',return_value=iter([self.save,self.games/self.name.lower()])):
            self.assertIsNone(self.capture())
        self.assertFalse(self.local.exists())
    def test_hash_changed_during_read_rejected(self):
        def race(path):
            old=sha_file(path);path.write_bytes(b'changed content with different length');return old
        self.assertIsNone(self.capture(hasher=race));self.assertFalse(self.local.exists())
    def test_wrong_name_or_expired_event(self):
        self.save.rename(self.games/'different.fm');self.assertIsNone(self.capture())
        (self.games/'different.fm').rename(self.save);self.t+=181;self.ch['utc']=self.t;self.assertIsNone(self.capture())
    def test_receipt_does_not_match_changed_bytes(self):
        self.capture();self.save.write_bytes(b'other');self.assertEqual(target_receipts(self.local,sha_file(self.save)[0],self.name),[])
    def test_real_report_reproduces_superseded_save(self):
        d=json.loads(REPORT.read_text());a,b,c=d['events']['operations'];r=d['bundles']['installed']['records'][-1]
        self.assertEqual([x['operation'] for x in (a,b,c)],['LOAD','SAVE','SAVE']);self.assertTrue(b['target_name_matches']);self.assertFalse(c['target_name_matches']);self.assertEqual(c['completion_utc_ms']-b['completion_utc_ms'],15727)
        self.assertEqual(r['cursor'][1],9);self.assertTrue(r['within_live_ttl']);self.assertEqual(r['target_population'][0]['matched'],15941);self.assertFalse(d['persistent']['target_registered']);self.assertTrue(d['file_unchanged_during_audit'])
    def test_full_candidate_does_not_fall_back_to_prior_event(self):
        sha=sha_file(self.save)[0];g=dict(status='UNREGISTERED_POPULATION_CANDIDATE',uncertain=[],loads=1,players=1,inventory={sha:[str(self.save)]},candidates=[dict(sha=sha,aliases=[str(self.save)],matched=1,undecoded=0)],registration_authorized=False,**{k:v for k,v in FLAGS.items() if k!='registration_authorized'})
        self.assertIsNotNone(candidate_hint(self.rows,g,self.ch,self.t));self.second_save();self.assertIsNone(candidate_hint(self.rows,g,self.ch,self.t))

if __name__=='__main__':unittest.main()
