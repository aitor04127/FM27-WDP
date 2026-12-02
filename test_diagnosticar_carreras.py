import unittest
from copy import deepcopy
from diagnosticar_carreras import compare,summarize,FLAGS,SAVE_BUILD

class BatchIdentity(unittest.TestCase):
    def setUp(self):
        self.a=dict(file='a.fm',sha='a'*64,game_date='2027-06-21',build=SAVE_BUILD,
                    words=dict(status='OPAQUE_WORDS_OBSERVED',word_at_36=123,word_at_46=5,**FLAGS),settings=[])
        self.b=deepcopy(self.a);self.b.update(file='b.fm',sha='b'*64,game_date='2028-06-21')
        self.b['words']['word_at_46']=9
    def check(self,status):
        r=compare(self.a,self.b);self.assertEqual(r['status'],status)
        for k,v in FLAGS.items():self.assertEqual(r[k],v)
        self.assertFalse(r['registration_authorized']);return r
    def test_year(self):
        r=self.check('SAME_CANDIDATE_WORD_NOT_LINEAGE');self.assertEqual(r['date_delta_days'],366);self.assertEqual(r['word_at_46_delta'],4)
    def test_different(self):
        self.b['words']['word_at_36']=124;self.check('CANDIDATE_WORD_DIFFERS')
    def test_unsupported(self):
        self.b['build']='other';self.check('UNSUPPORTED_IDENTITY_LAYOUT')
    def test_missing_word(self):
        del self.b['words']['word_at_46'];self.check('UNSUPPORTED_IDENTITY_LAYOUT')
    def test_invalid_word(self):
        self.b['words']['word_at_36']=True;self.check('UNSUPPORTED_IDENTITY_LAYOUT')
    def test_equal_hash(self):
        self.b=deepcopy(self.a);self.b['file']='copy.fm';self.check('EXACT_FILE_BYTES')
    def test_inconsistent_hash(self):
        self.b['sha']=self.a['sha'];self.check('INCONSISTENT_SAME_DIGEST')
    def test_zero(self):
        self.a['words']['word_at_36']=self.b['words']['word_at_36']=0;self.check('ZERO_WORD_NOT_EVIDENCE')
    def test_fork(self):
        self.b['game_date']=self.a['game_date'];self.b['words']['word_at_46']=5;self.check('SAME_CANDIDATE_WORD_NOT_LINEAGE')
    def test_batch(self):
        c=deepcopy(self.b);c['sha']='c'*64;c['words']['word_at_36']=125
        r=summarize([self.a,self.b,c]);self.assertEqual(r['counts'],{'SAME_CANDIDATE_WORD_NOT_LINEAGE':1,'CANDIDATE_WORD_DIFFERS':2});self.assertFalse(r['write_authorized'])
    def test_one(self):
        with self.assertRaises(ValueError):summarize([self.a])
