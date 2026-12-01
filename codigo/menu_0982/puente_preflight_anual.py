"""Offline bridge from existing career registry and engine preview to native PA preflight.
Never writes game memory, reserves an annual cycle, or asserts native save identity.
"""
import argparse
import datetime as dt
import json
from pathlib import Path
import sqlite3
import sys
from contextlib import closing
from collections import Counter
from registro import ancestors, identify, snapshot_state, sha_file, hex_valid
from fecha_anual import assess_date
from wdp_menu_adapter import validate

FLAGS = dict(write_authorized=False, permanent_write_authorized=False,
             native_save_identity_verified=False, applied_ledger_verified=False, game_writes=0)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def prepare(reg, state, first, second, result, settings, current_file, baseline_file, *, make_plan):
    """Revalidate registered state, ancestry, actual files and preview before exporting.
    Export is strictly diagnostic, including where division scope or rolling period is unproven.
    No annual history is inserted, not even for zero targets.
    """
    require(state.get('status') == 'KNOWN_STATE_READ_ONLY' and state.get('local_enabled') is True
            and all(state.get(k) is False for k in ('write_authorized','native_save_identity_verified','season_closure_verified')),
            'Estado de solo lectura no vigente')
    require(first == second, 'Lecturas completas diferentes')
    date, build, pop, count = snapshot_state(second)
    cid, checkpoint = state['career'], hex_valid(state['checkpoint'])
    require((date, count, second['saves_loaded']) == (state['date'], state['count'], state['loads']), 'Sesion distinta')
    matched = identify(reg, second)
    require(matched['status'] == 'KNOWN_POPULATION_STATE' and
            (matched['matches'][0]['sha'], matched['matches'][0]['career']) == (checkpoint, cid), 'Identidad poblacional ambigua o distinta')
    chain = ancestors(reg, checkpoint)
    require(all(x['career'] == cid and x['build'] == build for x in chain) and
            all(a['date'] >= b['date'] for a,b in zip(chain, chain[1:])), 'Cadena incompatible')
    require((chain[0]['date'], chain[0]['count'], chain[0]['population']) == (date,count,pop), 'Checkpoint incompatible')
    enabled = reg.execute('SELECT enabled FROM career WHERE id=?',(cid,)).fetchone()
    require(enabled is not None and enabled[0] == 1, 'Carrera deshabilitada en registro')
    base = hex_valid(result['extraction']['baseline'])
    require(base in {x['sha'] for x in chain[1:]}, 'Base no es antecesora de la carrera')
    require(current_file.is_file() and baseline_file.is_file() and current_file.suffix.lower() == baseline_file.suffix.lower() == '.fm', 'Archivos FM requeridos')
    require(sha_file(current_file)[0] == checkpoint and sha_file(baseline_file)[0] == base, 'Huella de guardado distinta')
    schedule = assess_date(reg,state,settings)
    if schedule['status'] != 'DATE_REACHED_READ_ONLY':
        return dict(status=schedule['status'],schedule=schedule,plan=None,**FLAGS)
    validate(result,state,base,second)
    players = {p['uid']:p for p in second['players']}
    counts = Counter(); changes = []; pending_sex = 0
    for r in result['annual']['rows']:
        if r['delta_pa'] == 0:
            counts['UNCHANGED'] += 1; continue
        p = players[r['uid']]
        # Player.woman is serde(skip) in the native reader. Unknown sex is ONLY
        # a preflight candidate; Rust must confirm Some(false) before matching.
        if p.get('woman') is True:
            counts['CONFIRMED_FEMALE'] += 1; continue
        if r.get('source') != 'active':
            counts['NON_ACTIVE_STATISTICS'] += 1; continue
        if r['delta_pa'] < -5:
            counts['NATIVE_DELTA_UNSUPPORTED'] += 1; continue
        if p.get('woman') is not False: pending_sex += 1
        b = dt.date.fromisoformat(r['birth'])
        changes.append(dict(uid=r['uid'],birth=b.year*10000+b.month*100+b.day,ca=r['ca_before'],pa=r['pa_before'],new_ca=r['new_ca'],new_pa=r['new_pa']))
    plan = make_plan(schedule,state,second,changes) if changes else None
    require(sha_file(current_file)[0] == checkpoint and sha_file(baseline_file)[0] == base, 'Archivos cambiados durante preparacion')
    require(reg.execute('SELECT enabled FROM career WHERE id=?',(cid,)).fetchone()[0] == 1, 'Preferencia cambiada')
    return dict(status='PREFLIGHT_PLAN_ONLY' if plan else 'NO_PREFLIGHT_TARGETS_NOT_APPLIED', schedule=schedule,
                career=cid,checkpoint=checkpoint,baseline=base,registered_population_match=True,
                provenance=chain[0]['provenance'],target_count=len(changes),excluded=dict(counts),
                division_scope_verified=False,rolling_period_verified=False,
                native_male_status_verified=False,targets_requiring_native_sex_check=pending_sex,
                plan=plan,**FLAGS)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('registry','state','first','second','preview','settings','current','baseline','output'):
        p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args()
    # Separate development directory, not the installed menu. Avoid importing legacy copies first.
    sys.path.append(str(Path(__file__).resolve().parents[1]/'motor_y_escritores'))
    from contrato_nativo_anual import compact_plan
    def load(path): return json.loads(path.read_text(encoding='utf-8-sig'))
    with closing(sqlite3.connect(a.registry.resolve().as_uri()+'?mode=ro',uri=True)) as reg:
        reg.row_factory=sqlite3.Row
        report=prepare(reg,load(a.state),load(a.first),load(a.second),load(a.preview),a.settings,a.current,a.baseline,make_plan=compact_plan)
    # Never overwrite a save, existing report or registry file.
    if a.output.suffix.lower() != '.json': raise ValueError('Salida JSON requerida')
    with a.output.open('x',encoding='utf-8') as f: json.dump(report,f,ensure_ascii=False,indent=2)

if __name__=='__main__':main()
