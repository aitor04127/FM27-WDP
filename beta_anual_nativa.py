"""One supervised native integration of the 13 Girona sports proposals.
Separate experimental ledger, no installation or production authorization.
"""
import argparse
import copy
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
from transaccion_anual import native_digest, ordered, population, apply_expected
from registro import identify
from beta_copia_girona import trial, confirm, save_json, sports_paths
from wdp_read_guard_0978 import BoundedDisk

TARGET_SHA = '9d87bce611f1bf7d5d9175b484847c5329a6573f620b44b7fa2843f6a1d61bcd'
NATIVE_COUNT = 64327
HISTORICAL_AFTER_SHA = "064d90f4bd6400e58f103794ab71b1faa430481cb0f41c61e8f5cdaefe6ba2b8"
HISTORICAL_INTENTS = w.pf.MOTOR/"native_source/crates/wdp-annual-preflight/fixtures/historical_pa_intents.json"
HISTORICAL_NAME_UIDS = (2002100857, 2002120123)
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


def historical_names(reference):
    """Only the two UIDs observed in the real field-level comparison."""
    rows = {p['uid']: p for p in reference['baseline']}
    result = {str(u): rows[u]['name'] for u in HISTORICAL_NAME_UIDS}
    w.require(all(isinstance(n, str) for n in result.values()), 'Nombres historicos invalidos')
    return result


def restore_reference_names(rows, names):
    """Projection for historical proof ONLY; never use as a writer baseline."""
    w.require(set(names) == {str(u) for u in HISTORICAL_NAME_UIDS} and
              all(isinstance(n, str) for n in names.values()), 'Excepcion de nombres no autorizada')
    restored = copy.deepcopy(rows)
    found = set()
    for p in restored:
        k = str(p['uid'])
        if k in names:
            w.require(k not in found and isinstance(p.get('name'), str), 'Nombre de referencia invalido')
            p['name'] = names[k]; found.add(k)
    w.require(found == set(names), 'UID de nombre historico ausente')
    return restored


def reference_snapshot(s, reference, names):
    """Prove all fields against authenticated historical plan, except two display names."""
    w.require((s['game_date'], s['build']) == (reference['date'], reference['build']), 'Fecha o build historico distinto')
    rows = ordered(population(s))
    restored = restore_reference_names(rows, names)
    w.require(restored == reference['baseline'], 'Diferencias fuera de los dos nombres cortos comprobados')
    verify_reference_population({'baseline': restored})
    return dict(s, players=restored)


def registered_state(reg, projected):
    match = identify(reg, projected)
    w.require(match['status'] == 'KNOWN_POPULATION_STATE' and
              (match['matches'][0]['career'], match['matches'][0]['sha']) == (w.pf.CAREER,w.pf.CURRENT),
              'Checkpoint historico ambiguo o ajeno')
    row = reg.execute('SELECT enabled FROM career WHERE id=?',(w.pf.CAREER,)).fetchone()
    w.require(row is not None and row[0] == 1, 'Carrera no habilitada')
    return dict(status='KNOWN_STATE_READ_ONLY',local_enabled=True,write_authorized=False,
                career=w.pf.CAREER,checkpoint=w.pf.CURRENT,date=projected['game_date'],
                loads=projected['saves_loaded'],count=len(projected['players']))


def rebase_sports_copy(plan, snapshot, names):
    """After one new load, retain the actual full copy rows, not projected names."""
    from beta_copia_girona import rebase_registered
    actual = ordered(population(snapshot))
    w.require((snapshot['game_date'], snapshot['build']) == (plan['date'], plan['build']), 'Copia de otra fecha o build')
    w.require(restore_reference_names(actual,names) == restore_reference_names(plan['baseline'],names),
              'Poblacion de la copia distinta fuera de nombres cortos')
    rebased = rebase_registered(plan,snapshot['saves_loaded'])
    rebased.pop('plan_sha')
    rebased['baseline'] = actual
    rebased['expected_sha'] = native_digest(ordered(apply_expected(population(snapshot), rebased['changes'])))
    rebased['plan_sha'] = native_digest(rebased)
    return check_sports_plan(rebased)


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



