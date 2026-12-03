"""Read-only retained match audit. Never infer complete seasons or official category from shape."""
import argparse
from collections import Counter, defaultdict
from datetime import date
import hashlib
import json
from pathlib import Path
import warnings

from auditar_movilidad_oficial import unique
from diagnosticar_oficiales import check_totals, add

ROOT = Path(__file__).resolve().parent
E = ROOT / 'evidencia'
BASE = E / 'motor_oficial_20261202/divisiones'
MAPPING = E / 'niveles_divisiones_20261203/mapeo_declarado.json'
CALENDAR = E / 'fases_periodos_20261202/Girona_2028.json'
PREVIEW = E / 'beta_deportiva_supervisada/girona.json'


def load(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))


def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def identity_lookup(old, cur):
    a, b = unique(old['players'], 'uid'), unique(cur['players'], 'uid')
    counts = Counter(p['reader'] for p in cur['players'])
    return {p['reader']: (uid, p['name'], a[uid]['team'] != p['team'])
            for uid, p in b.items() if uid in a and p['birth'] and p['name']
            and (p['birth'], p['name']) == (a[uid]['birth'], a[uid]['name'])
            and type(p['reader']) is int and counts[p['reader']] == 1}


def declared_leagues(mapping, old, cur):
    if (mapping['baseline'], mapping['checkpoint'], mapping['build']) != (old['sha'], cur['sha'], cur['build']):
        raise ValueError('MAPPING_CHECKPOINT_MISMATCH')
    refs = {(r['reference'], r['season']) for r in mapping['divisions']}
    if len(refs) != len(mapping['divisions']) or any(type(r) is not int or r < 0 or r in (65535,4294967295) or type(y) is not int for r,y in refs):
        raise ValueError('INVALID_DECLARED_LEAGUES')
    return refs


def historical_scope(mapping, old, cur, calendar, preview):
    """Keep the old explicit Austria/Brazil references, including the calendar-year rollover."""
    from diagnosticar_ventana_liga import plan_calendar
    if ((calendar['sha'],calendar['build'],calendar['start'],calendar['end']) !=
            (cur['sha'],cur['build'],old['game_date'],cur['game_date']) or
            (preview['origen'],preview['final'],preview['ventana']) !=
            (old['sha'],cur['sha'],[old['game_date'],cur['game_date']]) or
            calendar.get('write_authorized') is not False or preview.get('write_authorized') is not False):
        raise ValueError('HISTORICAL_SCOPE_MISMATCH')
    refs=declared_leagues(mapping,old,cur)
    for ref in {r for _,r in preview['seleccion']}:
        refs.update((ref,y) for y in plan_calendar(calendar,ref)['seasons'])
    return refs


def counts(m):
    """Retained counters, not a verified seasonal total. Missing rating is not zero rating."""
    if (m.stats_in_range is not True or type(m.minutes) is not int or not 1 <= m.minutes <= 130
            or any(type(v) is not int or not 0 <= v <= 130 for v in (m.goals, m.assists))):
        raise ValueError('INVALID_MATCH_COUNTERS')
    entered = m.entered_at_minute
    if entered is not None and (type(entered) is not int or not 1 <= entered <= 130):
        raise ValueError('INVALID_ENTRY_MINUTE')
    rating = m.rating
    if rating is not None and (type(rating) not in (int,float) or not 1 <= rating <= 10 or abs(rating*10-round(rating*10)) > 1e-8):
        raise ValueError('INVALID_RATING')
    return check_totals(dict(starts=int(entered is None), substitute_appearances=int(entered is not None),
                            minutes=m.minutes, goals=m.goals, assists=m.assists,
                            rated_appearances=int(rating is not None), rating_tenths=round(rating*10) if rating is not None else 0))


