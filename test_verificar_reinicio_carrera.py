import unittest
from copy import deepcopy
from verificar_reinicio_carrera import evaluate
from diagnosticar_carreras import FLAGS,SAVE_BUILD

class RestartEvidence(unittest.TestCase):
    def setUp(self):
        self.a=dict(file='a2.fm',sha='a'*64,game_date='2026-07-13',build=SAVE_BUILD,
                    words=dict(status='OPAQUE_WORDS_OBSERVED',word_at_36=123,word_at_46=2,**FLAGS),settings=[])
        self.b=deepcopy(self.a);self.b.update(file='restart.fm',sha='b'*64)
        self.c=deepcopy(self.a);self.c.update(file='branch.fm',sha='c'*64,game_date='2026-07-14')
        self.d=deepcopy(self.a);self.d.update(file='control.fm',sha='d'*64);self.d['words']['word_at_36']=124
    def check(self,expected):
        r=evaluate(self.a,self.b,self.c,self.d);self.assertEqual(r['status'],expected)
        for k,v in FLAGS.items():self.assertEqual(r[k],v)
        self.assertFalse(r['procedure_independently_verified']);self.assertFalse(r['registration_authorized']);return r
    def test_controlled(self):self.check('CONSISTENT_WITH_REPORTED_EXPERIMENT')
    def test_collision(self):self.d['words']['word_at_36']=123;self.check('HOLD_EXPERIMENT_NOT_CONCLUSIVE')
    def test_restart_changed(self):self.b['words']['word_at_36']=999;self.check('HOLD_EXPERIMENT_NOT_CONCLUSIVE')
    def test_branch_date(self):self.c['game_date']=self.a['game_date'];self.check('HOLD_EXPERIMENT_NOT_CONCLUSIVE')
    def test_duplicate(self):self.b['sha']=self.a['sha'];self.check('HOLD_EXPERIMENT_NOT_CONCLUSIVE')
    def test_settings(self):self.b['settings']=[{'changed':True}];self.check('HOLD_EXPERIMENT_NOT_CONCLUSIVE')
