import json
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from auditar_identidad_local import NAME,open_store,reconcile
from test_auditar_componentes_residentes import separate,C
from test_auditar_continuidad_residente import A,B,P,entry

D='e'*64


def sample():
    g=separate()
    g['node_metadata']={A:[1,20260713],B:[1,20270713],C:[2,20260713]}
    return g


class LocalIdentity(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/NAME;self.settings=self.path.parent/'settings.json'
        self.db=open_store(self.path);self.addCleanup(self.db.close)

    def bind(self,g,s):return reconcile(self.db,g,s,self.settings)

    def test_separation_and_reopen(self):
        g=sample();a,b,c=[self.bind(g,s) for s in (A,B,C)]
        self.assertEqual(a['local_observed_uuid'],b['local_observed_uuid'])
        self.assertNotEqual(a['local_observed_uuid'],c['local_observed_uuid'])
        self.assertEqual(c['status'],'LOCAL_OBSERVED_UUID_CREATED')
        with closing(open_store(self.path)) as db:
            r=reconcile(db,g,B,self.settings)
        self.assertEqual(r['status'],'LOCAL_OBSERVED_UUID_REUSED')
        self.assertEqual(r['local_observed_uuid'],a['local_observed_uuid'])
        self.assertEqual(b['calendar_candidate']['cycle_year'],2027)
        self.assertIsNone(c['calendar_candidate']['cycle_year'])
        self.assertEqual(c['calendar_candidate']['next_due_date'],'2027-06-20')

    def test_legacy_sibling_not_promoted(self):
        g=sample();g['components'][0]['files'].append(D);g['components'][0]['parent_candidates'][D]=[A]
        g['node_metadata'][D]=[1,20260713]
        a=self.bind(g,A);b=self.bind(g,B);d=self.bind(g,D)
        self.assertFalse(a['component_complete']);self.assertEqual(a['local_observed_uuid'],b['local_observed_uuid'])
        self.assertEqual(d['status'],'LOCAL_PATH_NOT_CORROBORATED')
        self.assertEqual(self.db.execute('SELECT count(*) FROM local_member').fetchone()[0],2)

    def test_missing_current_load(self):
        g=sample();g['capture_receipts'].pop(2)
        self.assertEqual(self.bind(g,B)['status'],'LOCAL_PATH_NOT_CORROBORATED')
        self.assertEqual(self.db.execute('SELECT count(*) FROM local_member').fetchone()[0],0)

    def test_conflict_never_merges(self):
        g=sample();a=self.bind(g,A);c=self.bind(g,C)
        # Reconstruct a newly observed path C -> A -> B. It would merge two existing IDs.
        g['components']=[dict(files=[C,A,B],issues=[],career_candidate=None,parent_candidates={A:[C],B:[A]})]
        g['capture_receipts'].append(entry(A,'SAVE',5,run='3'*32,pid=30,nonce='c'*32,time=500))
        g['edge_evidence'].append(dict(source=C,destination=A,run='3'*32,seq=5))
        r=self.bind(g,B)
        self.assertEqual(r['status'],'LOCAL_IDENTITY_BLOCKED');self.assertIn('fusion',r['error'])
        self.assertEqual(self.db.execute('SELECT count(*) FROM local_identity').fetchone()[0],2)
        self.assertEqual(self.bind(sample(),A)['local_observed_uuid'],a['local_observed_uuid'])
        self.assertEqual(self.bind(sample(),C)['local_observed_uuid'],c['local_observed_uuid'])

    def test_earlier_root_preserves_uuid_and_baseline(self):
        g=sample();a=self.bind(g,A)
        g['components'][0]['files'].append(D);g['components'][0]['parent_candidates'][A]=[D]
        g['node_metadata'][D]=[1,20250713]
        g['context_references'].append(dict(sha=D,digest=P,first_utc=1,last_utc=1000))
        g['capture_receipts'] += [entry(D,'LOAD',3,run='4'*32,pid=40,nonce='d'*32,time=50),entry(A,'SAVE',5,run='4'*32,pid=40,nonce='d'*32,time=70)]
        g['edge_evidence'].append(dict(source=D,destination=A,run='4'*32,seq=5))
        b=self.bind(g,B);self.assertEqual(b['local_observed_uuid'],a['local_observed_uuid'])
        self.assertEqual(b['observed_root'],D);self.assertEqual(b['first_reference_date'],20260713)
        self.assertEqual(self.bind(g,D)['calendar_status'],'OBSERVED_DATE_BEFORE_FIRST_REFERENCE')
        self.assertEqual(self.bind(sample(),A)['status'],'LOCAL_IDENTITY_BLOCKED')

    def test_bad_date_and_settings_do_not_enroll(self):
        g=sample();g['node_metadata'][B]=[1,20250713]
        self.assertEqual(self.bind(g,B)['status'],'LOCAL_IDENTITY_BLOCKED')
        self.settings.write_text('{"schema":1,"month":2,"day":30}')
        self.assertEqual(self.bind(sample(),A)['status'],'LOCAL_IDENTITY_BLOCKED')
        self.assertEqual(self.db.execute('SELECT count(*) FROM local_identity').fetchone()[0],0)

    def test_no_production_permissions(self):
        r=self.bind(sample(),A)
        for k in ('native_save_identity_verified','native_lineage_verified','registration_authorized','ui_authorized','write_authorized','production_eligible','applied_ledger_verified'):
            self.assertIs(r[k],False)
        self.assertIsNone(r['selected_checkpoint']);self.assertEqual(r['game_writes'],0)

    def test_cli_sqlite_snapshot_originals_unchanged(self):
        import sqlite3,subprocess,sys
        from registro import create,new_career,register,BUILD
        from registro_observado import NAME as OBS_NAME,SCHEMA
        from diagnostico_sesion import encoded
        folder=self.path.parent; obs=folder/'observed';obs.mkdir()
        g=sample()
        with closing(create(folder/'carreras.sqlite3')) as reg:
            cid=new_career(reg,'test')
            register(reg,A,cid,None,20260713,BUILD,'test','explicit_new_root','f'*64,15941)
        with closing(sqlite3.connect(obs/OBS_NAME)) as db,db:
            db.executescript(SCHEMA)
            for sha,(word,date) in g['node_metadata'].items():db.execute('INSERT INTO observed_node VALUES(?,?,?)',(sha,word,date))
            for e in g['edge_evidence']:db.execute('INSERT INTO observed_edge VALUES(?,?,?,?)',(e['source'],e['destination'],e['run'],e['seq']))
            for e in g['context_references']:db.execute('INSERT INTO observed_context VALUES(?,?,?,?,?)',(e['sha'],e['digest'],'{}',e['first_utc'],e['last_utc']))
            for e in g['capture_receipts']:db.execute('INSERT INTO observed_receipt VALUES(?,?,?)',(e['digest'],e['sha'],encoded(e['receipt']).decode()))
        paths=[folder/'carreras.sqlite3',obs/OBS_NAME];before=[p.read_bytes() for p in paths]
        results=[]
        for i in range(2):
            out=folder/f'result_{i}.json'
            subprocess.run([sys.executable,'-B',str(Path(__file__).parent/'auditar_identidad_local.py'), '--folder',str(folder),'--observations',str(obs),'--persist-local','--sha',A,'--sha',B,'--sha',C,'--output',str(out)],check=True,capture_output=True,text=True)
            results.append(json.loads(out.read_bytes())['results'])
        self.assertEqual([r['status'] for r in results[0]],['LOCAL_OBSERVED_UUID_CREATED','LOCAL_OBSERVED_UUID_REUSED','LOCAL_OBSERVED_UUID_CREATED'])
        self.assertEqual([r['status'] for r in results[1]],['LOCAL_OBSERVED_UUID_REUSED']*3)
        self.assertEqual([r['local_observed_uuid'] for r in results[0]],[r['local_observed_uuid'] for r in results[1]])
        from auditar_identidad_local import observe_resident
        for i,row in zip((0,2,3),results[1]):
            receipt=g['capture_receipts'][i]['receipt']
            anchor=dict(pid=receipt['pid'],nonce=receipt['nonce'],loads=receipt['loads'],observer_cursor=dict(run=receipt['run'],seq=receipt['seq']))
            actual=observe_resident(folder,obs,dict(status='OBSERVATION_RECORDED',file_candidate=receipt['sha'],operation=receipt['operation']),anchor,lambda:None)
            self.assertEqual(actual['local_observed_uuid'],row['local_observed_uuid'])
        self.assertEqual(before,[p.read_bytes() for p in paths])

    def test_wrong_store_rejected(self):
        with self.assertRaises(ValueError):open_store(self.path.parent/'carreras.sqlite3')



class AnnualLocalCandidate(unittest.TestCase):
    setUp=LocalIdentity.setUp
    bind=LocalIdentity.bind
    def test_not_due_never_queues(self):
        r=self.bind(sample(),A)['annual_candidate']
        self.assertEqual(r['status'],'LOCAL_ANNUAL_NOT_DUE')
        self.assertEqual(self.db.execute('SELECT count(*) FROM local_annual_candidate').fetchone()[0],0)

    def test_due_reopen_and_independent_uuid(self):
        g=sample();g['node_metadata'][C]=[2,20250713]
        # B is a due descendant; repeated execution must reuse the row.
        first=self.bind(g,B);self.assertEqual(first['annual_candidate']['status'],'LOCAL_ANNUAL_CANDIDATE_CREATED')
        with closing(open_store(self.path)) as db:
            again=reconcile(db,g,B,self.settings)
        self.assertEqual(again['annual_candidate']['status'],'LOCAL_ANNUAL_CANDIDATE_REUSED')
        self.assertEqual(self.db.execute('SELECT count(*) FROM local_annual_candidate').fetchone()[0],1)
        self.assertNotEqual(self.bind(g,C)['local_observed_uuid'],first['local_observed_uuid'])
        self.assertFalse(again['annual_candidate']['applied_ledger_verified'])
        self.assertFalse(again['annual_candidate']['write_authorized'])

    def extended(self,parent,date):
        g=sample();g['components'][0]['files'].append(D);g['components'][0]['parent_candidates'][D]=[parent]
        g['node_metadata'][D]=[1,date]
        g['context_references'].append(dict(sha=D,digest=P,first_utc=1,last_utc=1000))
        g['capture_receipts'] += [entry(parent,'LOAD',3,run='4'*32,pid=40,nonce='d'*32,time=500),entry(D,'SAVE',5,run='4'*32,pid=40,nonce='d'*32,time=600),entry(D,'LOAD',3,run='5'*32,pid=50,nonce='e'*32,time=700)]
        g['edge_evidence'].append(dict(source=parent,destination=D,run='4'*32,seq=5))
        return g

    def test_same_year_descendant_advances_one_row(self):
        g=self.extended(B,20270720);self.bind(g,B)
        r=self.bind(g,D)['annual_candidate'];self.assertEqual(r['status'],'LOCAL_ANNUAL_CANDIDATE_ADVANCED')
        self.assertEqual(self.db.execute('SELECT cycle_year,sha FROM local_annual_candidate').fetchall(),[(2027,D)])
        self.assertEqual(self.bind(g,B)['annual_candidate']['status'],'LOCAL_ANNUAL_OLDER_PATH_REVIEW')

    def test_sibling_does_not_replace_candidate(self):
        g=self.extended(A,20270720);self.bind(g,B)
        self.assertEqual(self.bind(g,D)['annual_candidate']['status'],'LOCAL_ANNUAL_OTHER_BRANCH_REVIEW')
        self.assertEqual(self.db.execute('SELECT sha FROM local_annual_candidate').fetchall(),[(B,)])

    def test_later_year_and_rollback(self):
        g=self.extended(B,20280720);self.bind(g,B)
        self.assertEqual(self.bind(g,D)['annual_candidate']['status'],'LOCAL_ANNUAL_CANDIDATE_CREATED')
        self.assertEqual(self.bind(g,B)['annual_candidate']['status'],'LOCAL_ANNUAL_OLDER_CYCLE_REVIEW')
        self.assertEqual(self.db.execute('SELECT cycle_year FROM local_annual_candidate ORDER BY cycle_year').fetchall(),[(2027,),(2028,)])

    def test_policy_change_review(self):
        self.bind(sample(),B);self.settings.write_text('{"schema":1,"month":6,"day":21}')
        self.assertEqual(self.bind(sample(),B)['annual_candidate']['status'],'LOCAL_ANNUAL_POLICY_CHANGED_REVIEW')
        self.assertEqual(self.db.execute('SELECT due_date FROM local_annual_candidate').fetchone()[0],'2027-06-20')

    def test_guard_rolls_back_uuid_and_candidate(self):
        def stop():raise ValueError('session changed')
        r=reconcile(self.db,sample(),B,self.settings,stop)
        self.assertEqual(r['status'],'LOCAL_IDENTITY_BLOCKED')
        for table in ('local_identity','local_member','local_annual_candidate'):
            self.assertEqual(self.db.execute('SELECT count(*) FROM '+table).fetchone()[0],0)

    def test_migration_preserves_existing_uuid(self):
        from auditar_identidad_local import SCHEMA
        import sqlite3
        old=self.path.parent/'old'/NAME;old.parent.mkdir()
        ident='be02f952-df12-4d8a-81fd-25d8ab2137fa'
        with closing(sqlite3.connect(old)) as db,db:
            db.executescript(SCHEMA)
            db.execute('INSERT INTO local_identity VALUES(?,?,?)',(ident,A,20260713))
            db.execute('INSERT INTO local_member VALUES(?,?)',(A,ident))
        with closing(open_store(old)) as db:
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0],2)
            r=reconcile(db,sample(),B,self.settings)
            self.assertEqual(r['local_observed_uuid'],ident)
            self.assertEqual(r['annual_candidate']['status'],'LOCAL_ANNUAL_CANDIDATE_CREATED')


