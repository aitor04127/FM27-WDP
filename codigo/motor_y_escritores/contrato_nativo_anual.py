"""Compact general annual PA plan. Export only: no process access or write authorization."""
from transaccion_anual import (BUILD, LIMIT, prepare_core, apply_expected, ordered,
                               native_digest, require)


def _wire_value(value):
    """The native canonical JSON contract permits integers, not floats."""
    if isinstance(value, dict):
        require(all(type(k) is str for k in value), "Clave JSON invalida")
        for v in value.values(): _wire_value(v)
    elif isinstance(value, list):
        for v in value: _wire_value(v)
    else:
        require(value is None or type(value) in (str, int, bool), "Valor JSON no admitido")
        if type(value) is int:
            require(-(2**63) <= value < 2**64, "Entero fuera del contrato nativo")


def compact_plan(schedule, state, snapshot, changes):
    return _compact(schedule,state,snapshot,changes,observed=False)


def compact_observed_plan(schedule,state,snapshot,changes):
    """Only for the read-only local coordinator. No registered-career promotion."""
    return _compact(schedule,state,snapshot,changes,observed=True)


def _compact(schedule,state,snapshot,changes,*,observed):
    initial, rows, cid, year, ck, due = prepare_core(schedule, state, snapshot, changes, observed=observed)
    expected = apply_expected(initial, rows)
    plan = dict(schema=1, scope='ANNUAL_PA_PREFLIGHT_ONLY', build=BUILD,
                career=cid, cycle_year=year, checkpoint=ck, due_date=due.isoformat(),
                date=state['date'], loads=state['loads'], batch_limit=LIMIT,
                write_authorized=False, permanent_write_authorized=False,
                native_save_identity_verified=False, baseline=ordered(initial), changes=rows,
                expected_sha=native_digest(ordered(expected)))
    # Native side hashes this exact representation (sorted keys, UTF-8, no floats).
    _wire_value(plan)
    plan['plan_sha'] = native_digest(plan)
    return plan
