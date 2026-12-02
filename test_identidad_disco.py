import unittest
from copy import deepcopy
from diagnosticar_identidad_disco import compare_decoded,opaque_words,SAVE_BUILD,PREFIX,BETWEEN,FLAGS
class Evidence(unittest.TestCase):
    def sample(self):
        return dict(sha='a'*64,date=20260713,build=SAVE_BUILD,warnings={},rows=[dict(index=1,uid=100,birth=20000101,ca=90,pa=110,name='Example'),dict(index=2,uid=101,birth=20020101,ca=80,pa=100,name='Example 2')])
    def test_equal_different_hash(self):
        a=self.sample();b=deepcopy(a);b['sha']='b'*64;r=compare_decoded(a,b)
        self.assertEqual(r['status'],'EXACT_DECODED_POPULATION');self.assertTrue(all(r[k]==v for k,v in FLAGS.items()))
    def test_contradiction(self):
        a=self.sample();b=deepcopy(a);b['rows'][0]['pa']=111
        self.assertEqual(compare_decoded(a,b)['contradictions'],1)
    def test_missing_uid(self):
        a=self.sample();b=deepcopy(a);b['rows'][0]['uid']=None
        self.assertEqual(compare_decoded(a,b)['status'],'POPULATION_NOT_FULLY_EQUIVALENT')
    def test_short_population(self):
        a=self.sample();b=deepcopy(a);b['rows'].pop()
        self.assertEqual(compare_decoded(a,b)['status'],'POPULATION_NOT_FULLY_EQUIVALENT')
    def test_duplicate_uid(self):
        a=self.sample();b=deepcopy(a);b['rows'][1]['uid']=100
        with self.assertRaises(ValueError):compare_decoded(a,b)
    def test_duplicate_index(self):
        a=self.sample();b=deepcopy(a);b['rows'][1]['index']=1
        with self.assertRaises(ValueError):compare_decoded(a,b)
    def test_wrong_date(self):
        a=self.sample();b=deepcopy(a);b['date']=20260714
        self.assertNotEqual(compare_decoded(a,b)['status'],'EXACT_DECODED_POPULATION')
    def test_bad_ability(self):
        a=self.sample();b=deepcopy(a);b['rows'][0]['pa']=1
        with self.assertRaises(ValueError):compare_decoded(a,b)
    def raw(self):return PREFIX+(123).to_bytes(4,'little')+BETWEEN+(2).to_bytes(4,'little')+bytes(7309)
    def test_words(self):
        r=opaque_words(self.raw(),SAVE_BUILD);self.assertEqual((r['word_at_36'],r['word_at_46']),(123,2));self.assertTrue(all(r[k]==v for k,v in FLAGS.items()))
    def test_valid_candidate(self):
        from lectura_guardado import candidate_word
        self.assertEqual(candidate_word(opaque_words(self.raw(),SAVE_BUILD)),123)
    def test_zero_bool_and_out_of_range_candidate(self):
        from lectura_guardado import candidate_word
        for x in (0,True,-1,2**32,'123'):
            self.assertIsNone(candidate_word(dict(opaque_words(self.raw(),SAVE_BUILD),word_at_36=x)))
    def test_invalid_counter_or_flags(self):
        from lectura_guardado import candidate_word
        r=opaque_words(self.raw(),SAVE_BUILD)
        for fields in (dict(word_at_46=True),dict(word_at_46=-1),dict(write_authorized=True),dict(game_writes=False),dict(native_lineage_verified=0)):
            self.assertIsNone(candidate_word(dict(r,**fields)))
    def test_unknown_candidate_layout(self):
        from lectura_guardado import candidate_word
        self.assertIsNone(candidate_word(opaque_words(self.raw(),'other')))
        self.assertIsNone(candidate_word(None))
    def test_unsupported_layout(self):
        for raw,build in [(self.raw()[:-1],SAVE_BUILD),(b'X'+self.raw()[1:],SAVE_BUILD),(self.raw(),'other')]:
            self.assertEqual(opaque_words(raw,build)['status'],'LAYOUT_NOT_RECOGNIZED')
if __name__=='__main__':unittest.main()