class WindowsPathEvidence(unittest.TestCase):
    def test_exact_paths_archived(self):
        import gzip,hashlib
        root=Path(__file__).parent/'evidencia/componentes_residentes_20261203'
        for name,expected,digest in [
            ('WDP_CAMINOS_AB_20261203_145231.json','DISTINCT_CORROBORATED_OBSERVED_ROOT_PATHS_ONLY','04f0d1ac36dcbcae160f9a491982554ea20931cdcd1fa2b7dd470ae1bbee9421'),
            ('WDP_CAMINOS_CONTINUIDAD_20261203_145231.json','SAME_CORROBORATED_OBSERVED_ROOT_PATHS_ONLY','3828ccfa6502b3180b283bb609e5a4f490893e1c7577d1bc2a71864655e0b823')]:
            raw=gzip.decompress((root/(name+'.gz')).read_bytes())
            self.assertEqual(hashlib.sha256(raw).hexdigest(),digest)
            r=json.loads(raw)
            self.assertEqual(r['path_comparison']['status'],expected)
            self.assertEqual(r['status'],'COMPONENT_EVIDENCE_INCOMPLETE')
            self.assertEqual(len(r['left']['uncorroborated_edges']),1)
            self.assertTrue(r['sources']['persistent_only']);self.assertFalse(r['sources']['bundle_replayed'])
            self.assertFalse(r['write_authorized']);self.assertEqual(r['game_writes'],0)

    def test_reconstruct_real_receipts_for_local_store(self):
        # Reconstruct a test graph from reports, not the live SQLite. B date is
        # synthetic because the path reports omit it; A/date from early evidence.
        import gzip,hashlib
        from diagnostico_sesion import encoded
        root=Path(__file__).parent/'evidencia'
        def load(p):return json.loads(gzip.decompress(p.read_bytes()))
        ab=load(root/'componentes_residentes_20261203/WDP_CAMINOS_AB_20261203_145231.json.gz')
        fin=load(root/'continuidad_real_windows_20261203/continuidad_final.json.gz')
        early=load(root/'continuidad_real_windows_20261203/enlace_temprano.json.gz')
        a,b,c=fin['source'],fin['destination'],ab['right']['sha'];legacy=ab['left']['uncorroborated_edges'][0][1]
        receipts=fin['events']+ab['right']['load_receipts'];date=early['evidence']['date']
        g=dict(components=[dict(files=[a,b,legacy],issues=[],career_candidate=fin['career_candidate'],parent_candidates={b:[a],legacy:[a]}),dict(files=[c],issues=[],career_candidate=None,parent_candidates={})],node_metadata={s:[1,date] for s in (a,b,c,legacy)},
               context_references=[dict(sha=r['sha'],digest=r['profile_digest'],first_utc=r['captured_utc'],last_utc=r['captured_utc']) for r in receipts],
               capture_receipts=[dict(sha=r['sha'],digest=hashlib.sha256(encoded(r)).hexdigest(),receipt=r) for r in receipts],
               edge_evidence=[dict(source=a,destination=b,run=fin['events'][1]['run'],seq=fin['events'][1]['seq'])])
        with tempfile.TemporaryDirectory() as t:
            path=Path(t)/NAME;settings=Path(t)/'fecha_anual.json'
            with closing(open_store(path)) as db:
                rows=[reconcile(db,g,s,settings) for s in (a,b,c,legacy)]
                self.assertEqual(rows[0]['local_observed_uuid'],rows[1]['local_observed_uuid'])
                self.assertNotEqual(rows[0]['local_observed_uuid'],rows[2]['local_observed_uuid'])
                self.assertEqual(rows[3]['status'],'LOCAL_PATH_NOT_CORROBORATED')
            with closing(open_store(path)) as db:
                self.assertEqual(reconcile(db,g,b,settings)['local_observed_uuid'],rows[0]['local_observed_uuid'])

