import copy, unittest
import test_coordinador_temporada as fixtures
from identificar_guardado import match_registry, inventory
from registro import sha_file

class Matching(unittest.TestCase):
 def setUp(self):
  self.f=fixtures.TestWorker();self.f.setUp();self.addCleanup(self.f.doCleanups)
 def header(self,p):return 20270721 if p.name=='old.fm' else 20280621
 def decoded(self,p):return dict(sha=sha_file(p)[0],date=20280621,build='27.1.1+2511875',rows=[dict(index=1,uid=1,birth=20000101,ca=110,pa=130,name='Test')])
 def go(self,**kw):return match_registry(self.f.reg,self.f.folder,kw.pop('read',self.f.read),decode_file=kw.pop('decode_file',self.decoded),read_header=kw.pop('read_header',self.header),**kw)
 def test_name_priority_does_not_skip_other_files(self):
  from eventos_guardado import name_hash
  extra=self.f.folder/'different.fm';extra.write_bytes(b'different');order=[]
  def d(p):order.append(p.name);return self.decoded(p)
  r=self.go(decode_file=d,preferred_name=name_hash(extra.name))
  self.assertEqual(order[0],extra.name);self.assertEqual(len(order),2)
  self.assertEqual(r['status'],'AMBIGUOUS_SAVED_POPULATION');self.assertFalse(r['write_authorized'])
  self.assertEqual(r,self.go())


 def test_match(self):
  r=self.go();self.assertEqual(r['status'],'REGISTERED_POPULATION_CANDIDATE');self.assertEqual(r['checkpoint'],self.f.bh);self.assertFalse(r['native_save_identity_verified']);self.assertFalse(r['registration_authorized']);self.assertFalse(r['write_authorized'])
 def test_alias(self):
  (self.f.folder/'copy.fm').write_bytes(b'new');r=self.go();self.assertEqual(r['status'],'REGISTERED_POPULATION_CANDIDATE');self.assertEqual(len(r['candidates'][0]['aliases']),2)
 def test_ambiguous(self):
  (self.f.folder/'different.fm').write_bytes(b'different');self.assertEqual(self.go()['status'],'AMBIGUOUS_SAVED_POPULATION')
 def test_real_restart_ambiguity_shape(self):
  from lectura_guardado import FLAGS
  (self.f.folder/'different.fm').write_bytes(b'different')
  def d(p):
   x=self.decoded(p);x['words']=dict(status='OPAQUE_WORDS_OBSERVED',word_at_36=9694864,word_at_46=2 if p.name!='different.fm' else 3,**FLAGS);return x
  r=self.go(decode_file=d);self.assertEqual(r['status'],'AMBIGUOUS_SAVED_POPULATION');self.assertEqual(r['disk_identity_relation'],'SHARED_CANDIDATE_WORD');self.assertFalse(r['write_authorized']);self.assertNotIn('checkpoint',r)
 def test_distinct_words_do_not_resolve_live_identity(self):
  from lectura_guardado import FLAGS
  (self.f.folder/'different.fm').write_bytes(b'different')
  def d(p):
   x=self.decoded(p);x['words']=dict(status='OPAQUE_WORDS_OBSERVED',word_at_36=1 if p.name!='different.fm' else 2,word_at_46=2,**FLAGS);return x
  r=self.go(decode_file=d);self.assertEqual(r['disk_identity_relation'],'DISTINCT_CANDIDATE_WORDS');self.assertEqual(r['status'],'AMBIGUOUS_SAVED_POPULATION')
 def test_missing_word_is_not_common_identity(self):
  (self.f.folder/'different.fm').write_bytes(b'different');self.assertEqual(self.go()['disk_identity_relation'],'UNKNOWN')
 def test_unknown(self):
  self.f.b.write_bytes(b'unknown');self.assertEqual(self.go()['status'],'UNREGISTERED_POPULATION_CANDIDATE');self.assertEqual(self.f.reg.execute('select count(*) from checkpoint').fetchone()[0],2)
 def test_same_day_mismatch(self):
  (self.f.folder/'different.fm').write_bytes(b'different')
  def d(p):
   x=self.decoded(p)
   if p.name=='different.fm':x['rows'][0]['pa']=131
   return x
  self.assertEqual(self.go(decode_file=d)['status'],'REGISTERED_POPULATION_CANDIDATE')
 def extra(self,rows):
  (self.f.folder/'different.fm').write_bytes(b'different')
  def d(p):
   x=self.decoded(p)
   if p.name=='different.fm':x['rows']=rows(copy.deepcopy(x['rows']))
   return x
  return self.go(decode_file=d)
 def test_different_count_with_contradiction(self):
  def rows(r):
   r[0]['pa']=131;r.append(dict(index=2,uid=None,birth=None,ca=None,pa=None,name=None));return r
  result=self.extra(rows)
  self.assertEqual(result['status'],'REGISTERED_POPULATION_CANDIDATE')
  self.assertEqual(result['exclusions'][0]['contradictions'],1)
  self.assertFalse(result['write_authorized'])
 def test_different_count_without_contradiction(self):
  self.assertEqual(self.extra(lambda r:r+[dict(index=2,uid=None,birth=None,ca=None,pa=None,name=None)])['status'],'UNRESOLVED_FILES')
 def test_empty_decode(self):
  self.assertEqual(self.extra(lambda r:[])['status'],'UNRESOLVED_FILES')
 def test_bad_index_cannot_exclude(self):
  def rows(r):
   r[0]['pa']=131;return r+[dict(index=1,uid=None,birth=None,ca=None,pa=None,name=None)]
  self.assertEqual(self.extra(rows)['status'],'UNRESOLVED_FILES')
 def test_bad_pa_cannot_exclude(self):
  def rows(r):r[0]['pa']=201;return r
  self.assertEqual(self.extra(rows)['status'],'UNRESOLVED_FILES')
 def test_missing_uid_alone_cannot_exclude_short_decode(self):
  def rows(r):r[0]['uid']=2;return r+[dict(index=2,uid=None,birth=None,ca=None,pa=None,name=None)]
  self.assertEqual(self.extra(rows)['status'],'UNRESOLVED_FILES')
 def test_missing_identity(self):
  def d(p):
   x=self.decoded(p);x['rows'][0]['birth']=None;return x
  self.assertEqual(self.go(decode_file=d)['status'],'UNRESOLVED_FILES')
 def test_bad_header(self):
  def h(p):raise ValueError('unknown header')
  self.assertEqual(self.go(read_header=h)['status'],'UNRESOLVED_FILES')
 def test_changed_during_read(self):
  def d(p):
   x=self.decoded(p);self.f.a.write_bytes(b'newer');return x
  result=self.go(decode_file=d)
  self.assertEqual(result['status'],'STATE_OR_FILES_CHANGED')
  self.assertEqual(len(result['differences']['files']),2)
  self.assertFalse(result['write_authorized'])
 def test_load_changed(self):
  def read():
   x=self.f.read();x['saves_loaded']=self.f.reads;return x
  result=self.go(read=read)
  self.assertEqual(result['status'],'STATE_OR_FILES_CHANGED')
  self.assertEqual(result['differences']['metadata'],['saves_loaded'])
  self.assertEqual(result['differences']['files'],[])
 def test_player_detail_changed(self):
  def read():
   x=copy.deepcopy(self.f.read());x['players'][0]['diagnostic']=self.f.reads;return x
  result=self.go(read=read)
  self.assertEqual(result['status'],'STATE_OR_FILES_CHANGED')
  self.assertEqual(result['differences']['player_fields'],{'diagnostic':1})
  self.assertFalse(result['write_authorized'])
 def test_no_match(self):
  self.f.snap['players'][0]['potentialAbility']=131;self.assertEqual(self.go()['status'],'NO_SAVED_POPULATION_MATCH')
 def test_registered_duplicate_population_missing_other_file(self):
  from registro import register,BUILD
  ck=self.f.reg.execute('select * from checkpoint where sha=?',(self.f.bh,)).fetchone()
  register(self.f.reg,'f'*64,ck['career'],ck['sha'],ck['date'],BUILD,'Previous','explicit_descendant',ck['population'],ck['count'])
  r=self.go();self.assertEqual(r['status'],'AMBIGUOUS_SAVED_POPULATION');self.assertTrue(r['registry_population_ambiguous']);self.assertEqual(len(r['candidates']),1);self.assertNotIn('checkpoint',r);self.assertFalse(r['write_authorized'])
 def test_registry_conflict(self):
  self.f.reg.execute('update checkpoint set population=? where sha=?',('f'*64,self.f.bh));self.f.reg.commit();self.assertEqual(self.go()['status'],'REGISTRY_CONFLICT')


