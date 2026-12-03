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


def candidate_calendar(reg, career, sha, game_date, settings_path):
    """Hypothetical calendar from registry root, never a cycle reservation.

    Caller supplies a *candidate* (not a verified checkpoint). The date is
    the observed date, not necessarily today's live game date. No ledger read
    or write, no preflight, no selection of a parent or eligibility.
    """
    from registro import hex_valid
    base = dict(policy=POLICY, scope='candidate_calendar_only',
                registration_authorized=False, native_lineage_verified=False,
                ui_authorized=False, game_writes=0, applied_ledger_verified=False,
                **FLAGS)
    if not isinstance(career, str) or not career:
        return dict(base, status='WAITING_REGISTERED_CAREER_CANDIDATE')
    try:
        hex_valid(sha); as_date(game_date)
        rows = [dict(x) for x in reg.execute('SELECT * FROM checkpoint WHERE career=?', (career,))]
        roots = [x for x in rows if x['parent'] is None]
        if len(roots) != 1:
            raise ValueError('Raiz registrada no unica')
        root = roots[0]
        bysha = {x['sha']: x for x in rows}
        for row in rows:
            chain = ancestors(reg, row['sha'])
            if any(x['career'] != career or x['build'] != root['build'] or x['sha'] not in bysha for x in chain) or chain[-1]['sha'] != root['sha']:
                raise ValueError('Cadena registrada incompatible')
            if any(as_date(a['date']) < as_date(b['date']) for a,b in zip(chain, chain[1:])):
                raise ValueError('Cronologia registrada incompatible')
        exact = reg.execute('SELECT career,date FROM checkpoint WHERE sha=?', (sha,)).fetchone()
        if exact is not None and (exact['career'], exact['date']) != (career, game_date):
            raise ValueError('Archivo candidato contradice registro')
        month, day = load_settings(settings_path)
        calendar = schedule(game_date, root['date'], month, day)
        # Do not publish the existing DATE_REACHED_READ_ONLY gate or a usable
        # checkpoint/career pair. The planner and writer must not consume this.
        return dict(base, status='CONDITIONAL_CALENDAR_ONLY', career_candidate=career,
                    file_candidate_sha=sha, reference_root_sha=root['sha'],
                    calendar_if_same_career={k:calendar[k] for k in ('game_date','first_registered_date','day','month','cycle_year','due_date','next_due_date')},
                    date_reached_if_same_career=calendar['status']=='DATE_REACHED_READ_ONLY')
    except (OSError, ValueError, TypeError, KeyError, OverflowError) as exc:
        return dict(base, status='BLOCKED_CANDIDATE_CALENDAR', error=str(exc)[:300])


def calendar_from_advice(reg, advice, date, settings_path):
    """Only a corroborated file suggestion, including partial LOAD, is accepted."""
    from identidad_carrera import FLAGS as AF
    m = advice.get('multifactor')
    if not isinstance(m,dict) or any(type(x.get(k)) is not type(v) or x[k]!=v for x in (advice,m) for k,v in AF.items()):
        return None
    if advice.get('status') not in ('CAREER_CANDIDATE_ONLY','EXACT_REGISTERED_POPULATION_CANDIDATE','NAME_VARIANT_REGISTERED_POPULATION_CANDIDATE') or m.get('career_candidate')!=advice.get('career_candidate'):
        return None
    if m.get('status')=='MULTIFACTOR_FILE_CANDIDATE_ONLY':
        if m.get('name_observation')!='CORRELATED_EVENT_AND_FULL_POPULATION' or m.get('partial_file_candidate') is not None:return None
        sha=m.get('file_candidate')
    elif m.get('status')=='MULTIFACTOR_PARTIAL_FILE_CANDIDATE_ONLY':
        if m.get('name_observation')!='CORRELATED_EVENT_AND_PARTIAL_POPULATION' or m.get('file_candidate') is not None:return None
        sha=m.get('partial_file_candidate')
    else:return None
    if not sha or m.get('selected_parent') is not None or m.get('selected_checkpoint') is not None:return None
    candidates=[c for c in m.get('candidates',[]) if c.get('sha')==sha and c.get('date')==date]
    if len(candidates)!=1:return None
    return candidate_calendar(reg,advice.get('career_candidate'),sha,date,settings_path)
