"""Annual PA transaction contract, exercised ONLY against a simulated backend.
Reuses the validated disposable writer's target checks and native preflight format.
No FM process access, no actual-career receipts, no production authorization.
"""
import copy
import datetime as dt
import hashlib
import json
import sqlite3
import uuid
from pathlib import Path
from registro_0980 import canonical, digest, hex_ok, require, targets

BUILD = 'size of image 0x1849a000, link timestamp 0x6aff57a2'
LIMIT = 256
FLAGS = dict(write_authorized=False, permanent_write_authorized=False,
             native_save_identity_verified=False, game_writes=0)


def native_digest(v):
    return hashlib.sha256(json.dumps(v, sort_keys=True, separators=(',', ':'),
        ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def date_int(s):
    require(type(s) is int, 'Fecha invalida')
    return dt.date(s // 10000, s // 100 % 100, s % 100)


def population(snapshot):
    require(type(snapshot.get('schema')) is int and snapshot.get('schema') == 1 and snapshot.get('build') == BUILD,
            'Build incompatible')
    date_int(snapshot['game_date'])
    require(type(snapshot['saves_loaded']) is int and snapshot['saves_loaded'] > 0,
            'Sesion invalida')
    out = {}
    for p in snapshot['players']:
        u, ca, pa = (p[k] for k in ('uid', 'currentAbility', 'potentialAbility'))
        require(type(u) is int and 0 < u <= 4294967295 and u not in out and
                type(ca) is int and type(pa) is int and 1 <= ca <= pa <= 200,
                'Poblacion invalida')
        d = p['dateOfBirth']
        require(all(type(d[k]) is int for k in ('year', 'month', 'day')), 'Nacimiento invalido')
        dt.date(d['year'], d['month'], d['day'])
        out[u] = copy.deepcopy(p)
    require(bool(out), 'Poblacion vacia')
    return out


def snapshot_key(s):
    return (s['schema'], s['build'], s['game_date'], s['saves_loaded'])


def birth(p):
    d = p['dateOfBirth']
    return d['year'] * 10000 + d['month'] * 100 + d['day']


def ordered(p):
    return [p[u] for u in sorted(p)]


def apply_expected(p, ts):
    after = copy.deepcopy(p)
    for t in ts:
        q = after.get(t['uid'])
        require(q is not None and (birth(q), q['currentAbility'], q['potentialAbility']) ==
                (t['birth'], t['ca'], t['pa']), 'Objetivo obsoleto o ausente')
        q['potentialAbility'] = t['new_pa']
    return after


def prepare_core(schedule, state, snapshot, changes, *, observed=False):
    """Prepare rehearsal manifests from already screened targets, not a scope proof.
    Caller must eventually establish selected division, period and native identity.
    Reject unsupported deltas instead of silently altering the sports model.
    """
    require(schedule.get('policy') == 'ANNUAL_GAME_DATE' and
            schedule.get('status') == 'DATE_REACHED_READ_ONLY' and
            schedule.get('write_authorized') is False and
            schedule.get('closure_required') is False, 'Fecha no alcanzada')
    if observed:
        require(state.get('status')=='LOCAL_OBSERVED_STATE_READ_ONLY' and
                state.get('registration_authorized') is False and state.get('write_authorized') is False and
                state.get('native_save_identity_verified') is False and state.get('native_lineage_verified') is False,
                'Estado local observado no vigente')
    else:
        require(state.get('status') == 'KNOWN_STATE_READ_ONLY' and
                state.get('local_enabled') is True and state.get('write_authorized') is False,
                'Estado no vigente')
    cid = state['career']; require(isinstance(cid, str) and str(uuid.UUID(cid)) == cid, 'Carrera invalida')
    ck = state['checkpoint']; require(hex_ok(ck), 'Checkpoint invalido')
    require((schedule['career'], schedule['checkpoint']) == (cid, ck), 'Fecha de otra carrera')
    now = date_int(state['date']); year = schedule['cycle_year']
    require(type(year) is int and 1900 <= year <= now.year, 'Ciclo invalido')
    month, day = schedule['month'], schedule['day']
    require(type(month) is int and type(day) is int, 'Fecha anual invalida')
    dt.date(2001, month, day)
    this = dt.date(now.year, month, day)
    latest = this if now >= this else dt.date(now.year - 1, month, day)
    first = dt.date.fromisoformat(schedule['first_registered_date'])
    require(latest > first and latest.year == year and latest.isoformat() == schedule['due_date']
            and now.isoformat() == schedule['game_date'], 'Ciclo o fecha incoherentes')
    initial = population(snapshot)
    require((snapshot['game_date'], snapshot['saves_loaded'], len(initial)) ==
            (state['date'], state['loads'], state['count']), 'Snapshot de otro estado')
    require(isinstance(changes, list) and 0 < len(changes) <= len(initial), 'Objetivos invalidos')
    # Existing validator accepts max 256 rows. Check global duplicates too.
    rows = []
    for i in range(0, len(changes), LIMIT):
        rows.extend(targets(changes[i:i+LIMIT]))
    require(len({t['uid'] for t in rows}) == len(rows), 'UID repetido entre lotes')
    rows.sort(key=lambda t: t['uid'])
    return initial, rows, cid, year, ck, latest


def prepare(schedule, state, snapshot, changes):
    """Existing rehearsal protocol: one full population per legacy lot."""
    initial, rows, cid, year, ck, latest = prepare_core(schedule, state, snapshot, changes)
    current = initial; manifests = []
    for i in range(0, len(rows), LIMIT):
        ts = rows[i:i+LIMIT]
        manifest = dict(schema=1, scope='REVERSIBLE_TEST_ONLY', write_authorized=False,
            native_save_identity_verified=False, season_closure_verified=False,
            build=BUILD, date=state['date'], loads=state['loads'],
            baseline=ordered(current), changes=ts)
        manifest['plan_sha'] = native_digest(manifest)
        manifests.append(manifest)
        current = apply_expected(current, ts)
    payload = dict(career=cid, cycle_year=year, checkpoint=ck, due_date=latest.isoformat(),
                   game_date=state['date'], loads=state['loads'],
                   before=digest(ordered(initial)), after=digest(ordered(current)),
                   target_count=len(rows), targets=rows,
                   manifest_sha=[m['plan_sha'] for m in manifests])
    return payload, manifests, current


SCHEMA = '''CREATE TABLE IF NOT EXISTS annual_rehearsal (
 career TEXT NOT NULL, cycle_year INTEGER NOT NULL, plan_id TEXT NOT NULL UNIQUE,
 payload TEXT NOT NULL, state TEXT NOT NULL CHECK(state IN ('RESERVED','VERIFIED_SIMULATION')),
 receipt TEXT, PRIMARY KEY(career,cycle_year),
 CHECK((state='RESERVED' AND receipt IS NULL) OR
       (state='VERIFIED_SIMULATION' AND receipt IS NOT NULL)));'''


class RehearsalLedger:
    """Separate offline DB. Never seed or interpret this as applied real history."""
    def __init__(self, path):
        path = Path(path)
        require(path.name.startswith('annual_rehearsal') and path.suffix == '.sqlite3',
                'Usar una base exclusiva de ensayos')
        self.db = sqlite3.connect(path, timeout=10, isolation_level=None)
        try:
            self.db.execute('PRAGMA synchronous=FULL')
            # Refuse an existing unrelated database even if renamed.
            names = {r[0] for r in self.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            require(names <= {'annual_rehearsal'}, 'Base no exclusiva de ensayos')
            self.db.execute(SCHEMA)
        except BaseException:
            self.db.close(); raise

    def close(self):
        self.db.close()

    def reserve(self, p):
        cid, year, pid = p['career'], p['cycle_year'], digest(p)
        self.db.execute('BEGIN IMMEDIATE')
        try:
            pending = self.db.execute("SELECT cycle_year FROM annual_rehearsal WHERE career=? AND state='RESERVED'", (cid,)).fetchall()
            last = self.db.execute("SELECT max(cycle_year) FROM annual_rehearsal WHERE career=? AND state='VERIFIED_SIMULATION'", (cid,)).fetchone()[0]
            if pending:
                status = 'BLOCKED_PENDING_REVIEW'
            elif last is not None and year <= last:
                status = 'BLOCKED_CYCLE_ALREADY_REHEARSED'
            else:
                self.db.execute('INSERT INTO annual_rehearsal VALUES(?,?,?,?,?,NULL)',
                                (cid, year, pid, canonical(p), 'RESERVED'))
                status = 'RESERVED_SIMULATION_ONLY'
            self.db.commit()
            return status
        except BaseException:
            self.db.rollback(); raise

    def _finish_simulation(self, p, persisted):
        receipt = dict(kind='SIMULATED_READBACK_ONLY', plan_id=digest(p),
                       population=digest(ordered(persisted)), targets=p['target_count'])
        require(receipt['population'] == p['after'], 'Persistencia simulada no coincide')
        self.db.execute('BEGIN IMMEDIATE')
        try:
            n = self.db.execute("UPDATE annual_rehearsal SET state='VERIFIED_SIMULATION', receipt=? WHERE career=? AND cycle_year=? AND plan_id=? AND payload=? AND state='RESERVED'",
                (canonical(receipt), p['career'], p['cycle_year'], digest(p), canonical(p))).rowcount
            require(n == 1, 'Reserva ausente o incompatible')
            self.db.commit(); return receipt
        except BaseException:
            self.db.rollback(); raise


class MemoryBackend:
    """Test double, deliberately no native API or subprocess."""
    def __init__(self, snapshot):
        self.snapshot = copy.deepcopy(snapshot)
        self.calls = 0

    def read(self):
        return copy.deepcopy(self.snapshot)

    def hold(self, manifest):
        current = population(self.snapshot)
        require(manifest['baseline'] == ordered(current), 'Preflight simulado distinto')
        self.snapshot['players'] = ordered(apply_expected(current, manifest['changes']))
        self.calls += 1

    def reload(self):
        # Loading a save advances the native session load counter.
        self.snapshot['saves_loaded'] += 1
        return self.read()


def rehearse(ledger, schedule, state, snapshot, changes, backend):
    """Only a simulated writer. A failed/interrupted transaction stays reserved.
    No retries, no auto-unlock, no real game modification or authorization.
    """
    require(isinstance(backend, MemoryBackend), 'Solo backend de memoria')
    p, manifests, expected = prepare(schedule, state, snapshot, changes)
    status = ledger.reserve(p)
    if status != 'RESERVED_SIMULATION_ONLY':
        return dict(status=status, plan_id=digest(p), **FLAGS)
    session = snapshot_key(snapshot)
    for m in manifests:
        fresh = backend.read()
        require(snapshot_key(fresh) == session and ordered(population(fresh)) == m['baseline'],
                'Sesion o poblacion cambiada antes de lote')
        want = apply_expected(population(fresh), m['changes'])
        backend.hold(m)
        fresh = backend.read()
        require(snapshot_key(fresh) == session and population(fresh) == want,
                'Readback completo distinto')
    persisted = backend.reload()
    require(snapshot_key(persisted)[:3] == session[:3] and
            type(persisted['saves_loaded']) is int and persisted['saves_loaded'] > session[3]
            and population(persisted) == expected, 'Recarga simulada distinta')
    receipt = ledger._finish_simulation(p, expected)
    return dict(status='VERIFIED_SIMULATION_ONLY', cycle_year=p['cycle_year'],
                batches=len(manifests), targets=p['target_count'], receipt=receipt, **FLAGS)