def match_sports_disk(reg, saves, read, report, *, disk_factory=BoundedDisk, clock=time.monotonic):
    """Use the already tested isolated disk reader; retain the complete file gate."""
    started = clock()
    events = []
    report.update(stage='disk_gate', disk_gate_trace=events)
    totals = {'distinct': 0, 'header': 0, 'decode': 0, 'scan': 0}

    def trace(stage, **fields):
        elapsed = round(clock() - started, 1)
        events.append(dict(stage=stage, elapsed_seconds=elapsed, **fields))
        detail = fields.get('file', '')
        if stage == 'disk_header_start':
            totals['header'] += 1
            detail = f"{totals['header']}/{totals['distinct']} {detail}"
        elif stage == 'disk_decode_start':
            totals['decode'] += 1
            detail = f"{totals['decode']} {detail}"
        if 'limit' in fields:
            detail += f" (limite {fields['limit']} s)"
        if 'error' in fields:
            detail += ' ' + fields['error']
        if stage == 'inventory_start':
            detail = f"pasada {totals['scan']} (SHA256 de todos los .fm)"
        elif stage == 'inventory_ok':
            detail = f"{fields['distinct']} contenidos distintos"
        elif stage == 'gate_result':
            detail = fields['status']
        print(f"[WDP +{elapsed:.1f}s] {stage}: {detail}", flush=True)

    def scan(folder):
        totals['scan'] += 1
        trace('inventory_start')
        result = w.inventory(folder)
        totals['distinct'] = len(result)
        trace('inventory_ok', distinct=len(result))
        return result

    def read_live():
        trace('live_read_start')
        snapshot = read()
        trace('live_read_ok', players=len(snapshot['players']))
        return snapshot

    # Same 240/30/120s budget and operation limits as the installed menu's
    # reader. The budget limits disk child calls, not inventory or live reads.
    disk = disk_factory(trace)
    gate = w.match_registry(reg, saves, read_live, decode_file=disk.decode,
                            read_header=disk.header, scan=scan)
    trace('gate_result', status=gate['status'])
    report['disk_gate_result'] = dict(status=gate['status'],
        distinct_files=gate.get('distinct_files'), excluded=gate.get('excluded'),
        uncertain=gate.get('uncertain', []), error=gate.get('error'))
    return gate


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
    files_ok();sports_paths(cur)
    print('Carga el Girona original 2028, mantenlo en pausa y abre WDP > Temporada. No guardes ni avances.',flush=True)
    # The installed menu stays strict. This one supervised trial establishes
    # its own fresh, historical-proof-backed state without changing the menu DB.
    deadline=time.monotonic()+240
    while True:
        try:
            ch=w.pf.read(folder/'menu_sesion.json')
            w.require(w.challenge_valid(ch,w.now()) and w.single_game(ch['pid']), 'Sesion no vigente')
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
        from diagnosticar_poblacion_historica import reference_plan
        reference,origin=reference_plan(root.parent/'beta_copia_girona_2028')
        names=historical_names(reference)
        first,second=live(),live();files_ok()
        w.require(w.same(first,second),'Lecturas nativas distintas')
        projected=reference_snapshot(second,reference,names)
        state=registered_state(reg,projected)
        print('Poblacion historica contrastada. Comprobando todos los guardados del directorio (solo lectura)...',flush=True)
        def projected_read():
            actual=live()
            w.require(w.same(second,actual),'Poblacion real cambiada durante cotejo')
            return reference_snapshot(actual,reference,names)
        gate=match_sports_disk(reg,saves,projected_read,report)
        w.require(gate.get('status')=='REGISTERED_POPULATION_CANDIDATE' and
                  (gate.get('career'),gate.get('checkpoint'))==(w.pf.CAREER,w.pf.CURRENT),
                  'Guardado no identificado sin ambiguedad: '+gate.get('status','?'))
        schedule=w.assess_date(reg,state,folder/'fecha_anual.json')
        chain=w.ancestors(reg,state['checkpoint'])
        w.require(w.pf.BASE in {x['sha'] for x in chain[1:]},'Base no es antecesora registrada')
        plan,sports=prepare_sports(schedule,state,first,second)
        lineage(reg,plan)
        report['historical_name_proof']=dict(source=origin,reference_plan_sha=reference['plan_sha'],
            allowed_name_uids=list(HISTORICAL_NAME_UIDS),historical_registry_match=True,
            other_fields_exact=True,disk_gate=gate['status'],native_save_identity_verified=False)
        def files_guard():
            files_ok();lineage(reg,plan)
            w.require(registered_state(reg,projected)==state,'Registro cambiado')
            w.require(w.assess_date(reg,state,folder/'fecha_anual.json')==schedule,'Calendario cambiado')
        report.update(stage='sports_plan',career=plan['career'],checkpoint=plan['checkpoint'],date=plan['date'],
                      targets=len(plan['changes']),sports_target_sha=TARGET_SHA,schedule=schedule)
        confirm('13 propuestas de PA, 0 de CA. Crear copia desechable separada del ensayo historico?',
                'PREPARAR COPIA DEPORTIVA')
        guard();files_guard();w.require(w.same(second,live()),'Poblacion cambiada')
        # Exclusive creation blocks a second process and any later attempt.
        sports_paths(cur)
        work.mkdir(parents=True,exist_ok=False)
        save_json(work/'sports_preview.json',sports)
        save_json(work/'source_plan.json',plan)
        save_json(work/'historical_names.json',names)
        policy=dict(plan_sha=plan['plan_sha'],checkpoint=plan['checkpoint'],career=plan['career'],
                    baseline=w.pf.BASE,plugin=folder,ledger_path=ledger_path,registry=reg,
                    files_guard=files_guard,sports_trial=True,
                    sports_rebase=lambda p,s: rebase_sports_copy(p,s,names))
        return trial(report,plan,second,ch,exe,native,base,cur,guard,work,registered=policy)


