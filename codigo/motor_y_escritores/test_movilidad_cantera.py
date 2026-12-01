import unittest,datetime as dt
from movilidad_cantera import team_key,scope_links,identity_status,active_candidate,audit,isolated_previews

class MobilityTests(unittest.TestCase):
    def setUp(self):
        self.teams={1:[dict(club_uid=11,slot=0)],2:[dict(club_uid=22,slot=0)],3:[dict(club_uid=11,slot=1)],4:[dict(club_uid=44,slot=0)],5:[dict(club_uid=55,slot=0)]}
        self.members={1:{51},2:{51}};self.diag={51:dict(expected_teams=20)}
        self.p=dict(uid=1,reader=10,team=2,birth='2005-01-01',name='Test',ca=110,pa=150,position='MC')
        self.q=dict(self.p,reader=90,team=1,ca=105)
        self.r=dict(reader=10,team=1,slot=0,apps=30,rated=30,minutes=2500,rating=7.5,goals=8,assists=7)
        self.start=dt.date(2027,6,21);self.end=dt.date(2028,6,21)
    def candidate(self,p=None,q=None,r=None):
        return active_candidate(p or self.p,q or self.q,r or self.r,self.members,self.diag,set(),self.start,self.end)
    def runaudit(self,p=None,prev=None,rows=None,archive=None,base=None):
        old=dict(players=[self.q] if prev is None else prev,game_date=str(self.start));cur=dict(players=[p or self.p],game_date=str(self.end),league=[self.r] if rows is None else rows,injuries=[])
        return audit(old,cur,self.teams,self.teams,self.members,self.diag,archive or [],base or [])
    def test_links(self):self.assertEqual(scope_links(self.teams,self.members),{3:51})
    def test_ambiguous_link(self):self.assertEqual(scope_links(dict(self.teams,**{})|{3:[dict(club_uid=11,slot=1),dict(club_uid=22,slot=1)]},self.members),{})
    def test_link_not_other_club(self):self.assertIsNone(scope_links(self.teams,self.members).get(4))
    def test_identity_new(self):self.assertEqual(identity_status(self.p,{},set()),'new_uid_observed')
    def test_identity_unresolved(self):self.assertEqual(identity_status(self.p,{}, {1}),'baseline_unresolved')
    def test_identity_birth(self):self.assertEqual(identity_status(self.p,{1:dict(self.q,birth='2004-01-01')},{1}),'birth_conflict')
    def test_candidate(self):
        x=self.candidate();self.assertEqual((x['start_ca'],x['competition'],x['advanced_verified'],x['write_authorized']),(105,51,False,False))
    def test_outside_played(self):self.assertIsNone(self.candidate(r=dict(self.r,team=4)))
    def test_outside_current(self):self.assertIsNone(self.candidate(p=dict(self.p,team=4)))
    def test_slot(self):self.assertIsNone(self.candidate(r=dict(self.r,slot=1)))
    def test_minutes(self):self.assertIsNone(self.candidate(r=dict(self.r,minutes=4000)))
    def test_position(self):self.assertIsNone(self.candidate(q=dict(self.q,position='GK')))
    def test_mobility(self):
        a,b=self.runaudit();self.assertEqual(len(b),1);self.assertEqual(a['overlapping_flags']['other_scoped_team_activity_not_confirmed_loan'],1);self.assertFalse(a['examples']['isolated_mobility_preview_candidate'][0]['loan_verified'])
    def test_multiple(self):
        a,b=self.runaudit(rows=[self.r,dict(self.r,team=2)]);self.assertEqual(b,[]);self.assertEqual(a['overlapping_flags']['multiple_active_league_rows_held'],1)
    def test_archive_overlap(self):
        a,b=self.runaudit(archive=[dict(self.r,year=2027,comp=51)]);self.assertEqual(b,[]);self.assertEqual(a['overlapping_flags']['archive_overlap_held'],1)
    def test_existing(self):self.assertEqual(self.runaudit(base=[dict(uid=1)])[1],[])
    def test_young_new(self):
        a,b=self.runaudit(p=dict(self.p,birth='2010-01-01'),prev=[]);self.assertEqual(b,[]);self.assertEqual(a['overlapping_flags']['young_new_uid_not_confirmed_regen'],1)
    def test_linked_audit_only(self):
        a,b=self.runaudit(p=dict(self.p,team=3));self.assertEqual(b,[]);self.assertEqual(a['roster_categories']['linked_nonregular_slot'],1)
    def test_outside_audit_only(self):
        a,b=self.runaudit(p=dict(self.p,team=4));self.assertEqual(b,[]);self.assertEqual(a['roster_categories']['outside_roster_scoped_activity'],1)
    def test_no_peers(self):self.assertEqual(isolated_previews([],[self.candidate()])['evaluated'],0)
    def test_duplicate(self):
        x=self.candidate();self.assertRaises(ValueError,isolated_previews,[x],[x])
    def test_isolated_preview(self):
        x=self.candidate();base=[dict(x,uid=100+i,league_rating=6.7,league_minutes=2500,league_matches=30) for i in range(45)]
        out=isolated_previews(base,[x]);self.assertEqual(out['evaluated'],1);self.assertEqual(out['existing_proposals_modified'],0);self.assertFalse(out['examples'][0]['write_authorized'])
    def test_unverified_linked_slot_aggregate_only(self):
        a,b=self.runaudit(p=dict(self.p,team=3),rows=[])
        self.assertEqual(b,[]);self.assertEqual(a['overlapping_flags']['linked_slot_without_male_league_evidence'],1);self.assertEqual(a['examples'],{})
