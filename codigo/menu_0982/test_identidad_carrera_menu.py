import copy
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import test_beta as fixture_module
from identidad_carrera import CareerAdvisor, FLAGS, publishable_advice
from menu_bridge import StatePublisher
from lectura_guardado import FLAGS as DISK_FLAGS, SAVE_BUILD
from registro import sha_file


class MenuIdentity(unittest.TestCase):
    def setUp(self):
        self.f=fixture_module.Beta();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.ch=self.f.ch
    def advice(self,g,**kwargs):
        return dict(status='CAREER_CANDIDATE_ONLY',file_gate=g['status'],career_candidate=self.f.f.cid,**FLAGS,**kwargs)
    def test_candidate_published_but_no_planning_or_reservation(self):
        self.f.f.b.write_bytes(b'unknown')
        advisor=SimpleNamespace(inspect=lambda reg,folder,g,read:self.advice(g))
        result=self.f.go(career_advisor=advisor,extractor=lambda *a:self.fail('Unexpected extraction'))
        self.assertEqual(result['status'],'UNREGISTERED_POPULATION_CANDIDATE')
        self.assertEqual(result['career_identity_candidate']['status'],'CAREER_CANDIDATE_ONLY')
        self.assertNotIn('career',result);self.assertFalse(result['write_authorized']);self.assertEqual(self.f.reserved(),0)
        self.assertFalse(self.f.hp.exists())
    def test_failure_does_not_change_gate(self):
        self.f.f.b.write_bytes(b'unknown')
        advisor=SimpleNamespace(inspect=lambda *a:(_ for _ in ()).throw(ValueError('uncertain')))
        result=self.f.go(career_advisor=advisor)
        self.assertEqual(result['status'],'UNREGISTERED_POPULATION_CANDIDATE');self.assertNotIn('career_identity_candidate',result)
        self.assertEqual(self.f.reserved(),0)
    def test_reference_learned_then_name_only_recognized(self):
        # Actual legacy gate and actual advisory, with mock disk decoding.
        fixture=self.f.f
        def meta(path):
            sha=sha_file(path)[0];date=20270721 if path==fixture.a else 20280621
            return dict(sha=sha,date=date,build=SAVE_BUILD,words=dict(status='OPAQUE_WORDS_OBSERVED',word_at_36=55,word_at_46=1,**DISK_FLAGS))
        disk=SimpleNamespace(identity=meta)
        advisor=CareerAdvisor(lambda *a,**k:None,disk_factory=lambda trace:disk)
        self.f.go(career_advisor=advisor)
        self.assertIn(fixture.bh,advisor.references)
        fixture.snap['players'][0]['name']='Short variant'
        self.ch['loads']=2;fixture.snap['saves_loaded']=2
        r=self.f.go(career_advisor=advisor,extractor=lambda *a:self.fail('Unexpected extraction'))
        self.assertEqual(r['status'],'REGISTRY_CONFLICT')
        self.assertEqual(r['career_identity_candidate']['status'],'NAME_VARIANT_REGISTERED_POPULATION_CANDIDATE')
        self.assertEqual(r['career_identity_candidate']['checkpoint_candidate'],fixture.bh)
        self.assertFalse(r['write_authorized']);self.assertEqual(self.f.reserved(),1) # no new preview
    def test_optional_observer_reuses_ambiguous_advice(self):
        self.f.f.b.write_bytes(b'unknown')
        self.ch['observer_cursor']=dict(run='a'*32,seq=3)
        seen=[];calls=[]
        advisor=SimpleNamespace(inspect=lambda reg,folder,g,read:(calls.append(g['status']) or self.advice(g)))
        recorder=SimpleNamespace(wants=lambda g,ch:True,record=lambda reg,g,a,ch,guard:(guard(),seen.append(a)))
        r=self.f.go(career_advisor=advisor,observation_recorder=recorder,extractor=lambda *a:self.fail('Unexpected extraction'))
        self.assertEqual(calls,['UNREGISTERED_POPULATION_CANDIDATE']);self.assertEqual(len(seen),1)
        self.assertEqual(r['status'],'UNREGISTERED_POPULATION_CANDIDATE');self.assertFalse(r['write_authorized']);self.assertEqual(self.f.reserved(),0)
    def test_registered_observer_disabled_avoids_extra_read(self):
        advisor=SimpleNamespace(inspect=lambda *a:self.fail('Unexpected advisory'),remember=lambda *a:None)
        recorder=SimpleNamespace(wants=lambda g,ch:False,record=lambda *a:self.fail('Unexpected observation'))
        r=self.f.go(career_advisor=advisor,observation_recorder=recorder)
        self.assertEqual(r['status'],'KNOWN_STATE_READ_ONLY');self.assertFalse(r['write_authorized'])
    def test_registered_observer_error_does_not_change_gate(self):
        self.ch['observer_cursor']=dict(run='a'*32,seq=3);seen=[]
        advisor=SimpleNamespace(inspect=lambda reg,folder,g,read:self.advice(g),remember=lambda *a:None)
        def fail(*a):raise OSError('lock')
        recorder=SimpleNamespace(wants=lambda g,ch:True,record=fail,trace=lambda stage,**k:seen.append(stage))
        r=self.f.go(career_advisor=advisor,observation_recorder=recorder)
        self.assertEqual(seen,['automatic_observation_error']);self.assertEqual(r['status'],'KNOWN_STATE_READ_ONLY');self.assertFalse(r['write_authorized'])
    def test_advice_expiry_session_and_cursor(self):
        g=dict(status='REGISTRY_CONFLICT');ch=dict(self.ch,observer_cursor=dict(run='a'*32,seq=1))
        a=self.advice(g,pid=ch['pid'],nonce=ch['nonce'],loads=ch['loads'],observed_utc=100,observer_cursor=ch['observer_cursor'])
        self.assertTrue(publishable_advice(a,g['status'],ch,100))
        self.assertFalse(publishable_advice(a,g['status'],dict(ch,utc=281),281))
        self.assertFalse(publishable_advice(a,g['status'],dict(ch,loads=2),100))
        self.assertFalse(publishable_advice(a,g['status'],dict(ch,observer_cursor=dict(run='a'*32,seq=2)),100))
        self.assertFalse(publishable_advice(dict(a,write_authorized=True),g['status'],ch,100))
        p=StatePublisher(lambda _:None,clock=lambda:100);p.bind(ch)
        state=dict(g,career_identity_candidate=a)
        self.assertIn('career_identity_candidate',p.publish(state))
        p.bind(dict(ch,loads=2));self.assertNotIn('career_identity_candidate',p.publish(state))

if __name__=='__main__':unittest.main()