def archive_aborted_copy(root, saves, report_path):
    """One narrow recovery for the observed missing copy, never a writer retry."""
    work=root/'ensayo_2028'
    old_copy=work/'WDP_BETA_COPY.fm'
    report=w.pf.read(report_path)
    w.require(report.get('tool')=='WDP native sports copy trial' and
              report.get('status')=='BLOCKED_BEFORE_WRITE' and report.get('stage')=='copy_prepare' and
              report.get('writer_started') is False and type(report.get('game_writes')) is int and report['game_writes']==0 and
              report.get('write_authorized') is False and 'WinError 2' in report.get('error','') and
              report.get('copy')==str(old_copy) and not os.path.lexists(old_copy),
              'Informe no acredita el aborto por copia ausente antes de escritura')
    w.require(work.is_dir() and not work.is_symlink() and work.resolve()==work.absolute() and
              not list(root.glob('registered_copy_cycles.sqlite3*')),
              'Hay reserva o espacio no verificable: no recuperar')
    allowed={'sports_preview.json','source_plan.json','historical_names.json'}
    entries=list(work.iterdir())
    w.require({p.name for p in entries}==allowed and all(p.is_file() and not p.is_symlink() for p in entries),
              'Evidencias adicionales o ausentes: conservar y no repetir')
    plan=check_sports_plan(w.pf.read(work/'source_plan.json'))
    w.require(report.get('career')==plan['career'] and report.get('checkpoint')==plan['checkpoint'] and
              report.get('targets')==len(plan['changes']), 'Informe ajeno al plan abortado')
    cur=saves/'GIRONA_TEST_2028v086.fm';base=saves/'GIRONA_TEST_MUNDIAL_v086.fm';moved=saves/'WDP_BETA_COPY.fm'
    w.require(w.sha_file(cur)[0]==w.pf.CURRENT and w.sha_file(base)[0]==w.pf.BASE and
              w.sha_file(moved)[0]==w.pf.CURRENT and not moved.samefile(cur),
              'Guardados no coinciden con referencias; no recuperar')
    sports_paths(cur)
    # Fixed archive also prevents silently recycling the recovery path.
    archive=root/'ensayo_2028_abortado_ruta'
    w.require(not os.path.lexists(archive),'Ya existe archivo del aborto; no repetir recuperacion')
    save_json(work/'aborted_report.json',report)
    work.rename(archive)
    return archive


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--folder',type=Path,default=w.pf.PLUGIN);p.add_argument('--archive-aborted-copy',type=Path);a=p.parse_args()
    if os.name!='nt': print('Solo Windows.');return 1
    root=Path(os.environ['LOCALAPPDATA'])/'WDP'/'beta_deportiva_nativa'
    if a.archive_aborted_copy is not None:
        try:
            cfg=w.pf.read(a.folder/'menu_config.json')
            confirm('Archivar solo evidencias del aborto sin escritura? No se modifican partidas.', 'ARCHIVAR ABORTO SIN ESCRITURA')
            archive=archive_aborted_copy(root,Path(cfg['saves']).resolve(),a.archive_aborted_copy)
            print('ABORTO ARCHIVADO:',archive,flush=True);return 0
        except (Exception,KeyboardInterrupt) as e:
            print('RECUPERACION BLOQUEADA:',e,flush=True);return 1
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