def audit(fixtures, matches, stages, players, declared, start, end):
    """Join across both reference spaces, reject conflicting interpretations; no PA route."""
    if not 365 <= (end-start).days <= 366:
        raise ValueError('INVALID_WINDOW')
    owners = defaultdict(list)
    for s in stages:
        owners[s.id].append(s.competition_id)
    index = defaultdict(list)
    held, coverage = Counter(), Counter()
    for f in fixtures:
        if f.played is not True or f.date is None or not start < f.date < end:
            continue
        # All played fixtures are indexed, including unresolved ones, so they can veto ambiguity.
        valid = (type(f.stage_id) is int and type(f.competition_id) is int
                 and f.competition_id not in (65535,4294967295) and f.competition_id >= 0
                 and owners[f.stage_id] == [f.competition_id]
                 and f.home_team_id != f.away_team_id)
        for own,rival in (('home','away'),('away','home')):
            club, team, slot = (getattr(f,own+'_'+k) for k in ('club_uid','team_id','team_slot'))
            oppclub, opp, oppslot = (getattr(f,rival+'_'+k) for k in ('club_uid','team_id','team_slot'))
            entry = (f.stage_id,f.competition_id,f.season_start_year,team,club,slot,oppclub,oppslot)
            valid_side = (valid and type(club) is int and club>0 and type(oppclub) is int and oppclub>0
                          and type(slot) is int and slot>=0 and type(oppslot) is int and oppslot>=0)
            # Keep two namespaces separate; avoid counting one fixture twice if ids coincide.
            for ref in {f.stage_id,f.competition_id} - {None}:
                index[ref,f.date,opp].append((entry,valid_side))
    days = defaultdict(list)
    for m in matches:
        coverage['reader_rows'] += 1
        if m.player_uid not in players or m.has_stats is not True:
            continue
        uid,name,mover = players[m.player_uid]
        if m.date in (start,end):
            coverage['boundary_rows'] += 1
        if not start < m.date < end:
            continue
        coverage['linked_rows_in_window'] += 1
        days[uid,m.date].append((m,name,mover))
    accepted = []
    unresolved = Counter()
    def reject(m, reason):
        held[reason] += 1
        unresolved[m.competition_id,reason] += 1
    for (uid,day), ms in sorted(days.items()):
        if len(ms)!=1:
            for m,_,_ in ms:reject(m,'DUPLICATE_OR_CONFLICTING_PLAYER_DAY')
            continue
        m,name,mover=ms[0]
        if m.player_name!=name:
            reject(m,'PLAYER_NAME_MISMATCH');continue
        found=index.get((m.competition_id,day,m.opponent_team_id),[])
        if len(found)!=1 or not found[0][1]:
            reject(m,'NO_UNIQUE_VALID_FIXTURE');continue
        (stage,ref,season,team,club,slot,oppclub,oppslot),_=found[0]
        if m.opponent_club_uid != oppclub or m.opponent_team_slot != oppslot:
            reject(m,'OPPONENT_IDENTITY_MISMATCH');continue
        try:t=counts(m)
        except (ValueError,TypeError,OverflowError):
            reject(m,'INVALID_MATCH_COUNTERS');continue
        # The declared map applies only to its exact historical checkpoint and season.
        kind='DECLARED_LEAGUE_CANDIDATE' if (ref,season) in declared and slot==oppslot==0 else 'UNCLASSIFIED'
        accepted.append(dict(uid=uid,date=day.isoformat(),mover=mover,stage=stage,reference=ref,
                             season=season,team=team,club=club,slot=slot,opponent_team=m.opponent_team_id,
                             opponent_club=oppclub,opponent_slot=oppslot,
                             reference_join='BOTH' if stage==ref else ('COMPETITION' if m.competition_id==ref else 'STAGE'),
                             category=kind,counters=t))
    groups=defaultdict(list); by_player=defaultdict(set); mover_groups=defaultdict(list)
    for r in accepted:
        groups[r['reference'],r['season'],r['category']].append(r)
        if r['mover']:
            by_player[r['uid']].add(r['club'])
            mover_groups[r['uid'],r['club'],r['slot'],r['category']].append(r)
    summary=[dict(reference=k[0],season=k[1],category=k[2],rows=len(v),players=len({r['uid'] for r in v}),
                  clubs=len({r['club'] for r in v}),first_team_rows=sum(r['slot']==0 and r['opponent_slot']==0 for r in v),
                  counters=add(*(r['counters'] for r in v))) for k,v in sorted(groups.items(),key=lambda x:repr(x[0]))]
    mover_rows=[dict(uid=k[0],club=k[1],slot=k[2],category=k[3],rows=len(v),
                     first=v[0]['date'],last=v[-1]['date'],counters=add(*(r['counters'] for r in v)))
                for k,v in sorted(mover_groups.items())]
    assert len(accepted)+sum(held.values())==coverage['linked_rows_in_window']
    return dict(status='RETAINED_MATCH_AUDIT_ONLY',coverage=dict(coverage),held=dict(held),
                matched_rows=len(accepted),join_modes=dict(Counter(r['reference_join'] for r in accepted)),
                declared_league_rows=sum(r['category']=='DECLARED_LEAGUE_CANDIDATE' for r in accepted),
                unclassified_rows=sum(r['category']=='UNCLASSIFIED' for r in accepted),
                movers_with_matches=len(by_player),movers_with_multiple_clubs=sum(len(v)>1 for v in by_player.values()),
                by_reference=summary,rows=accepted,mover_activity=mover_rows,
                unresolved_references=[dict(raw_reference=k[0],reason=k[1],rows=v) for k,v in sorted(unresolved.items())],
                complete_annual_coverage=False,
                period_verified=False,division_verified=False,native_save_identity_verified=False,
                write_authorized=False,game_writes=0)


