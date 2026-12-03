"""Explicit first-season scope for a personal career, pinned to its original save.
No database-ID invention, no mode inference, no native or write authorization.
"""
from collections import Counter, defaultdict
from pathlib import Path
import hashlib

POLICY = 'CONFIRMED_PERSONAL_FIRST_SEASON_GROUPS'
FLAGS = dict(write_authorized=False, game_writes=0, division_scope_verified=False,
             native_lineage_verified=False, playable_mode_verified=False)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def table_totals(tables,ref,ids,played):
    """Full table or a disjoint partition of cumulative tables, not guessed split stats."""
    full=[]; parts=set()
    for t in tables:
        if t['competition']!=ref:continue
        rows=t['rows']; members=frozenset(r['team'] for r in rows)
        if not members or len(members)!=len(rows) or not members<=ids:continue
        valid=all(type(r['played']) is int and r['played']==played[r['team']] for r in rows)
        if members==ids:full.append(valid)
        elif valid:parts.add(members)
    if full:return all(full)
    # Distinct cumulative half tables may replace a regular-season table.
    # Only an unambiguous disjoint cover is accepted.
    cover=set()
    for part in parts:
        if cover&part:return False
        cover.update(part)
    return cover==ids


def capture(path, season, refs=None):
    """Use actual club IDs, not name similarity or a synthetic competition ID."""
    import fmsave
    from ligas_jugables import read_catalog_metadata
    from alcance_anual import selected_settings
    path=Path(path); before=digest(path)
    settings=selected_settings(path)
    tables,teams,comps,warnings=read_catalog_metadata(path,annual_identity=True)
    groups=defaultdict(list)
    with fmsave.open(path,strict=True) as s:
        require(s.info.game=='FM27' and s.info.build=='27.1.1+2511875' and s.info.game_date,'Guardado incompatible')
        game_date=s.info.game_date.isoformat()
        for f in s.fixtures():
            if f.season_start_year==season and (refs is None or f.competition_id in refs):
                groups[f.competition_id].append(f)
    selected={r['nation_code'] for r in settings}
    output={}
    for ref,fs in groups.items():
        if type(ref) is not int or ref<0 or ref in (65535,4294967295):continue
        ids={t for f in fs for t in (f.home_team_id,f.away_team_id)}
        if not 4<=len(ids)<=64 or any(len(teams.get(t,[]))!=1 for t in ids):continue
        clubs={t:teams[t][0] for t in ids}
        nations={x['nation_code'] for x in clubs.values()}
        if len(nations)!=1 or not nations<=selected or any(x['gender']!='MEN' or x['slot']!=0 or type(x['club_uid']) is not int or x['club_uid']<=0 for x in clubs.values()):continue
        uids={x['club_uid'] for x in clubs.values()}
        if len(uids)!=len(ids):continue
        if any(f.date is None or type(f.played) is not bool or f.home_team_id==f.away_team_id or f.home_club_uid!=clubs[f.home_team_id]['club_uid'] or f.away_club_uid!=clubs[f.away_team_id]['club_uid'] or f.home_team_slot!=0 or f.away_team_slot!=0 for f in fs):continue
        events={(f.home_team_id,f.away_team_id,f.date) for f in fs}
        if len(events)!=len(fs):continue
        pairs=Counter((f.home_club_uid,f.away_club_uid) for f in fs)
        played=Counter(t for f in fs if f.played for t in (f.home_team_id,f.away_team_id))
        # A table of the complete membership corroborates the final club totals.
        table_ok=table_totals(tables,ref,ids,played)
        output[ref]=dict(ref=ref,season=season,nation_code=next(iter(nations)),database_id=comps.get(ref,{}).get('database_id'),
            clubs=sorted(uids),pairs=[[a,b,n] for (a,b),n in sorted(pairs.items())],fixtures=len(fs),played=sum(f.played for f in fs),
            first=min(f.date for f in fs).isoformat(),last=max(f.date for f in fs).isoformat(),table_totals_match=table_ok)
    require(digest(path)==before,'Guardado cambiado durante lectura')
    return dict(sha=before,date=game_date,settings=settings,groups=output,warnings=warnings,**FLAGS)


