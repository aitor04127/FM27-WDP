"""Read-only recovery assessment for a reserved annual COPY transaction.
Never writes PA, restores, saves, releases a reservation or verifies native identity.
A supplied snapshot is evidence only, not an authenticated game session.
"""
import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from registro_diario_nativo import checked_plan, check_preflight, classify_journal
from transaccion_anual import population, require

FLAGS = dict(applied=False, write_authorized=False, permanent_write_authorized=False,
             native_save_identity_verified=False, persistence_verified=False,
             recovery_authorized=False, automatic_retry_allowed=False, game_writes=0)


def assess(plan, preflight, rows, snapshot, *, reservation_state, stored_journal=None):
    """Compare a complete observation against a reserved plan and durable intents."""
    def result(status, **extra):
        return dict(status=status, reservation_state=reservation_state, **extra, **FLAGS)
    try:
        checked_plan(plan)
        check_preflight(plan, preflight)
        require(reservation_state in ('RESERVED', 'HELD_PENDING_PERSISTENCE',
                                     'RESTORED_BLOCKED', 'RECOVERY_REQUIRED'), 'Reserva no pendiente')
        require(isinstance(rows, list), 'Diario invalido')
        state = classify_journal(plan, rows) if rows else 'NO_DURABLE_INTENT'
        if reservation_state == 'RESERVED':
            require(stored_journal is None, 'Reserva incoherente')
        else:
            require(stored_journal == rows and state == reservation_state, 'Diario distinto del registrado')
        require(snapshot['game_date'] == plan['date'] and snapshot['saves_loaded'] == plan['loads'],
                'Fecha o contador de cargas distintos; no comparable')
        observed = population(snapshot)
        baseline = population(dict(schema=1, build=plan['build'], game_date=plan['date'],
                                   saves_loaded=plan['loads'], players=plan['baseline']))
        require(observed.keys() == baseline.keys(), 'Poblacion distinta')
        targets = {t['uid']: t for t in plan['changes']}
        intended = {r['uid'] for r in rows if r['status'] == 'INTENT'}
        old = new = 0
        for uid, player in observed.items():
            original = baseline[uid]
            # Compare every baseline field, except the PA of an intended target.
            require({k:v for k,v in player.items() if k != 'potentialAbility'} ==
                    {k:v for k,v in original.items() if k != 'potentialAbility'},
                    'Campos no PA distintos')
            pa = player['potentialAbility']
            if uid not in targets:
                require(pa == original['potentialAbility'], 'PA fuera de objetivos distinto')
                continue
            t = targets[uid]
            if pa == t['pa']:
                old += 1
            elif pa == t['new_pa'] and uid in intended:
                new += 1
            else:
                raise ValueError('PA no explicado por intencion duradera')
        if state == 'HELD_PENDING_PERSISTENCE':
            require(old == 0, 'Diario de retencion contradice observacion')
        if state == 'RESTORED_BLOCKED':
            require(new == 0, 'Diario de restauracion contradice observacion')
        status = ('OBSERVED_BASELINE_BLOCKED' if new == 0 else
                  'OBSERVED_ALL_TARGET_PA_BLOCKED' if old == 0 else 'OBSERVED_PARTIAL_PA_BLOCKED')
        return result(status, journal_state=state, plan_sha=plan['plan_sha'],
                      players=len(observed), targets_old=old, targets_new=new)
    except (ValueError, KeyError, TypeError, AttributeError, OverflowError) as exc:
        return result('BLOCKED_INCONSISTENT_RECOVERY_EVIDENCE', error=str(exc)[:300])


def inspect(ledger, plan_sha, rows, snapshot):
    """Load exactly one reservation in a read-only SQLite transaction."""
    try:
        ledger = Path(ledger)
        require(ledger.name == 'registered_copy_cycles.sqlite3', 'Base exclusiva de copias requerida')
        require(isinstance(plan_sha, str) and len(plan_sha) == 64 and
                all(c in '0123456789abcdef' for c in plan_sha), 'Huella invalida')
        with closing(sqlite3.connect(ledger.resolve().as_uri()+'?mode=ro', uri=True, timeout=2)) as db:
            db.execute('PRAGMA query_only=ON')
            names = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            require(names == {'registered_copy_cycles'}, 'Esquema incompatible')
            row = db.execute('SELECT career,cycle_year,checkpoint,plan,preflight,state,journal,result_sha,receipt '
                             'FROM registered_copy_cycles WHERE plan_sha=?',(plan_sha,)).fetchone()
        require(row is not None, 'Reserva no encontrada')
        cid,year,ck,p,r,st,j,rh,receipt = row
        plan=json.loads(p)
        require((plan['career'],plan['cycle_year'],plan['checkpoint'],plan['plan_sha']) ==
                (cid,year,ck,plan_sha) and rh is None and receipt is None, 'Reserva incompatible')
        return assess(plan,json.loads(r),rows,snapshot,reservation_state=st,
                      stored_journal=json.loads(j) if j is not None else None)
    except (OSError, sqlite3.Error, ValueError, TypeError, KeyError) as exc:
        return dict(status='BLOCKED_RECOVERY_LEDGER_ERROR',error=str(exc)[:300],**FLAGS)


def read_journal(path):
    # Never discard a torn last record and pretend its prefix was complete.
    raw=Path(path).read_bytes()
    require(not raw or raw.endswith(b'\n'), 'Diario truncado')
    return [json.loads(line) for line in raw.decode('utf-8').splitlines()]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('ledger',type=Path);p.add_argument('plan_sha')
    p.add_argument('journal',type=Path);p.add_argument('snapshot',type=Path)
    a=p.parse_args()
    try:
        result=inspect(a.ledger,a.plan_sha,read_journal(a.journal),json.loads(a.snapshot.read_text(encoding='utf-8')))
    except (OSError,ValueError) as exc:
        result=dict(status='BLOCKED_RECOVERY_INPUT_ERROR',error=str(exc)[:300],**FLAGS)
    print(json.dumps(result,indent=2,ensure_ascii=False))
    return 2 if result['status'].startswith('BLOCKED_') else 0

if __name__=='__main__':raise SystemExit(main())