class GuardedCoordinator(unittest.TestCase):
 header=Matching.header
 decoded=Matching.decoded
 def setUp(self):
  Matching.setUp(self)
  from registro_anual import open_ledger
  self.ledger=open_ledger(self.f.root/'annual.sqlite3');self.addCleanup(self.ledger.close)
 def cycle(self,extractor=None):
  from identificar_guardado import make_guard
  from puente_temporada import cycle
  ch=dict(schema=1,pid=1,nonce='a'*32,loads=1,utc=100)
  return cycle(self.f.reg,self.f.cache,self.ledger,self.f.folder,self.f.w,self.f.read,lambda:ch,lambda p:True,extractor=extractor or self.f.extract,clock=lambda:100,file_guard=make_guard(self.f.reg,self.f.folder,decode_file=self.decoded,read_header=self.header))
 def reservations(self):return self.ledger.execute('select count(*) from annual_preview').fetchone()[0]
 def test_valid_gate(self):
  r=self.cycle();self.assertEqual(r['status'],'PREVIEW_READY');self.assertEqual(self.reservations(),1);self.assertEqual(self.cycle()['status'],'PREVIEW_CACHED');self.assertEqual(self.reservations(),1)
 def test_block_before_extraction(self):
  (self.f.folder/'other.fm').write_bytes(b'another');self.assertEqual(self.cycle()['status'],'AMBIGUOUS_SAVED_POPULATION');self.assertEqual(self.f.count,0);self.assertEqual(self.reservations(),0)
 def test_new_file_during_extraction(self):
  def e(a,b):
   (self.f.folder/'other.fm').write_bytes(b'another');return self.f.extract(a,b)
  self.assertEqual(self.cycle(e)['status'],'FILE_GATE_CHANGED');self.assertEqual(self.reservations(),0)

if __name__=='__main__':unittest.main()
