import copy
import hashlib
import json
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from auditar_calendario_candidato import audit, ro
from diagnostico_sesion import encoded
from fecha_anual import candidate_calendar, calendar_from_advice
from identidad_carrera import FLAGS
from registro import create, new_career, register, BUILD
import sqlite3

A,B,C='a'*64,'b'*64,'c'*64
class CandidateCalendar(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.folder=Path(tmp.name)
        self.db=self.folder/'registry.sqlite';self.reg=create(self.db);self.addCleanup(self.reg.close)
        self.cid=new_career(self.reg,'test')
        register(self.reg,A,self.cid,None,20270621,BUILD,'first.fm','explicit_new_root','f'*64,64327)
        register(self.reg,B,self.cid,A,20280621,BUILD,'later.fm','explicit_descendant','e'*64,64327)
        self.settings=self.folder/'fecha_anual.json'
        self.obs=self.folder/'partial.sqlite';self.conn=sqlite3.connect(self.obs);self.addCleanup(self.conn.close)
        self.conn.execute('CREATE TABLE partial_load(digest TEXT PRIMARY KEY, sha TEXT NOT NULL, receipt_json TEXT NOT NULL)')
        self.receipt=dict(schema=1,scope='partial_load_advisory_only',sha=C,date=20280621,word=7180255,career_candidate=self.cid,
            coverage=dict(matched=63516,undecoded=811,players=64327),profile=dict(sha=C,date=20280621,disk_word_candidate=7180255,source='disk_summary_not_live',settings=[],clubs=[],configuration_hash=hashlib.sha256(b'[]').hexdigest()),event=dict(operation='LOAD'),origin='MENU_MULTIFACTOR_READ_ONLY',**FLAGS)
    def insert(self,r=None,wrong=False):
        r=self.receipt if r is None else r;raw=encoded(r);digest='d'*64 if wrong else hashlib.sha256(raw).hexdigest()
        with self.conn:self.conn.execute('INSERT INTO partial_load VALUES(?,?,?)',(digest,r['sha'],raw.decode()))
    def get(self,date=20280621,career=None,sha=C):
        return candidate_calendar(self.reg,self.cid if career is None else career,sha,date,self.settings)
    def test_due_calendar_conditional_not_gate(self):
        r=self.get();self.assertEqual(r['status'],'CONDITIONAL_CALENDAR_ONLY');self.assertTrue(r['date_reached_if_same_career']);self.assertEqual(r['calendar_if_same_career']['cycle_year'],2028);self.assertEqual(r['reference_root_sha'],A)
        self.assertNotIn('checkpoint',r);self.assertNotIn('career',r);self.assertNotIn('cycle_year',r)
        self.assertFalse(r['applied_ledger_verified']);self.assertFalse(r['write_authorized']);self.assertEqual(r['production_eligible'],0)
    def test_first_cycle_and_config(self):
        self.assertIsNone(self.get(20270621)['calendar_if_same_career']['cycle_year'])
        self.settings.write_text('{"schema":1,"month":8,"day":1}')
        self.assertEqual(self.get()['calendar_if_same_career']['next_due_date'],'2028-08-01')
        self.settings.write_text('{}');self.assertEqual(self.get()['status'],'BLOCKED_CANDIDATE_CALENDAR')
    def test_invalid_date_and_unknown(self):
        self.assertEqual(self.get(20260621)['status'],'BLOCKED_CANDIDATE_CALENDAR')
        self.assertEqual(self.get(career='unknown')['status'],'BLOCKED_CANDIDATE_CALENDAR')
        self.assertEqual(self.get(career='')['status'],'WAITING_REGISTERED_CAREER_CANDIDATE')
    def test_conflicting_registered_sha(self):
        other=new_career(self.reg,'other');register(self.reg,C,other,None,20280621,BUILD,'other.fm','explicit_new_root','f'*64,64327)
        self.assertEqual(self.get()['status'],'BLOCKED_CANDIDATE_CALENDAR')
    def test_advice_requires_corroborated_file_and_flags(self):
        multi=dict(status='MULTIFACTOR_PARTIAL_FILE_CANDIDATE_ONLY',partial_file_candidate=C,career_candidate=self.cid,name_observation='CORRELATED_EVENT_AND_PARTIAL_POPULATION',candidates=[dict(sha=C,date=20280621)],**FLAGS)
        a=dict(status='CAREER_CANDIDATE_ONLY',career_candidate=self.cid,multifactor=multi,**FLAGS)
        self.assertEqual(calendar_from_advice(self.reg,a,20280621,self.settings)['status'],'CONDITIONAL_CALENDAR_ONLY')
        for k,v in [('write_authorized',True),('status','MULTIFACTOR_AMBIGUOUS_FILE'),('selected_parent',A),('career_candidate','other'),('name_observation','STALE'),('candidates',[])]:
            b=copy.deepcopy(a);b['multifactor'][k]=v;self.assertIsNone(calendar_from_advice(self.reg,b,20280621,self.settings))
    def test_receipt_reused_read_only(self):
        self.insert();before=(self.db.read_bytes(),self.obs.read_bytes())
        with closing(ro(self.db)) as reg,closing(ro(self.obs)) as obs:r=audit(reg,obs,self.settings)
        self.assertFalse(r['live_state_verified']);self.assertEqual(r['receipts'][0]['calendar']['calendar_if_same_career']['cycle_year'],2028)
        self.assertEqual(before,(self.db.read_bytes(),self.obs.read_bytes()))
    def test_bad_receipts_block(self):
        self.insert(wrong=True)
        for key,value in [('write_authorized',True),('scope','wrong'),('coverage',dict(matched=3,undecoded=7,players=10)),('word',True)]:
            r=copy.deepcopy(self.receipt);r[key]=value;self.insert(r)
        result=audit(self.reg,self.conn,self.settings);self.assertEqual(len(result['receipts']),5);self.assertTrue(all(x['status']=='BLOCKED_RECEIPT' for x in result['receipts']))


class ContextIO(unittest.TestCase):
    def run_context(self, change=False, wrong_date=False):
        import datetime as dt
        import sys
        from types import SimpleNamespace, ModuleType
        from unittest.mock import patch, Mock
        from lectura_guardado import context_metadata, PREFIX, BETWEEN, SAVE_BUILD
        from registro import sha_file
        fake=ModuleType('fmsave');fake.__path__=[]
        container=ModuleType('fmsave._container');version=ModuleType('fmsave._version')
        idx=SimpleNamespace(sections={'save_game_summary':SimpleNamespace(decompressed_size=10)})
        container.read_index=Mock(return_value=idx)
        version.read_save_info=Mock(return_value=SimpleNamespace(game='FM27',build=SAVE_BUILD,game_date=dt.date(2028,6,21)))
        raw=(PREFIX+(123).to_bytes(4,'little')+BETWEEN+(1).to_bytes(4,'little')).ljust(7359,b'\0')
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'test.fm';path.write_bytes(b'fake');expected=sha_file(path)[0]
            def section(index,name):
                self.assertIs(index,idx)
                if name=='game_info':return raw
                if change:path.write_bytes(b'changed')
                return b'summary'
            container.read_section=Mock(side_effect=section)
            with patch.dict(sys.modules,{'fmsave':fake,'fmsave._container':container,'fmsave._version':version}), patch('lectura_guardado.sha_file',wraps=sha_file) as hasher, patch('alcance_resumen.parse_summary',return_value=[]), patch('alcance_resumen.profiles_from_summary',return_value=([],'2028-06-22' if wrong_date else '2028-06-21')):
                if change or wrong_date:
                    with self.assertRaisesRegex(ValueError,'cambiado o fecha distinta'):context_metadata(path)
                else:
                    out=context_metadata(path);self.assertEqual(out['sha'],expected);self.assertEqual(out['words']['word_at_36'],123);self.assertEqual(hasher.call_count,2)
                container.read_index.assert_called_once_with(path)
                self.assertEqual([x.args[1] for x in container.read_section.call_args_list],['game_info','save_game_summary'])
    def test_context_two_hashes_one_index(self):self.run_context()
    def test_context_changed_file_rejected(self):self.run_context(change=True)
    def test_context_changed_date_rejected(self):self.run_context(wrong_date=True)

if __name__=='__main__':unittest.main()
