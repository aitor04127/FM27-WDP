"""Read-only annual club-stint aggregation and participation PA previews.
The caller must establish the exact, disjoint statistical intervals and availability.
This module does not infer those facts from missing rows or a transfer alone.
"""
from datetime import date
from motor_oficial import MODE, KINDS, FIELDS, FLAGS, check_counts, integer

LOW_MINUTES = 900  # existing minimum; provisional participation calibration


def _date(value):
    if not isinstance(value, str):
        raise ValueError('INVALID_DATE')
    d = date.fromisoformat(value)
    if d.isoformat() != value:
        raise ValueError('INVALID_DATE')
    return d


def _parts(parts):
    if not isinstance(parts, dict) or set(parts) != set(KINDS):
        raise ValueError('INVALID_OFFICIAL_BUCKETS')
    for t in parts.values():
        check_counts(t)
    return parts


def _total(parts):
    return check_counts({k: sum(t[k] for t in parts.values()) for k in FIELDS})


def combine_stints(uid, start, end, stints):
    """Merge a complete partition of [start,end), including explicit unattached spells.

    Input verification flags are contractual assertions, not native proof. The result
    remains diagnostic. Overlapping club totals cannot be safely added without
    independently deduplicated match evidence, and therefore are rejected here.
    """
    if not integer(uid, 1, 2**63-1):
        raise ValueError('INVALID_IDENTITY')
    first, last = _date(start), _date(end)
    if not 365 <= (last-first).days <= 366:
        raise ValueError('INVALID_ANNUAL_WINDOW')
    if not stints:
        raise ValueError('MISSING_STINTS')
    ordered = sorted(stints, key=lambda x: _date(x['start']))
    cursor = first
    parts = {kind: dict.fromkeys(FIELDS, 0) for kind in KINDS}
    seen = set()
    clubs = []
    for s in ordered:
        if not integer(s.get('uid'), 1, 2**63-1) or s['uid'] != uid or not integer(s.get('club_uid'), 0, 2**63-1):
            raise ValueError('STINT_IDENTITY_MISMATCH')
        if s.get('write_authorized') is not False or any(s.get(k) is not True for k in ('identity_verified','period_verified','coverage_verified')):
            raise ValueError('UNVERIFIED_STINT')
        key = s.get('source_id')
        if not isinstance(key, str) or not key or key in seen:
            raise ValueError('DUPLICATE_OR_MISSING_SOURCE')
        seen.add(key)
        a, b = _date(s['start']), _date(s['end'])
        if a != cursor or b <= a or b > last:
            raise ValueError('GAP_OR_OVERLAP')
        p = _parts(s.get('by_kind'))
        if s['club_uid'] == 0 and any(_total(p).values()):
            raise ValueError('UNATTACHED_WITH_CLUB_STATS')
        for kind in KINDS:
            for k in FIELDS:
                parts[kind][k] += p[kind][k]
        if s['club_uid'] and s['club_uid'] not in clubs:
            clubs.append(s['club_uid'])
        cursor = b
    if cursor != last:
        raise ValueError('GAP_OR_OVERLAP')
    combined = _total(parts)
    n = combined['rated_appearances']
    return dict(uid=uid, window=[start,end], clubs=clubs, stint_count=len(ordered),
                by_kind=parts, combined=combined,
                appearances=combined['starts']+combined['substitute_appearances'],
                average_rating=combined['rating_tenths']/(10*n) if n else None,
                statistics_mode=MODE, status='OFFICIAL_STINT_SUM_DIAGNOSTIC_ONLY', **FLAGS)


def _availability(e, uid, season):
    return (isinstance(e, dict) and type(e.get('uid')) is int and e['uid']==uid
            and type(e.get('season')) is int and e['season']==season
            and all(e.get(k) is True for k in ('identity_verified','window_verified',
                'coverage_verified','eligible_scope_verified','all_teams_covered',
                'available_full_period','injury_status_known'))
            and e.get('major_injury') is False)


def preview_participation(row, evidence=None, prior=()):
    """Separate continuity preview, not a rating-based comparison or write plan.

    900 minutes is the existing sample minimum. Provisional PA loss: 1 for low
    minutes, 2 for no appearances, +1 per proven consecutive low-participation
    year (maximum 6 total), capped by CA. Unknown medical/coverage evidence
    never authorizes or generates a negative proposal. Reserve/youth official
    minutes can be provided independently, without altering first-team ratings.
    """
    if row.get('statistics_mode') != MODE or row.get('write_authorized') is not False:
        raise ValueError('INVALID_OFFICIAL_CONTRACT')
    uid, season, ca, pa = (row.get(k) for k in ('uid','season','ca','pa'))
    if not (integer(uid,1,2**63-1) and integer(season,1900,3000)
            and integer(ca,1,200) and integer(pa,ca,200)):
        raise ValueError('INVALID_PLAYER')
    t = _total(_parts(row.get('by_kind')))
    if check_counts(row.get('combined')) != t:
        raise ValueError('OFFICIAL_TOTAL_MISMATCH')
    apps = t['starts']+t['substitute_appearances']; mins = t['minutes']
    result = dict(uid=uid, season=season, official_minutes=mins,
                  official_appearances=apps, ca_before=ca, pa_before=pa,
                  new_ca=ca, delta_ca=0, **FLAGS)
    if mins >= LOW_MINUTES:
        return dict(result, status='NOT_LOW_MINUTES')
    if not _availability(evidence,uid,season):
        return dict(result, status='HELD_LOW_PARTICIPATION_UNVERIFIED')
    extra = evidence.get('extra_official_minutes')
    extra_apps = evidence.get('extra_official_appearances')
    if not integer(extra,0,100000) or not integer(extra_apps,0,1000) or (extra>0 and not extra_apps):
        return dict(result,status='HELD_LOW_PARTICIPATION_UNVERIFIED')
    total=mins+extra
    if total>=LOW_MINUTES:
        return dict(result,status='NOT_LOW_MINUTES_ALL_TEAMS',continuity_minutes=total)
    # Only consecutive, fully evidenced seasons increase the loss.
    streak=1
    for e in prior:
        if streak>=5 or not _availability(e,uid,season-streak):
            break
        m=e.get('total_official_minutes')
        if not integer(m,0,LOW_MINUTES-1):
            break
        streak+=1
    zero=not apps and not extra_apps and total==0
    loss=min(6,(2 if zero else 1)+streak-1,pa-ca)
    return dict(result,status='OFFICIAL_PARTICIPATION_PA_PREVIEW_ONLY',
                continuity_minutes=total,streak=streak,zero_participation=zero,
                new_pa=pa-loss,delta_pa=-loss,calibration='PROVISIONAL_900_MINUTES')
