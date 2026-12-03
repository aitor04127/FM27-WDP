import hashlib
import unittest
from auditar_continuidad_residente import assess
from diagnostico_sesion import encoded
from registro_observado import FLAGS

A,B='a'*64,'b'*64
P='c'*64


def entry(sha,op,seq,run='1'*32,pid=10,nonce='a'*32,time=100,origin='MENU_MULTIFACTOR_READ_ONLY'):
    r=dict(schema=1,scope='observed_capture_provenance_only',sha=sha,profile_digest=P,origin=origin,operation=op,run=run,seq=seq,request_seq=seq-1,pid=pid,nonce=nonce,loads=1,captured_utc=time,**FLAGS)
    return dict(sha=sha,digest=hashlib.sha256(encoded(r)).hexdigest(),receipt=r)


def graph():
    return dict(components=[dict(files=[A,B],issues=[],career_candidate='career',parent_candidates={B:[A]})],
                context_references=[dict(sha=s,digest=P,first_utc=1,last_utc=1000) for s in (A,B)],
                capture_receipts=[entry(A,'LOAD',3),entry(B,'SAVE',5,time=200),entry(B,'LOAD',3,run='2'*32,pid=20,nonce='b'*32,time=300)],
                edge_evidence=[dict(source=A,destination=B,run='1'*32,seq=5)])


class ResidentContinuity(unittest.TestCase):
    def test_complete(self):
        r=assess(graph(),A,B);self.assertEqual(r['status'],'RESIDENT_TRANSITION_AND_RESTART_CORROBORATED_ONLY');self.assertTrue(all(r['checks'].values()));self.assertFalse(r['native_lineage_verified']);self.assertFalse(r['write_authorized'])
    def test_cli_not_automatic(self):
        g=graph();g['capture_receipts'][1]=entry(B,'SAVE',5,time=200,origin='CLI_MULTIFACTOR_READ_ONLY');self.assertEqual(assess(g,A,B)['status'],'RESIDENT_SAVE_NOT_CORROBORATED')
    def test_restart_same_process_not_enough(self):
        g=graph();g['capture_receipts'][2]=entry(B,'LOAD',7,time=300);self.assertEqual(assess(g,A,B)['status'],'RESIDENT_SAVE_CORROBORATED_ONLY')
    def test_edge_must_match_event(self):
        g=graph();g['edge_evidence'][0]['seq']=9;self.assertEqual(assess(g,A,B)['status'],'RESIDENT_SAVE_NOT_CORROBORATED')
    def test_conflicting_parent(self):
        g=graph();g['components'][0]['parent_candidates'][B]=[A,'d'*64];self.assertEqual(assess(g,A,B)['status'],'DESTINATION_PARENT_NOT_CORROBORATED')
    def test_conflicting_cursor(self):
        g=graph();g['capture_receipts'].append(entry(B,'LOAD',3));self.assertEqual(assess(g,A,B)['status'],'BLOCKED_RECEIPT_CONFLICT')
    def test_tamper(self):
        g=graph();g['capture_receipts'][1]['receipt']['origin']='CLI_MULTIFACTOR_READ_ONLY';self.assertEqual(assess(g,A,B)['status'],'BLOCKED_RECEIPT_CONFLICT')
    def test_missing_profile(self):
        g=graph();g['context_references'].pop();self.assertEqual(assess(g,A,B)['status'],'BLOCKED_RECEIPT_CONFLICT')
    def test_source_since(self):
        self.assertEqual(assess(graph(),A,since=101)['status'],'SOURCE_AUTOMATIC_LOAD_MISSING');self.assertEqual(assess(graph(),A,since=99)['status'],'SOURCE_AUTOMATIC_LOAD_CORROBORATED')
    def test_unanchored(self):
        g=graph();g['components'][0]['career_candidate']=None;self.assertEqual(assess(g,A,B)['status'],'SOURCE_NOT_ANCHORED_OR_CONFLICT')

    def test_receipt_reported_independently_of_parent(self):
        g=graph();g['components'][0]['parent_candidates']={}
        r=assess(g,A,B)
        self.assertEqual(r['status'],'DESTINATION_PARENT_NOT_CORROBORATED')
        self.assertTrue(r['checks']['destination_automatic_save'])
        self.assertFalse(r['checks']['observed_parent'])
        self.assertFalse(r['write_authorized'])
