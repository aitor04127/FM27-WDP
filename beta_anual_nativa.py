"""One supervised native integration of the 13 Girona sports proposals.
Separate experimental ledger, no installation or production authorization.
"""
import argparse
import os
import sqlite3
import time
from contextlib import closing
from pathlib import Path
import preflight_carrera as w
from beta_deportiva import SAMPLE, CALENDAR, load
from ensayar_beta_anual import beta_changes
from contrato_nativo_anual import compact_plan
from registro_diario_nativo import checked_plan
from registro_copia_anual import CopyCycleLedger, lineage
from transaccion_anual import native_digest, ordered
from registro import identify
from beta_copia_girona import trial, confirm, save_json

TARGET_SHA = '9d87bce611f1bf7d5d9175b484847c5329a6573f620b44b7fa2843f6a1d61bcd'
NATIVE_COUNT = 64327
HISTORICAL_AFTER_SHA = "064d90f4bd6400e58f103794ab71b1faa430481cb0f41c61e8f5cdaefe6ba2b8"
HISTORICAL_INTENTS = w.pf.MOTOR/"native_source/crates/wdp-annual-preflight/fixtures/historical_pa_intents.json"
FLAGS = dict(write_authorized=False, permanent_write_authorized=False,
             native_save_identity_verified=False, production_eligible=False, game_writes=0)


def check_sports_plan(plan):
    checked_plan(plan)
    w.require((plan['career'],plan['checkpoint'],plan['date'],plan['cycle_year'],plan['due_date']) ==
              (w.pf.CAREER,w.pf.CURRENT,20280621,2028,'2028-06-20') and
              len(plan['baseline'])==NATIVE_COUNT and len(plan['changes'])==13 and
              native_digest(plan['changes'])==TARGET_SHA, 'Plan deportivo distinto de las 13 propuestas verificadas')
    return plan


def historical_projection(baseline, intents):
    """Reconstruct historical population hash in memory only; never execute its intents."""
    import copy
    rows={p['uid']:copy.deepcopy(p) for p in baseline}
    seen=set()
    for t in intents:
        uid=t['uid'];p=rows.get(uid)
        w.require(t['status']=='INTENT' and t['field']=='pa' and uid not in seen and
                  p is not None and p['potentialAbility']==t['old'], 'Referencia historica incompatible')
        seen.add(uid);p['potentialAbility']=t['new']
    return native_digest(ordered(rows))


def verify_reference_population(plan):
    intents=load(HISTORICAL_INTENTS)
    w.require(len(intents)==184 and historical_projection(plan['baseline'],intents)==HISTORICAL_AFTER_SHA,
              'Poblacion completa distinta de la prueba nativa historica')


def prepare_sports(schedule, state, first, second):
    w.require(w.same(first,second),'Lecturas nativas distintas')
    old,cur,before,after,selection = [load(SAMPLE/(n+'.json')) for n in
        ('old_players','current_players','old_stats','current_stats','selection')]
    report,changes = beta_changes(schedule,state,old,cur,before,after,load(CALENDAR),selection)
    w.require(report['origen']==w.pf.BASE and report['final']==w.pf.CURRENT and
              report['ventana']==['2027-06-21','2028-06-21'] and
              (report['clubes'],report['vinculados'],report['evaluados'])==(48,500,230),
              'Capturas deportivas distintas')
    return check_sports_plan(compact_plan(schedule,state,second,changes)),report