class ResidentIntegration(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.folder=Path(self.tmp.name);self.local=self.folder/'local'
        self.g=sample()

    def observe(self, row, guard=lambda:None):
        from unittest.mock import patch
        from auditar_identidad_local import observe_resident
        r=row['receipt'];anchor=dict(pid=r['pid'],nonce=r['nonce'],loads=r['loads'],observer_cursor=dict(run=r['run'],seq=r['seq']))
        with patch('auditar_identidad_local.audit',return_value={'graph':self.g}) as audit:
            result=observe_resident(self.folder,self.local,dict(status='OBSERVATION_RECORDED',file_candidate=r['sha'],operation=r['operation']),anchor,guard)
            audit.assert_called_once_with(self.folder,[],self.local,persistent_only=True)
        return result

    def test_automatic_load_reuses_existing_identity_and_calendar(self):
        a=self.observe(self.g['capture_receipts'][0]);b=self.observe(self.g['capture_receipts'][2]);c=self.observe(self.g['capture_receipts'][3])
        self.assertEqual(a['local_observed_uuid'],b['local_observed_uuid'])
        self.assertNotEqual(a['local_observed_uuid'],c['local_observed_uuid'])
        self.assertEqual(b['calendar_candidate']['cycle_year'],2027)
        self.assertFalse(b['write_authorized']);self.assertFalse(b['production_eligible'])
        self.assertEqual(self.observe(self.g['capture_receipts'][0])['local_observed_uuid'],a['local_observed_uuid'])

    def test_save_waits_for_reload(self):
        self.g['capture_receipts'].pop(2)
        result=self.observe(self.g['capture_receipts'][1])
        self.assertEqual(result['status'],'LOCAL_PATH_NOT_CORROBORATED')
        self.g=sample()
        self.assertEqual(self.observe(self.g['capture_receipts'][2])['status'],'LOCAL_OBSERVED_UUID_CREATED')

    def test_current_cursor_required(self):
        stale=entry(A,'LOAD',9)
        self.assertEqual(self.observe(stale)['status'],'RESIDENT_LOCAL_RECEIPT_NOT_CORROBORATED')
        self.assertFalse((self.local/NAME).exists())

    def test_cli_receipt_is_not_resident(self):
        self.g['capture_receipts'][0]=entry(A,'LOAD',3,origin='CLI_MULTIFACTOR_READ_ONLY')
        self.assertEqual(self.observe(self.g['capture_receipts'][0])['status'],'RESIDENT_LOCAL_RECEIPT_NOT_CORROBORATED')
        self.assertFalse((self.local/NAME).exists())

    def test_changed_session_after_snapshot_blocks(self):
        from unittest.mock import Mock
        guard=Mock(side_effect=[None,ValueError('session changed')])
        with self.assertRaises(ValueError):self.observe(self.g['capture_receipts'][0],guard)
        self.assertFalse((self.local/NAME).exists())


class RealUUIDEvidence(unittest.TestCase):
    def test_windows_original_reports(self):
        import gzip,hashlib
        root=Path(__file__).parent/'evidencia/identidad_local_windows_20261203'
        manifest=json.loads((root/'sha256.json').read_text())
        data=[]
        for name,expected in manifest.items():
            raw=gzip.decompress((root/(name+'.gz')).read_bytes());self.assertEqual(hashlib.sha256(raw).hexdigest(),expected)
            data.append(json.loads(raw))
        first,second=[x['results'] for x in data]
        self.assertEqual([x['status'] for x in first],['LOCAL_OBSERVED_UUID_CREATED','LOCAL_OBSERVED_UUID_REUSED','LOCAL_OBSERVED_UUID_CREATED'])
        self.assertEqual([x['status'] for x in second],['LOCAL_OBSERVED_UUID_REUSED']*3)
        ids=[x['local_observed_uuid'] for x in second];self.assertEqual(ids[0],ids[1]);self.assertNotEqual(ids[0],ids[2])
        self.assertEqual(ids,[x['local_observed_uuid'] for x in first])
        for x in first+second:
            self.assertEqual(x['calendar_candidate']['due_date'],'2027-06-20')
            self.assertFalse(x['calendar_candidate']['date_reached_if_same_observed_path'])
            self.assertFalse(x['production_eligible']);self.assertFalse(x['write_authorized']);self.assertEqual(x['game_writes'],0)

if __name__=='__main__':unittest.main()
