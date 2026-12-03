"""Observaciones parciales en ligas declaradas. Nunca se usan para penalizar PA."""
from collections import Counter, defaultdict
from datetime import date
import hashlib
from pathlib import Path


def observed_minutes(fixtures, matches, players, stages, start, end):
    """Join the shared competition reference, date and opponent. Check fixture stage separately."""
    opponents = defaultdict(list)
    for f in fixtures:
        if not (f.played and f.date and start < f.date < end and
                f.stage_id in stages and stages[f.stage_id] == f.competition_id):
            continue
        if f.home_team_id == f.away_team_id:
            continue
        for own, rival in [('home', 'away'), ('away', 'home')]:
            key = (f.competition_id, f.date, getattr(f, rival + '_team_id'))
            opponents[key].append((getattr(f, own + '_club_uid'), getattr(f, own + '_team_slot'),
                                   getattr(f, rival + '_team_slot')))

    days = defaultdict(list)
    held = Counter()
    coverage = Counter()
    references = set(stages.values())
    all_days = Counter()
    for m in matches:
        coverage['reader_rows'] += 1
        if m.player_uid not in players or not m.has_stats or not start < m.date < end:
            continue
        uid, name = players[m.player_uid]
        coverage['selected_players_with_stats_in_window'] += 1
        all_days[uid, m.date] += 1
        if m.competition_id not in references:
            continue
        coverage['selected_competition_rows'] += 1
        # A conflicting second record on the same day invalidates both.
        rows = days[uid, m.date]
        rivals = opponents.get((m.competition_id, m.date, m.opponent_team_id), ())
        if (len(rivals) != 1 or rivals[0][1:] != (0, 0) or not rivals[0][0]
                or name != m.player_name or not m.stats_in_range
                or type(m.minutes) is not int or not 1 <= m.minutes <= 130):
            rows.append(None)
        else:
            rows.append((rivals[0][0], m.minutes))

    clubs = defaultdict(Counter)
    runs = defaultdict(list)
    for (uid, day), records in sorted(days.items()):
        if all_days[uid, day] != 1 or len(records) != 1 or records[0] is None:
            held['ambiguous_or_unusable_player_day'] += 1
            continue
        club, minutes = records[0]
        clubs[uid][club] += minutes
        history = runs[uid]
        if not history or history[-1]['club_uid'] != club:
            history.append(dict(club_uid=club, first_observed=day.isoformat(), last_observed=day.isoformat(), matches=0, minutes=0))
        history[-1]['last_observed'] = day.isoformat()
        history[-1]['matches'] += 1
        history[-1]['minutes'] += minutes
    return dict(observed_club_runs=[dict(uid=u, runs=rs, full_stints_verified=False) for u,rs in sorted(runs.items()) if len(rs)>1], observed=[dict(uid=u, clubs=dict(sorted(t.items())),
                               minutes=sum(t.values())) for u,t in sorted(clubs.items())],
                coverage=dict(coverage), held=dict(held), complete_annual_coverage=False, write_authorized=False)


def capture(path, snapshots, calendar, selection):
    import fmsave
    path = Path(path)
    def digest():
        with path.open('rb') as stream:
            return hashlib.file_digest(stream, 'sha256').hexdigest()
    old, current = snapshots
    if digest() != current['sha'] or current['sha'] != calendar['sha']:
        raise ValueError('El archivo no corresponde a la captura final.')
    refs = {ref for club, ref in selection}
    owners = defaultdict(set)
    for g in calendar['groups']:
        if g['competition'] in refs and g['all_stage_links_candidate']:
            for s in g['stages']:
                owners[s['stage']].add(g['competition'])
    stages = {s:next(iter(v)) for s,v in owners.items() if len(v)==1}
    def identities(snapshot):
        grouped = defaultdict(list)
        for r in snapshot['players']:
            grouped[r['uid']].append(r)
        return {u:rs[0] for u,rs in grouped.items() if type(u) is int and u>0 and len(rs)==1}
    a, b = map(identities, (old,current))
    lookup = {}
    counts = Counter(r['reader'] for r in current['players'])
    for u in a.keys() & b.keys():
        p,q = a[u], b[u]
        if (q['birth'] and q['name'] and (p['birth'],p['name'])==(q['birth'],q['name'])
                and counts[q['reader']]==1):
            lookup[q['reader']] = (u, q['name'])
    with fmsave.open(path, strict=True) as save:
        if save.info.game!='FM27' or save.info.build!=current['build'] or str(save.info.game_date)!=current['game_date']:
            raise ValueError('Versión o fecha incompatibles.')
        result = observed_minutes(save.fixtures(), save.player_match_stats(), lookup, stages,
                                  date.fromisoformat(old['game_date']), save.info.game_date)
    if digest()!=current['sha']:
        raise ValueError('El guardado ha cambiado durante la lectura.')
    return result