def validate_manifest(manifest, initial):
    """Re-read initial save and check all explicitly requested groups and their depth."""
    from perfil_alcance_anual import expected_depths
    require(manifest.get('schema')==1 and manifest.get('policy')==POLICY and manifest.get('write_authorized') is False,'Manifiesto personal incompatible')
    require((manifest['baseline'],manifest['date'],manifest['settings'])==(initial['sha'],initial['date'],initial['settings']),'Manifiesto ajeno al guardado inicial')
    depths=expected_depths(initial['settings']); rows=manifest['groups']; seen=set(); members=set(); covered=defaultdict(set)
    require(bool(rows),'Sin divisiones')
    for r in rows:
        ref=r['ref']; g=initial['groups'].get(ref)
        require(g is not None and ref not in seen and r['season']==manifest['season']==g['season'],'Grupo inicial ausente o repetido')
        require(all(r[k]==g[k] for k in ('nation_code','database_id','clubs','fixtures','first','last')),'Composicion inicial distinta: '+str(ref))
        require(not g['played'] and g['first']>initial['date'],'Grupo con actividad previa o fecha inicial ambigua')
        uids=set(g['clubs']); pairs={(a,b):n for a,b,n in g['pairs']}
        require(len(uids)==len(g['clubs']) and not members&uids,'Club repetido en alcance')
        require(set(pairs)=={(a,b) for a in uids for b in uids if a!=b} and len(set(pairs.values()))==1 and next(iter(pairs.values())) in (1,2),'Calendario inicial no regular')
        tier=r['tier']; require(type(tier) is int and r['nation_code'] in depths and 1<=tier<=depths[r['nation_code']],'Nivel declarado fuera de configuracion')
        covered[r['nation_code']].add(tier); seen.add(ref); members.update(uids)
    require(all(v is not None and covered[n]==set(range(1,v+1)) for n,v in depths.items()),'Faltan niveles de la configuracion declarada')
    return rows


def bind(manifest,initial,career,confirmed):
    from perfil_alcance_anual import valid_career
    valid_career(career); require(confirmed is True,'Confirmacion personal requerida')
    validate_manifest(manifest,initial)
    return dict(manifest,career=career,confirmation='USER_CONFIRMED_PLAYABLE_MALE_GROUPS',**FLAGS)


def resolve(profile,career,initial,final,calendar):
    """First season only: same complete group membership, no guessed ID, no partial write."""
    from diagnosticar_ventana_liga import first_season_window, plan_calendar
    from perfil_alcance_anual import valid_career
    valid_career(career)
    require(profile.get('career')==career and profile.get('confirmation')=='USER_CONFIRMED_PLAYABLE_MALE_GROUPS','Perfil personal no confirmado')
    rows=validate_manifest(profile,initial)
    require(first_season_window(calendar) and (initial['date'],final['date'],final['sha'])==(calendar['start'],calendar['end'],calendar['sha']),'Solo primer ciclo corto con guardados exactos')
    require(initial['settings']==final['settings'],'Configuracion masculina cambiada')
    accepted=[]; held=[]; selected=set()
    for r in rows:
        old=initial['groups'][r['ref']]; want={(a,b):n for a,b,n in old['pairs']}
        candidates=[g for g in final['groups'].values() if g['season']==r['season'] and g['nation_code']==r['nation_code'] and g['clubs']==r['clubs'] and (r['database_id'] is None or g['database_id']==r['database_id'])]
        try:
            require(len(candidates)==1,'MEMBRESIA_FINAL_AUSENTE_O_AMBIGUA')
            g=candidates[0]; ref=g['ref']; require(ref not in selected,'REFERENCIA_DUPLICADA')
            pairs={(a,b):n for a,b,n in g['pairs']}
            require(all(pairs.get(pair,0)>=n for pair,n in want.items()),'CALENDARIO_INICIAL_INCOMPLETO')
            require(g['played']==g['fixtures'] and g['table_totals_match'],'TEMPORADA_O_TABLA_FINAL_NO_CORROBORADA')
            # Permit a missing native ID only after the actual initial and final
            # membership and complete calendar/table were checked above.
            scoped=dict(calendar,personal_first_season_refs=[ref]); plan=plan_calendar(scoped,ref)
            require(plan['seasons']==[r['season']] and plan['mode']=='COMPLETE_SEASON_BUCKET_CANDIDATE','PERIODO_NO_CORROBORADO')
            selected.add(ref); accepted.append(dict(initial_ref=r['ref'],reference=ref,clubs=g['clubs'],label=r['label']))
        except (ValueError,TypeError,KeyError) as e:
            held.append(dict(initial_ref=r['ref'],label=r['label'],reason=str(e)))
    return dict(status='PERSONAL_SCOPE_COMPLETE_CANDIDATE' if not held else 'PERSONAL_SCOPE_HELD',accepted=accepted,held=held,**FLAGS)


def resolve_saves(first,last,calendar,profile,career):
    season=profile['season']; initial=capture(first,season,{r['ref'] for r in profile['groups']}); final=capture(last,season)
    result=resolve(profile,career,initial,final,calendar)
    if result['held']:
        raise ValueError('Alcance personal incompleto; no escribir: '+repr(result['held']))
    selection=sorted((u,r['reference']) for r in result['accepted'] for u in r['clubs'])
    calendar['personal_first_season_refs']=sorted(r['reference'] for r in result['accepted'])
    return selection,result
