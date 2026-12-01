import unittest, copy
from extraer_temporada import prepare,BUILD,verify_motor,age,date
from motor_equilibrio import run

def sample():
 p=dict(uid=1,reader=10,birth='2000-09-10',name='Test',ca=110,pa=130,team=100,position='ST')
 old=dict(build=BUILD,sha='a',game_date='2027-07-01',players=[dict(p,ca=105)])
 cur=dict(build=BUILD,sha='b',game_date='2028-06-21',players=[p],stats_count=1,warnings={},activity={10:[[28,2400]]},league=[dict(reader=10,team=100,slot=0,apps=28,rated=28,minutes=2400,rating=7.1,goals=10,assists=4,advanced={})],fixtures=[],injuries=[])
 import datetime as d
 for i in range(38):cur['fixtures'].append(dict(comp=7,season=2027,date=(d.date(2027,8,1)+d.timedelta(days=i*8)).isoformat(),home=100,away=101+i%6,played=True))
 return old,cur
class Tests(unittest.TestCase):
 def test_hash(self):verify_motor()
 def test_valid(self):
  a,b=sample();data,cal,m=prepare(a,b);self.assertEqual(len(data['rows']),1);x=data['rows'][0];self.assertEqual(x['start_ca'],105);self.assertEqual(x['age_start'],26);self.assertEqual(x['competition'],7);self.assertFalse(x['season_closed']);self.assertFalse(m['write_authorized']);self.assertFalse(cal[0]['closure_verified']);self.assertEqual(run(data)['rows'][0]['status'],'held_insufficient_comparison')
 def test_future(self):
  a,b=sample();b['fixtures'][-1]['played']=False;self.assertFalse(prepare(a,b)[0]['rows'])
 def test_ambiguous(self):
  a,b=sample();b['fixtures'] += [dict(f,comp=8) for f in b['fixtures']];self.assertFalse(prepare(a,b)[0]['rows'])
 def test_transfer(self):
  a,b=sample();b['league'] += [dict(b['league'][0],team=500)];self.assertFalse(prepare(a,b)[0]['rows'])
 def test_identity(self):
  a,b=sample();b['players'][0]['birth']='2000-09-11';self.assertRaises(ValueError,prepare,a,b)
 def test_duplicate(self):
  a,b=sample();b['players'] += copy.deepcopy(b['players']);self.assertRaises(ValueError,prepare,a,b)
 def test_short(self):
  a,b=sample();b['game_date']='2027-09-01';self.assertRaises(ValueError,prepare,a,b)
 def test_inactive(self):
  a,b=sample();b['league']=[];b['activity']={10:[[0,0]]};data,_,_=prepare(a,b);self.assertEqual(run(data)['inactivity'][0]['status'],'held_inactivity_unverified')
 def test_missing_activity(self):
  a,b=sample();b['league']=[];b['activity']={};self.assertFalse(prepare(a,b)[0]['inactivity_candidates'])
 def test_injury(self):
  a,b=sample();b['injuries']=[dict(reader=10,date='2028-01-01',severity='MAJOR')];self.assertTrue(prepare(a,b)[0]['rows'][0]['major_injury'])
 def test_wrong_team(self):
  a,b=sample();b['league'][0]['slot']=1;self.assertFalse(prepare(a,b)[0]['rows'])
 def test_age(self):self.assertEqual(age(date('2000-09-10'),date('2027-09-09')),26)
 def test_invalid_rating(self):
  a,b=sample();b['league'][0]['rating']=float('nan');self.assertFalse(prepare(a,b)[0]['rows'])
if __name__=='__main__':unittest.main()

class RegistryTests(unittest.TestCase):
 def db(self):
  import sqlite3
  c=sqlite3.connect(':memory:');c.executescript("CREATE TABLE career(id TEXT PRIMARY KEY,enabled INT); CREATE TABLE checkpoint(sha TEXT PRIMARY KEY,career TEXT,parent TEXT,date INT,count INT); INSERT INTO career VALUES('x',1); INSERT INTO checkpoint VALUES('a','x',NULL,20270701,1),('b','x','a',20280621,1); ");return c
 def test_archive_repeat(self):
  from registro_previa import archive
  a,b=sample();data,_,r=prepare(a,b);p=run(data)
  with self.db() as c:
   self.assertEqual(archive(c,'a','b',r,p),'PREVIEW_ARCHIVED');self.assertEqual(archive(c,'a','b',r,p),'PREVIEW_CACHED');self.assertEqual(c.execute('SELECT COUNT(*) FROM fresh_preview').fetchone()[0],1)
 def test_archive_wrong_branch(self):
  from registro_previa import archive
  a,b=sample();data,_,r=prepare(a,b)
  with self.db() as c:
   c.execute("UPDATE checkpoint SET parent=NULL WHERE sha='b'");self.assertRaises(ValueError,archive,c,'a','b',r,run(data))
 def test_archive_disabled(self):
  from registro_previa import archive
  a,b=sample();data,_,r=prepare(a,b)
  with self.db() as c:
   c.execute('UPDATE career SET enabled=0');self.assertRaises(ValueError,archive,c,'a','b',r,run(data))