def capture(path, old, cur, mapping, *, calendar=None, preview=None):
    if old['build']!=cur['build'] or old['sha']==cur['sha'] or sha(path)!=cur['sha']:
        raise ValueError('CHECKPOINT_MISMATCH')
    if (calendar is None)!=(preview is None):
        raise ValueError('INCOMPLETE_HISTORICAL_SCOPE')
    declared=declared_leagues(mapping,old,cur) if calendar is None else historical_scope(mapping,old,cur,calendar,preview)
    import fmsave
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        with fmsave.open(path,strict=True) as s:
            if s.info.game!='FM27' or s.info.build!=cur['build'] or str(s.info.game_date)!=cur['game_date']:
                raise ValueError('BUILD_OR_DATE_MISMATCH')
            print('Leyendo calendario y fases...',flush=True)
            fixtures, stages=s.fixtures(), s.stages()
            print('Leyendo historiales retenidos de partidos...',flush=True)
            result=audit(fixtures,s.player_match_stats(),stages,identity_lookup(old,cur),declared,
                         date.fromisoformat(old['game_date']),s.info.game_date)
    if sha(path)!=cur['sha']:
        raise ValueError('SAVE_CHANGED')
    return dict(result,declared_reference_seasons=[list(x) for x in sorted(declared)],baseline=old['sha'],checkpoint=cur['sha'],build=cur['build'],window=[old['game_date'],cur['game_date']],warnings=dict(Counter(w.category.__name__ for w in caught)))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--save',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    if a.output.exists():raise ValueError('OUTPUT_ALREADY_EXISTS')
    r=capture(a.save,load(BASE/'old_players.json'),load(BASE/'current_players.json'),load(MAPPING),calendar=load(CALENDAR),preview=load(PREVIEW))
    with a.output.open('x',encoding='utf-8') as f:json.dump(r,f,ensure_ascii=False,indent=2,allow_nan=False)
    print(json.dumps({k:v for k,v in r.items() if k not in ('rows','by_reference','mover_activity','unresolved_references')},indent=2))
    print('Informe:',a.output)

if __name__=='__main__':main()
