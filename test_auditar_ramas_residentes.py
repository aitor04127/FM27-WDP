import gzip
import hashlib
import json
import unittest
from pathlib import Path
from auditar_ramas_residentes import compare
from auditar_continuidad_residente import assess
from diagnostico_sesion import encoded
from test_auditar_continuidad_residente import graph, entry, A, B, P

C,D='d'*64,'e'*64


def fork():
    g=graph(); c=g['components'][0];c['files'].append(C);c['parent_candidates'][C]=[A]
    g['context_references'].append(dict(sha=C,digest=P,first_utc=1,last_utc=1000))
    g['capture_receipts'] += [entry(A,'LOAD',3,run='3'*32,pid=30,nonce='c'*32,time=400),entry(C,'SAVE',5,run='3'*32,pid=30,nonce='c'*32,time=500)]
    g['edge_evidence'].append(dict(source=A,destination=C,run='3'*32,seq=5))
    return g


class Branches(unittest.TestCase):
    def test_siblings(self):
        r=compare(fork(),B,C)
        self.assertEqual(r['status'],'RESIDENT_DIVERGENT_BRANCHES_CORROBORATED_ONLY')
        self.assertEqual(r['common_observed_ancestor'],A)
        self.assertEqual(r['left_path'],[A,B]);self.assertEqual(r['right_path'],[A,C])
        self.assertIsNone(r['selected_parent']);self.assertFalse(r['write_authorized'])
    def test_ancestor_both_orders(self):
        for a,b in [(A,B),(B,A)]:self.assertEqual(compare(fork(),a,b)['status'],'RESIDENT_ANCESTOR_PATH_CORROBORATED_ONLY')
    def test_missing_receipt(self):
        g=fork();g['capture_receipts'].pop()
        self.assertEqual(compare(g,B,C)['status'],'OBSERVED_BRANCH_EVIDENCE_INCOMPLETE')
    def test_wrong_edge_cursor(self):
        g=fork();g['edge_evidence'][-1]['seq']=99
        self.assertEqual(compare(g,B,C)['status'],'OBSERVED_BRANCH_EVIDENCE_INCOMPLETE')
    def test_conflict(self):
        g=fork();g['components'][0]['issues']=['MULTIPLE_OBSERVED_PARENTS']
        self.assertEqual(compare(g,B,C)['status'],'BLOCKED_COMPONENT_CONFLICT')
    def test_cycle_defensive(self):
        g=fork();g['components'][0]['parent_candidates'][A]=[B]
        self.assertEqual(compare(g,B,C)['status'],'BLOCKED_COMPONENT_CONFLICT')
    def test_same_content(self):
        self.assertEqual(compare(fork(),B,B)['status'],'SAME_OBSERVED_CONTENT_ONLY')
    def test_missing_content(self):
        self.assertEqual(compare(fork(),B,D)['status'],'MISSING_OBSERVED_CONTENT')
    def test_independent_anchors(self):
        g=fork();g['components'].append(dict(files=[D],issues=[],career_candidate='other',parent_candidates={}))
        self.assertEqual(compare(g,B,D)['status'],'DISTINCT_REGISTERED_CAREER_CANDIDATES_ONLY')
        g['components'][-1]['career_candidate']='career'
        self.assertEqual(compare(g,B,D)['status'],'DISCONNECTED_SAME_CAREER_CANDIDATE_ONLY')
        g['components'][-1]['career_candidate']=None
        self.assertEqual(compare(g,B,D)['status'],'UNANCHORED_COMPONENT_ONLY')
    def test_multigeneration(self):
        g=fork();c=g['components'][0];c['files'].append(D);c['parent_candidates'][D]=[B]
        g['context_references'].append(dict(sha=D,digest=P,first_utc=1,last_utc=1000))
        g['capture_receipts'].append(entry(D,'SAVE',5,run='2'*32,pid=20,nonce='b'*32,time=350))
        g['edge_evidence'].append(dict(source=B,destination=D,run='2'*32,seq=5))
        r=compare(g,D,C);self.assertEqual(r['status'],'RESIDENT_DIVERGENT_BRANCHES_CORROBORATED_ONLY');self.assertEqual(r['left_path'],[A,B,D])
    def test_reload_profile_mismatch(self):
        g=graph();r=g['capture_receipts'][-1]['receipt'];r['profile_digest']=D
        g['capture_receipts'][-1]['digest']=hashlib.sha256(encoded(r)).hexdigest()
        g['context_references'].append(dict(sha=B,digest=D,first_utc=1,last_utc=1000))
        result=assess(g,A,B);self.assertEqual(result['status'],'RESIDENT_SAVE_CORROBORATED_ONLY');self.assertFalse(result['checks']['reload_after_restart'])
    def test_reconstruct_real_receipts_not_native_replay(self):
        p=Path(__file__).parent/'evidencia/continuidad_real_windows_20261203/continuidad_final.json.gz'
        r=json.loads(gzip.decompress(p.read_bytes()));a,b=r['source'],r['destination'];events=r['events']
        g=dict(components=[dict(files=[a,b],issues=[],career_candidate=r['career_candidate'],parent_candidates={b:[a]})],
               context_references=[dict(sha=e['sha'],digest=e['profile_digest'],first_utc=e['captured_utc'],last_utc=e['captured_utc']) for e in events],
               capture_receipts=[dict(sha=e['sha'],digest=hashlib.sha256(encoded(e)).hexdigest(),receipt=e) for e in events],
               edge_evidence=[dict(source=a,destination=b,run=events[1]['run'],seq=events[1]['seq'])])
        self.assertEqual(assess(g,a,b)['status'],r['status'])
        self.assertEqual(compare(g,a,b)['status'],'RESIDENT_ANCESTOR_PATH_CORROBORATED_ONLY')

    def test_persistent_sqlite_roundtrip_read_only(self):
        import sqlite3
        import tempfile
        from contextlib import closing
        from registro import create, new_career, register, BUILD
        from registro_observado import NAME, SCHEMA
        from auditar_ascendencia_observada import audit
        g=fork()
        with tempfile.TemporaryDirectory() as t:
            folder=Path(t);local=folder/'observed';local.mkdir()
            with closing(create(folder/'carreras.sqlite3')) as reg:
                cid=new_career(reg,'test')
                register(reg,A,cid,None,20260713,BUILD,'test','explicit_new_root','f'*64,15941)
            with closing(sqlite3.connect(local/NAME)) as db,db:
                db.executescript(SCHEMA)
                for sha in (A,B,C):db.execute('INSERT INTO observed_node VALUES(?,?,?)',(sha,9694864,20260713))
                for e in g['edge_evidence']:db.execute('INSERT INTO observed_edge VALUES(?,?,?,?)',(e['source'],e['destination'],e['run'],e['seq']))
                for e in g['context_references']:db.execute('INSERT INTO observed_context VALUES(?,?,?,?,?)',(e['sha'],e['digest'],'{}',e['first_utc'],e['last_utc']))
                for e in g['capture_receipts']:db.execute('INSERT INTO observed_receipt VALUES(?,?,?)',(e['digest'],e['sha'],encoded(e['receipt']).decode()))
            paths=[folder/'carreras.sqlite3',local/NAME];before=[p.read_bytes() for p in paths]
            report=audit(folder,[],local,persistent_only=True)
            self.assertEqual(compare(report['graph'],B,C)['status'],'RESIDENT_DIVERGENT_BRANCHES_CORROBORATED_ONLY')
            self.assertEqual(before,[p.read_bytes() for p in paths]);self.assertFalse(report['sources']['bundle_replayed'])

if __name__=='__main__':unittest.main()
