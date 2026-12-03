import copy
import json
import sqlite3
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import recuperar_persistencia_deportiva as r
from beta_copia_girona import parse_result_input
from test_registro_diario_nativo import data
from transaccion_anual import native_digest
from persistencia_anual import SAVE_BUILD

class Recover(unittest.TestCase):
    def test_dragged_path_is_literal(self):
        path=r'C:\Users\aitor\Documents\Football Manager 27\result.fm'
        for raw in (path, '"'+path+'"', "& '"+path+"'", '& "'+path+'"'):
            self.assertEqual(parse_result_input(raw),Path(path))

    def scenario(self, *, bad_disk=False, bad_reload=False, missing_result=False, bad_report=False, prior_loads=0, resume=False, wrong_sha=False, no_new_load=False, bad_initial=False, observed_loads=None, transient_reload=False, unstable_reload=False):
        p,pre,j=data();
        with tempfile.TemporaryDirectory() as td, ExitStack() as stack:
            root=Path(td);work=root/'ensayo_2028';work.mkdir();folder=root/'plugin';folder.mkdir();saves=root/'games';saves.mkdir()
            base=saves/'GIRONA_TEST_MUNDIAL_v086.fm';cur=saves/'GIRONA_TEST_2028v086.fm';dest=saves/r.SPORTS_COPY_NAME;result=saves/r.SPORTS_RESULT_NAME;exe=folder/'fmlibre-probe.exe'
            for path,content in ((base,b'base'),(cur,b'original'),(dest,b'original'),(result,b'result'),(exe,b'reader')):path.write_bytes(content)
            sha=lambda path:r.w.sha_file(path)[0]
            p['checkpoint']=sha(cur);p.pop('plan_sha');p['plan_sha']=native_digest(p);pre['plan_sha']=p['plan_sha'];j[0].update(plan_sha=p['plan_sha'],checkpoint=p['checkpoint']);j[-1]['plan_sha']=p['plan_sha']
            for key,val in (('plan.json',p),('preflight.json',pre)):r.save_json(work/key,val)
            (work/'native.jsonl').write_text('\n'.join(map(json.dumps,j)))
            r.save_json(folder/'menu_config.json',dict(probe=str(exe),saves=str(saves)))
            reg=stack.enter_context(r.closing(sqlite3.connect(folder/'carreras.sqlite3')));reg.executescript('CREATE TABLE career(id,enabled); CREATE TABLE checkpoint(sha,career,parent,date,build,count);')
            reg.execute('INSERT INTO career VALUES(?,1)',(p['career'],));reg.execute('INSERT INTO checkpoint VALUES(?,?,?,?,?,?)',(p['checkpoint'],p['career'],None,p['date'],p['build'],3));reg.commit()
            ledger_path=root/'registered_copy_cycles.sqlite3'
            with r.closing(r.CopyCycleLedger(ledger_path)) as l:l.reserve(p,pre,reg);l.record_journal(p,j)
            out=root/'WDP_deportiva_nativa_test';out.mkdir()
            report=dict(r.b.FLAGS,tool='WDP native sports copy trial',status='HELD_PENDING_PERSISTENCE',stage='held',writer_started=True,game_writes=3,plan_sha=p['plan_sha'],checkpoint=p['checkpoint'],copy=str(dest),error='[WinError 123]',ledger={'status':'HELD_PENDING_PERSISTENCE'})
            if bad_report:report['game_writes']=0
            r.save_json(out/'report.json',report)
            if missing_result:result.unlink()
            key=dict(pid=1,nonce='a'*32,loads=p['loads']+prior_loads)
            def read(path):
                if path.name=='menu_sesion.json':return key.copy()
                return json.loads(path.read_text())
            post_reads=0
            def probe(*args):
                nonlocal post_reads
                s=dict(schema=1,build=p['build'],game_date=p['date'],saves_loaded=key['loads'],players=copy.deepcopy(p['baseline']))
                for x in s['players']:x['potentialAbility']=151
                if key['loads']>p['loads']+prior_loads:
                    post_reads+=1
                    if transient_reload and post_reads<=2:s['players'][0]['potentialAbility']=150
                    if unstable_reload and post_reads%2:s['players'][0]['name']='transient'
                if bad_initial or (bad_reload and key['loads']>p['loads']+prior_loads):s['players'][0]['potentialAbility']=150
                return s
            def decode(path):return dict(sha=sha(path),build=SAVE_BUILD,game_date='2031-06-25',warnings={},players=[dict(uid=i,birth='2000-01-01',ca=100,pa=150 if path==cur or bad_disk else 151,reader=i) for i in range(1,4)])
            def reload(*args):
                if not no_new_load:key.update(nonce='b'*32,loads=key['loads']+1)
            for obj,name,val in ((r,'os',SimpleNamespace(name='nt')),(r.b,'check_sports_plan',lambda p:p),(r.w.pf,'BASE',sha(base)),(r.w.pf,'CURRENT',sha(cur)),(r.w.pf,'READER_SHA',sha(exe)),(r.w.pf,'read',read),(r.w,'challenge_valid',lambda *a:True),(r.w,'single_game',lambda *a:True),(r.w,'probe',probe),(r.w,'same',lambda a,b:a==b),(r,'disk_read',decode),(r,'confirm',reload),(r.time,'sleep',lambda _:None)):
                stack.enter_context(patch.object(obj,name,val))
            kwargs=dict(audited_result_sha=('0'*64 if wrong_sha else sha(result)) if resume else None,observed_loads=observed_loads)
            if bad_disk or bad_reload or missing_result or bad_report or wrong_sha or no_new_load or bad_initial or unstable_reload or (prior_loads!=int(resume) if observed_loads is None else not resume or observed_loads!=key['loads'] or observed_loads<=p['loads']):
                with self.assertRaises((ValueError,OSError)):r.run(folder,root,root,**kwargs)
                state='HELD_PENDING_PERSISTENCE'
            else:
                proof=r.run(folder,root,root,**kwargs);self.assertEqual(proof['status'],'SPORTS_COPY_PERSISTENCE_VERIFIED');self.assertTrue(proof['duplicate_blocked']);self.assertEqual(proof['game_writes'],0);state='COPY_VERIFIED'
                self.assertEqual(proof['prior_reload_recovery'],resume)
                self.assertEqual(proof['observed_loads_after'],p['loads']+prior_loads+1)
            with r.closing(sqlite3.connect(ledger_path)) as c:self.assertEqual(c.execute('SELECT state FROM registered_copy_cycles').fetchone()[0],state)
            self.assertEqual(cur.read_bytes(),b'original');self.assertEqual(dest.read_bytes(),b'original')
    def test_resume_existing_reservation(self):self.scenario()
    def test_wrong_disk_stays_pending(self):self.scenario(bad_disk=True)
    def test_wrong_reload_stays_pending(self):self.scenario(bad_reload=True)
    def test_missing_result_stays_pending(self):self.scenario(missing_result=True)
    def test_wrong_report_stays_pending(self):self.scenario(bad_report=True)

    def test_resume_after_one_prior_reload(self):self.scenario(prior_loads=1,resume=True)
    def test_prior_reload_without_explicit_mode_blocks(self):self.scenario(prior_loads=1)
    def test_resume_after_two_prior_loads_blocks(self):self.scenario(prior_loads=2,resume=True)
    def test_resume_requires_prior_load(self):self.scenario(resume=True)
    def test_resume_wrong_disk_sha_blocks(self):self.scenario(prior_loads=1,resume=True,wrong_sha=True)
    def test_resume_requires_new_load(self):self.scenario(prior_loads=1,resume=True,no_new_load=True)
    def test_resume_rejects_bad_initial_population(self):self.scenario(prior_loads=1,resume=True,bad_initial=True)
    def test_resume_rejects_bad_reloaded_population(self):self.scenario(prior_loads=1,resume=True,bad_reload=True)

    def test_explicit_later_observed_load(self):self.scenario(prior_loads=2,resume=True,observed_loads=3)
    def test_explicit_wrong_count_blocks(self):self.scenario(prior_loads=2,resume=True,observed_loads=4)
    def test_explicit_count_requires_sha(self):self.scenario(prior_loads=2,observed_loads=3)
    def test_explicit_count_must_be_later(self):self.scenario(resume=True,observed_loads=1)
    def test_transient_reload_recovers_only_when_exact(self):self.scenario(prior_loads=2,resume=True,observed_loads=3,transient_reload=True)
    def test_unstable_full_readback_stays_pending(self):self.scenario(prior_loads=2,resume=True,observed_loads=3,unstable_reload=True)
    def test_later_reload_wrong_pa_stays_pending(self):self.scenario(prior_loads=2,resume=True,observed_loads=3,bad_reload=True)