def run(folder, root, report):
    w.require(os.name=='nt','Solo Windows')
    cfg=w.pf.read(folder/'menu_config.json'); exe=Path(cfg['probe']).resolve(); saves=Path(cfg['saves']).resolve()
    db=folder/'carreras.sqlite3'
    native=w.pf.MOTOR/'native_source'/'target'/'deportiva'/'debug'/'wdp-annual-preflight.exe'
    base=saves/'GIRONA_TEST_MUNDIAL_v086.fm'; cur=saves/'GIRONA_TEST_2028v086.fm'
    w.require(exe.is_file() and db.is_file() and native.is_file(),'Falta lector, registro o compilacion deportiva')
    native_sha=w.sha_file(native)[0]
    ledger_path=root/'registered_copy_cycles.sqlite3'
    work=root/'ensayo_2028'
    w.require(not work.exists() and not ledger_path.exists(),'Ya existe un ensayo/reserva deportiva: no repetir')
    def files_ok():
        w.require(w.sha_file(base)[0]==w.pf.BASE and w.sha_file(cur)[0]==w.pf.CURRENT and
                  w.sha_file(exe)[0]==w.pf.READER_SHA and w.sha_file(native)[0]==native_sha,
                  'Guardados de referencia o ejecutables distintos')
    files_ok()
    print('Carga el Girona original 2028, mantenlo en pausa y abre WDP > Temporada. No guardes ni avances.',flush=True)
    deadline=time.monotonic()+240
    while True:
        try:
            ch=w.pf.read(folder/'menu_sesion.json')
            state=w.current_state(w.pf.read(folder/'menu_estado.json'),ch,w.now())
            w.require(w.challenge_valid(ch,w.now()) and w.single_game(ch['pid']), 'Sesion no vigente')
            w.require((state['career'],state['checkpoint'],state['date'],state['count'])==
                      (w.pf.CAREER,w.pf.CURRENT,20280621,NATIVE_COUNT),'No es el Girona de referencia')
            break
        except (OSError,ValueError,TypeError,KeyError) as e:
            w.require(time.monotonic()<deadline,str(e));time.sleep(2)
    key=w.session(ch)
    def guard():
        c=w.pf.read(folder/'menu_sesion.json')
        w.require(w.challenge_valid(c,w.now()) and w.session(c)==key and w.single_game(c['pid']) and
                  not (folder/'menu_preferencia.json').exists(),'Sesion o preferencia cambiada')
    def live():
        guard();s=w.probe(exe,ch['pid']);guard()
        w.require(s['saves_loaded']==ch['loads'],'Carga cambiada');return s
    with closing(sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)) as reg:
        reg.row_factory=sqlite3.Row
        schedule=w.assess_date(reg,state,folder/'fecha_anual.json')
        chain=w.ancestors(reg,state['checkpoint'])
        w.require(w.pf.BASE in {x['sha'] for x in chain[1:]},'Base no es antecesora registrada')
        first,second=live(),live();files_ok()
        match=identify(reg,second)
        w.require(match['status']=='KNOWN_POPULATION_STATE' and
                  (match['matches'][0]['career'],match['matches'][0]['sha'])==(w.pf.CAREER,w.pf.CURRENT),
                  'Checkpoint poblacional ambiguo o ajeno')
        plan,sports=prepare_sports(schedule,state,first,second)
        lineage(reg,plan)
        verify_reference_population(plan)
        def files_guard():
            files_ok();lineage(reg,plan)
            w.require(w.assess_date(reg,state,folder/'fecha_anual.json')==schedule,'Calendario cambiado')
        report.update(stage='sports_plan',career=plan['career'],checkpoint=plan['checkpoint'],date=plan['date'],
                      targets=len(plan['changes']),sports_target_sha=TARGET_SHA,schedule=schedule)
        confirm('13 propuestas de PA, 0 de CA. Crear copia desechable separada del ensayo historico?',
                'PREPARAR COPIA DEPORTIVA')
        guard();files_guard();w.require(w.same(second,live()),'Poblacion cambiada')
        # Exclusive creation blocks a second process and any later attempt.
        work.mkdir(parents=True,exist_ok=False)
        save_json(work/'sports_preview.json',sports)
        save_json(work/'source_plan.json',plan)
        policy=dict(plan_sha=plan['plan_sha'],checkpoint=plan['checkpoint'],career=plan['career'],
                    baseline=w.pf.BASE,plugin=folder,ledger_path=ledger_path,registry=reg,
                    files_guard=files_guard,sports_trial=True)
        return trial(report,plan,second,ch,exe,native,base,cur,guard,work,registered=policy)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--folder',type=Path,default=w.pf.PLUGIN);a=p.parse_args()
    if os.name!='nt': print('Solo Windows.');return 1
    root=Path(os.environ['LOCALAPPDATA'])/'WDP'/'beta_deportiva_nativa'
    report=dict(schema=1,tool='WDP native sports copy trial',status='BLOCKED_BEFORE_WRITE',stage='start',writer_started=False,**FLAGS)
    try: rc=run(a.folder,root,report)
    except (Exception,KeyboardInterrupt) as e: report['error']=str(e)[:3000];rc=1
    # Never overwrite existing trial evidence (including on duplicate invocation).
    import tempfile
    out=Path(tempfile.mkdtemp(prefix='WDP_deportiva_nativa_'))/'report.json'
    save_json(out,report)
    print(report['status'],report.get('error',''),'Informe:',out,sep='\n',flush=True)
    if rc!=0: print('NO guardes ni avances. Si existe reserva o ensayo, conservalo y no repitas.',flush=True)
    return rc

if __name__=='__main__':raise SystemExit(main())
