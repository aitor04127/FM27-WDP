import unittest
from auditar_componentes_residentes import describe,compare_components
from auditar_continuidad_residente import assess
from test_auditar_continuidad_residente import graph,entry,A,B,P
C='d'*64


def separate():
    g=graph();g['components'].append(dict(files=[C],issues=[],career_candidate=None,parent_candidates={}))
    g['context_references'].append(dict(sha=C,digest=P,first_utc=1,last_utc=1000))
    g['capture_receipts'].append(entry(C,'LOAD',3,run='3'*32,pid=30,nonce='c'*32,time=400))
    return g


class Components(unittest.TestCase):
    def test_unanchored_automatic(self):
        g=separate();r=describe(g,C)
        self.assertEqual(r['status'],'OBSERVED_COMPONENT_LOAD_CORROBORATED_ONLY')
        self.assertIsNone(r['registered_career_candidate']);self.assertFalse(r['write_authorized'])
        self.assertEqual(assess(g,C)['status'],'SOURCE_NOT_ANCHORED_OR_CONFLICT')
    def test_separate_same_profile(self):
        r=compare_components(separate(),A,C)
        self.assertEqual(r['status'],'DISTINCT_CORROBORATED_OBSERVED_COMPONENTS_ONLY')
        self.assertNotEqual(r['left']['observed_component_id'],r['right']['observed_component_id'])
        self.assertIsNone(r['selected_parent']);self.assertFalse(r['registration_authorized'])
    def test_same_root(self):
        r=compare_components(graph(),A,B)
        self.assertEqual(r['status'],'SAME_CORROBORATED_OBSERVED_COMPONENT_ONLY')
    def test_stability_on_extension(self):
        g=graph();old=describe(g,A)['observed_component_id'];g['components'][0]['career_candidate']=None
        self.assertEqual(describe(g,B)['observed_component_id'],old)
    def test_no_receipt(self):
        g=separate();g['capture_receipts'].pop()
        self.assertEqual(describe(g,C)['status'],'ROOT_AUTOMATIC_LOAD_MISSING')
    def test_cli_not_automatic(self):
        g=separate();g['capture_receipts'][-1]=entry(C,'LOAD',3,run='3'*32,pid=30,nonce='c'*32,time=400,origin='CLI_MULTIFACTOR_READ_ONLY')
        self.assertEqual(describe(g,C)['status'],'ROOT_AUTOMATIC_LOAD_MISSING')
    def test_since(self):
        self.assertEqual(compare_components(separate(),A,C,401)['status'],'RIGHT_AUTOMATIC_LOAD_MISSING')
    def test_unverified_edge(self):
        g=graph();g['edge_evidence'].clear()
        self.assertEqual(describe(g,B)['status'],'OBSERVED_COMPONENT_EDGE_UNCORROBORATED')
    def test_conflict(self):
        g=separate();g['components'][-1]['issues']=['CONTRADICTORY_WORDS']
        self.assertEqual(describe(g,C)['status'],'BLOCKED_COMPONENT_CONFLICT')
    def test_receipt_tampering(self):
        g=separate();g['capture_receipts'][-1]['receipt']['pid']=99
        self.assertEqual(describe(g,C)['status'],'BLOCKED_RECEIPT_CONFLICT')
    def test_two_roots(self):
        g=graph();g['components'][0]['parent_candidates']={}
        self.assertEqual(describe(g,A)['status'],'AMBIGUOUS_OBSERVED_ROOT')
    def test_no_production_flags(self):
        r=compare_components(separate(),A,C)
        for x in (r,r['left'],r['right']):
            for k in ('native_save_identity_verified','native_lineage_verified','registration_authorized','write_authorized','production_eligible','ui_authorized'):self.assertFalse(x[k])
            self.assertEqual(x['game_writes'],0)

    def test_legacy_sibling_does_not_erase_requested_path(self):
        g=separate();legacy='e'*64
        g['components'][0]['files'].append(legacy)
        g['components'][0]['parent_candidates'][legacy]=[A]
        g['edge_evidence'].append(dict(source=A,destination=legacy,run='4'*32,seq=6))
        r=compare_components(g,A,C)
        self.assertEqual(r['status'],'COMPONENT_EVIDENCE_INCOMPLETE')
        self.assertEqual(r['path_comparison']['status'],'DISTINCT_CORROBORATED_OBSERVED_ROOT_PATHS_ONLY')
        self.assertIsNone(r['left']['observed_component_id'])
        self.assertEqual(r['left']['uncorroborated_edges'],[[A,legacy]])
        self.assertEqual(compare_components(g,A,B)['path_comparison']['status'],'SAME_CORROBORATED_OBSERVED_ROOT_PATHS_ONLY')
        self.assertEqual(compare_components(g,A,legacy)['path_comparison']['status'],'REQUESTED_ROOT_PATH_EVIDENCE_INCOMPLETE')
        self.assertFalse(r['path_comparison']['write_authorized'])

    def test_missing_edge_on_requested_path_never_promoted(self):
        g=separate();g['edge_evidence'].clear()
        r=compare_components(g,B,C)
        self.assertEqual(r['path_comparison']['status'],'REQUESTED_ROOT_PATH_EVIDENCE_INCOMPLETE')
        self.assertEqual(r['left']['requested_root_path']['uncorroborated_path_edges'],[[A,B]])
        self.assertIsNone(r['left']['requested_root_path']['observed_root_id'])

    def test_ambiguous_other_branch_blocks_path(self):
        g=separate();legacy='e'*64
        g['components'][0]['files'].append(legacy)
        g['components'][0]['parent_candidates'][legacy]=[A,B]
        r=compare_components(g,A,C)
        self.assertEqual(r['left']['status'],'BLOCKED_COMPONENT_CONFLICT')
        self.assertEqual(r['path_comparison']['status'],'REQUESTED_ROOT_PATH_EVIDENCE_INCOMPLETE')

    def test_path_comparison_requires_two_loads(self):
        g=separate();g['capture_receipts'].pop(2)
        r=compare_components(g,B,C)
        self.assertEqual(r['path_comparison']['status'],'REQUESTED_ROOT_PATH_EVIDENCE_INCOMPLETE')
        self.assertEqual(r['left']['requested_root_path']['status'],'REQUESTED_PATH_LOAD_MISSING')

    def test_path_conflicting_receipt_remains_blocked(self):
        g=separate();g['capture_receipts'][-1]['receipt']['pid']=99
        self.assertEqual(compare_components(g,A,C)['path_comparison']['status'],'REQUESTED_ROOT_PATH_EVIDENCE_INCOMPLETE')

    def test_persistent_unanchored_sqlite_read_only(self):
        import sqlite3,tempfile
        from pathlib import Path
        from contextlib import closing
        from registro import create,new_career,register,BUILD
        from registro_observado import NAME,SCHEMA
        from auditar_ascendencia_observada import audit
        from diagnostico_sesion import encoded
        g=separate()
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
            r=compare_components(report['graph'],A,C)
            self.assertEqual(r['status'],'DISTINCT_CORROBORATED_OBSERVED_COMPONENTS_ONLY')
            self.assertIsNone(r['right']['registered_career_candidate'])
            self.assertEqual(before,[p.read_bytes() for p in paths])

if __name__=='__main__':unittest.main()
