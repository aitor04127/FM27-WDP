"""Annual game-calendar policy. Diagnostic only; never authorizes or records writes."""
import datetime as dt
import json
from registro import ancestors, date_valid

DEFAULT_DAY = 20
DEFAULT_MONTH = 6
POLICY = 'ANNUAL_GAME_DATE'
FLAGS = dict(write_authorized=False, native_save_identity_verified=False,
             season_closure_verified=False, production_eligible=0)


def as_date(value):
    date_valid(value)
    return dt.date(value // 10000, value // 100 % 100, value % 100)


def load_settings(path):
    if not path.exists():
        return DEFAULT_MONTH, DEFAULT_DAY
    obj = json.loads(path.read_text(encoding='utf-8-sig'))
    if not isinstance(obj, dict) or set(obj) != {'schema', 'month', 'day'} or type(obj['schema']) is not int or obj['schema'] != 1:
        raise ValueError('Configuracion anual invalida')
    month, day = obj['month'], obj['day']
    if type(month) is not int or type(day) is not int:
        raise ValueError('Fecha anual invalida')
    dt.date(2001, month, day)  # Reject Feb 29: must exist every year.
    return month, day


def schedule(game_date, first_registered_date, month=DEFAULT_MONTH, day=DEFAULT_DAY):
    now, first = as_date(game_date), as_date(first_registered_date)
    if first > now or type(month) is not int or type(day) is not int:
        raise ValueError('Fecha o continuidad invalida')
    dt.date(2001, month, day)
    this = dt.date(now.year, month, day)
    latest = this if now >= this else dt.date(now.year - 1, month, day)
    next_due = dt.date(latest.year + 1, month, day)
    # No retroactive application to cycles already due at first registration.
    eligible = latest > first
    # Stable ID within a calendar year, independent of month/day setting and checkpoint.
    # The future applied ledger must reject older/equal completed cycles across branches.
    return dict(policy=POLICY, status='DATE_REACHED_READ_ONLY' if eligible else 'WAITING_FIRST_ANNUAL_DATE',
                day=day, month=month, game_date=now.isoformat(), first_registered_date=first.isoformat(),
                cycle_year=latest.year if eligible else None,
                due_date=latest.isoformat() if eligible else next_due.isoformat(),
                next_due_date=next_due.isoformat(), closure_required=False,
                applied_ledger_verified=False, **FLAGS)


def assess_date(reg, state, settings_path):
    if state.get('status') != 'KNOWN_STATE_READ_ONLY' or state.get('local_enabled') is not True or state.get('write_authorized') is not False:
        return dict(policy=POLICY, status='WAITING_KNOWN_ENABLED_STATE', **FLAGS)
    try:
        month, day = load_settings(settings_path)
        chain = ancestors(reg, state['checkpoint'])
        if not chain or any(x['career'] != state['career'] for x in chain) or chain[0]['date'] != state['date'] or chain[0]['count'] != state['count']:
            raise ValueError('Cadena incompatible')
        if any(a['date'] < b['date'] for a,b in zip(chain, chain[1:])):
            raise ValueError('Cronologia incompatible')
        return dict(career=state['career'], checkpoint=state['checkpoint'],
                    **schedule(state['date'], chain[-1]['date'], month, day))
    except (OSError, ValueError, TypeError, KeyError, OverflowError) as exc:
        return dict(policy=POLICY, status='BLOCKED_DATE_POLICY', error=str(exc)[:300], **FLAGS)
