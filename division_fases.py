"""Structural evidence for regular league membership within multi-stage competitions.
Not a division/tier classifier; domestic cups can have a similar shape.
"""
from collections import Counter, defaultdict


def regular_stage(group):
    """Unique largest complete round-robin phase, with no unresolved stage links."""
    stages = group.get('stages', [])
    if (group.get('stage_count', 0) <= 1 or len(stages) != group['stage_count'] or
            group.get('issues') or not group.get('all_stage_links_candidate') or
            any(type(s.get('stage')) is not int or s.get('issues') or
                not s.get('stage_membership_candidate') or not s.get('first') or not s.get('last')
                for s in stages) or
            sum(s['fixtures'] for s in stages) != group['fixtures'] or
            sum(s['played'] for s in stages) != group['played'] or
            len({s['stage'] for s in stages}) != len(stages)):
        return None
    eligible = [s for s in stages if s['double_round_robin_shape'] and
                s['teams'] >= 4 and s['fixtures'] == s['teams'] * (s['teams']-1)]
    if not eligible:
        return None
    largest = max(s['teams'] for s in eligible)
    core = [s for s in eligible if s['teams'] == largest]
    if len(core) != 1:
        return None
    return core[0]


def regular_clubs(group, fixtures, core):
    """Recheck the actual calendar, never select external playoff opponents.
    Called only after an explicit division selection; counts are not proof of tier.
    """
    stages = {s['stage']: s for s in group['stages']}
    by_stage = defaultdict(list)
    team_to_club, club_to_team = {}, {}
    events = set()
    for f in fixtures:
        if f.stage_id not in stages or f.date is None or type(f.played) is not bool:
            raise ValueError('UNRESOLVED_STAGE_FIXTURE')
        if f.home_team_id == f.away_team_id:
            raise ValueError('INVALID_STAGE_TEAM')
        event = (f.home_team_id, f.away_team_id, f.date)
        if event in events:
            raise ValueError('DUPLICATE_STAGE_FIXTURE')
        events.add(event)
        for side in ('home', 'away'):
            team = getattr(f, side+'_team_id'); club = getattr(f, side+'_club_uid')
            if (type(team) is not int or team < 0 or type(club) is not int or club <= 0 or
                    getattr(f, side+'_team_slot') != 0 or
                    team_to_club.setdefault(team, club) != club or
                    club_to_team.setdefault(club, team) != team):
                raise ValueError('AMBIGUOUS_STAGE_CLUB')
        by_stage[f.stage_id].append(f)
    if set(by_stage) != set(stages) or len(events) != group['fixtures'] or len(team_to_club) != group['teams']:
        raise ValueError('INCOMPLETE_STAGE_CALENDAR')
    for sid, rows in by_stage.items():
        s = stages[sid]
        teams = {t for f in rows for t in (f.home_team_id, f.away_team_id)}
        dates = [f.date.isoformat() for f in rows]
        if (len(rows), len(teams), sum(f.played for f in rows), min(dates), max(dates)) != (
                s['fixtures'], s['teams'], s['played'], s['first'], s['last']):
            raise ValueError('STAGE_SUMMARY_MISMATCH')
    pairs = Counter((f.home_team_id, f.away_team_id) for f in by_stage[core['stage']])
    members = {t for pair in pairs for t in pair}
    if set(pairs) != {(a,b) for a in members for b in members if a != b} or set(pairs.values()) != {1}:
        raise ValueError('INCOMPLETE_REGULAR_STAGE')
    return {team_to_club[t] for t in members}


def stage_candidates(calendar, held):
    """Show options for review, not automatic promotion to the selected scope."""
    result = []
    for g in calendar['groups']:
        if g['competition'] not in held or not g['played_strictly_inside']:
            continue
        core = regular_stage(g)
        if core is None:
            continue
        others = [s for s in g['stages'] if s['stage'] != core['stage']]
        result.append(dict(reference=g['competition'], season=g['season'], nation_code=g['nation_code'],
            database_id_candidate=g['database_id_candidate'], regular_stage=core['stage'],
            regular_teams=core['teams'], regular_fixtures=core['fixtures'],
            other_fixtures=g['fixtures']-core['fixtures'], other_team_count=g['teams']-core['teams'],
            later_stages_only=all(s['first'] > core['last'] for s in others),
            exact_regular_tables=core['exact_table_memberships'],
            division_verified=False, write_authorized=False))
    return result
