"""Read-only field-level comparison against the archived successful Girona trial."""
import argparse
import json
import os
import sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path

import preflight_carrera as w
import beta_anual_nativa as b
from registro_diario_nativo import checked_plan, classify_journal
from transaccion_anual import population, native_digest, ordered
from verificar_partida import FIELDS

HISTORICAL_PLAN_SHA = '7b5b0aba758e3ba156f75488f8945a0753f8d95d557fa5a0d5efb0cc6589b7aa'


def compare_rows(reference, live):
    """Both inputs keyed by UID. No player names or complete records in output."""
    fields = Counter()
    examples = {}
    changed = 0
    missing = object()
    for uid in sorted(reference.keys() & live.keys()):
        old, cur = reference[uid], live[uid]
        different = [k for k in sorted(old.keys() | cur.keys())
                     if old.get(k, missing) != cur.get(k, missing)]
        if different:
            changed += 1
        for key in different:
            fields[key] += 1
            sample = examples.setdefault(key, [])
            if len(sample) < 5:
                sample.append(uid)
    return dict(reference_count=len(reference), live_count=len(live),
                common=len(reference.keys() & live.keys()),
                missing_uids=len(reference.keys() - live.keys()),
                added_uids=len(live.keys() - reference.keys()),
                changed_players=changed, fields=dict(fields), example_uids=examples,
                registry_fields=list(FIELDS)+['currentAbility','potentialAbility'])


def reference_plan(work):
    path = work / 'plan.json'
    if path.is_file():
        plan = w.pf.read(path)
        origin = 'plan.json'
    else:
        db = work / 'native_annual_staging.sqlite3'
        w.require(db.is_file(), 'No se conserva plan.json ni SQLite historico; no recrear el plan')
        with closing(sqlite3.connect(db.resolve().as_uri()+'?mode=ro', uri=True)) as c:
            row = c.execute('SELECT plan FROM native_annual_staging WHERE plan_sha=?', (HISTORICAL_PLAN_SHA,)).fetchone()
        w.require(row is not None, 'No consta el plan historico en SQLite')
        plan = json.loads(row[0]); origin = db.name
    w.require(plan.get('plan_sha') == HISTORICAL_PLAN_SHA, 'Huella del plan historico no coincide')
    checked_plan(plan)
    w.require((plan['checkpoint'], plan['career'], plan['date'], len(plan['baseline']), len(plan['changes']), plan['expected_sha']) ==
              (w.pf.CURRENT, w.pf.CAREER, 20280621, b.NATIVE_COUNT, 184, b.HISTORICAL_AFTER_SHA), 'Plan historico ajeno')
    journal = [json.loads(line) for line in (w.pf.ROOT/'evidencia/beta_5f64d6f/native.jsonl').read_text(encoding='utf-8-sig').splitlines()]
    w.require(classify_journal(plan, journal) == 'HELD_PENDING_PERSISTENCE', 'Diario historico incompatible')
    b.verify_reference_population(plan)
    return plan, origin


def run(folder, work):
    w.require(os.name == 'nt', 'Solo Windows')
    plan, origin = reference_plan(work)
    historic = dict(schema=1, build=plan['build'], game_date=plan['date'],
                    saves_loaded=plan['loads'], players=plan['baseline'])
    historical_state = w.snapshot_state(historic)
    cfg = w.pf.read(folder/'menu_config.json'); exe = Path(cfg['probe']).resolve()
    w.require(w.sha_file(exe)[0] == w.pf.READER_SHA, 'Lector no autorizado')
    ch = w.pf.read(folder/'menu_sesion.json')
    def guard():
        cur = w.pf.read(folder/'menu_sesion.json')
        w.require(w.challenge_valid(cur,w.now()) and w.single_game(cur['pid']) and
                  w.session(cur)==w.session(ch), 'Sesion cambiada o no vigente')
    guard()
    print('Leyendo y comparando con el plan historico verificado...', flush=True)
    first = w.probe(exe,ch['pid']); guard()
    second = w.probe(exe,ch['pid']); guard()
    w.require(first['saves_loaded']==second['saves_loaded']==ch['loads'] and w.same(first,second), 'Lecturas no estables')
    date, build, digest, count = w.snapshot_state(second)
    w.require((date,build,count)==(historical_state[0],historical_state[1],historical_state[3]), 'Fecha, build o recuento diferente')
    with closing(sqlite3.connect((folder/'carreras.sqlite3').resolve().as_uri()+'?mode=ro',uri=True)) as db:
        db.row_factory=sqlite3.Row
        registered=db.execute('SELECT * FROM checkpoint WHERE sha=?',(w.pf.CURRENT,)).fetchone()
        w.require(registered is not None and (registered['career'],registered['date'],registered['build'],registered['count'])==(w.pf.CAREER,date,build,count), 'Checkpoint registrado distinto')
        reg_digest=registered['population']
    before, after = population(historic), population(second)
    return dict(status='READ_ONLY_COMPARISON', reference_source=origin,
                reference_plan_sha=plan['plan_sha'], historical_registry_hash=historical_state[2],
                registered_hash=reg_digest, live_registry_hash=digest,
                historic_matches_registry=historical_state[2]==reg_digest,
                live_matches_registry=digest==reg_digest,
                historical_full_hash=native_digest(ordered(before)), live_full_hash=native_digest(ordered(after)),
                comparison=compare_rows(before,after), write_authorized=False, game_writes=0)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--folder',type=Path,default=w.pf.PLUGIN)
    p.add_argument('--work',type=Path,default=Path(os.environ.get('LOCALAPPDATA','.'))/'WDP'/'beta_copia_girona_2028')
    a=p.parse_args()
    try:
        result=run(a.folder,a.work); rc=0
    except (Exception,KeyboardInterrupt) as e:
        result=dict(status='BLOCKED_DIAGNOSTIC',error=str(e),write_authorized=False,game_writes=0); rc=1
    print(json.dumps(result,indent=2,ensure_ascii=True));return rc

if __name__=='__main__':raise SystemExit(main())
