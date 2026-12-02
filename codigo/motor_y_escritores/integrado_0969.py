"""One read-only engine entrypoint. Exact reference uses historical experiments;
other pairs use explicit scope and local active statistics only."""
import argparse, json
from pathlib import Path
from comparar import SAVES
from extraer_temporada import read_save, sha, verify_motor, prepare, date
from contrastar_historial import archive_read
from ligas_jugables import catalog, read_catalog_metadata
from evaluar_jugables import scope_members, preview_rows, SCOPE
from recuperar_jugables import recovered, decisions
from auditar_avanzado import enrich
from inteligencia_historica import past_pool, observations
from contexto_club import contexts, audit as club_audit
from inteligencia_medica import medical_audit
from inteligencia_desarrollo import audit as development_audit
from movilidad_cantera import audit as mobility_audit, isolated_previews
from equilibrio_anual import annual_preview
from alcance_configurable import known_selection, parse_selection
from alcance_anual import resolve_annual, selected_settings
from perfil_alcance_anual import reuse_profile, depth_coverage

FLAGS=dict(write_authorized=False,native_save_identity_verified=False,season_closure_verified=False,automatic_playable_detection=False)

def selected_from_report(report, old, cur, inventory):
    if not isinstance(report,dict) or report.get('tool')!='WDP 0.9.68 configurable scope' or report.get('scope_source')!='manual_confirmation_current_pair' or report.get('write_authorized') is not False:
        raise ValueError('Se requiere confirmacion manual v0.9.68')
    e=report['extraction']
    if (e['baseline'],e['checkpoint'],e['start'],e['end'])!=(old['sha'],cur['sha'],old['game_date'],cur['game_date']):raise ValueError('Alcance de otro guardado')
    return parse_selection(','.join(f'{k}:{v[1]}' for k,v in report['selected'].items()),inventory)

def make_result(report, annual, rows, scope, **extra):
    by={r['uid']:r for r in rows}
    if len(by)!=len(rows):raise ValueError('UID repetido')
    out=[]
    for r in annual['rows']:
        x=by[r['uid']]
        if r['competition'] not in scope or r['write_authorized'] is not False:raise ValueError('Fuera de alcance')
        out.append(dict(r,birth=x['birth'],season_start=x['season_start'],name=x.get('name')))
    return dict(schema=1,version='0.9.69',extraction=report,scope={str(k):v for k,v in scope.items()},annual=dict(annual,rows=out),**extra,**FLAGS)

def scope_coverage(settings, selection, diagnostics, profile_held):
    """Report incomplete scope explicitly. This is not proof of native selection."""
    expected={r['nation_code'] for r in settings}
    active=[d for d in diagnostics.values() if d['status']=='annual_membership_candidate']
    held=[dict(competition=c,reason=d['status']) for c,d in diagnostics.items() if d['status']!='annual_membership_candidate']
    missing=sorted(expected-{d['nation_code'] for d in active})
    depth=depth_coverage(settings,[dict(nation_code=d['nation_code'],database_id=c) for c,d in diagnostics.items() if d['status']=='annual_membership_candidate'])
    short=[r for r in depth if r['missing_minimum']]
    return dict(status='SCOPE_PARTIAL_OR_UNAVAILABLE' if held or profile_held or missing or short else 'SCOPE_CANDIDATES_COVER_CONFIRMED_PROFILE',
                selected=len(selection)+len(profile_held),available=len(active),held=len(held)+len(profile_held),
                held_competitions=held,unresolved_profile=profile_held,missing_country_candidates=missing,depth_candidates=depth,missing_level_candidates=short,
                division_scope_verified=False,rolling_period_verified=False,write_authorized=False)


def evaluate_pair(baseline,current,selection_report=None, *, scope_profile=None, career=None):
    verify_motor();old=read_save(baseline,True);cur=read_save(current,True)
    exact=known_selection(old,cur) is not None
    if exact and (len(old['players']),len(cur['players']))!=(SAVES[0][3],SAVES[2][3]):raise ValueError('Poblacion de referencia incompatible')
    if not exact and selection_report is None and scope_profile is None:raise ValueError('Alcance de ligas masculinas seleccionadas pendiente de confirmar')
    original,_,report=prepare(old,cur);tables,teams,comps,w=read_catalog_metadata(current,annual_identity=not exact);start,end=map(date,(old['game_date'],cur['game_date']))
    inventory=catalog(cur,tables,teams,comps,original,start,end)
    if exact:
        members,diag=scope_members(cur,inventory,start,end)
    else:
        settings=selected_settings(current);profile_held=[]
        if scope_profile is not None:
            selection,profile_held=reuse_profile(scope_profile,career,settings,inventory)
        else:selection=selected_from_report(selection_report,old,cur,inventory)
        members,diag=resolve_annual(cur,inventory,selection,start,end,{r['nation_code'] for r in settings})
    data,coverage=preview_rows(old,cur,members,diag,original)
    if exact:
        _,old_teams,_,ow=read_catalog_metadata(baseline);archive,hw=archive_read(current);old_archive,aw=archive_read(baseline)
        extra,ac=recovered(old,cur,archive,members,diag,data['rows']);rows=enrich({'rows':data['rows']+extra},old,cur)['rows']
        past,_=past_pool(old,cur,old_archive,archive);obs,oc=observations(past,rows,old,cur)
        trial=[dict(x,prior_comparable=[dict(obs[x['uid']],verified=True)] if x['uid'] in obs else []) for x in rows]
        proposals,held=decisions(trial,True);annual=annual_preview(trial,proposals,SCOPE)
        ctx,cc=contexts(old,old_teams,teams,members);mobility,candidates=mobility_audit(old,cur,old_teams,teams,members,diag,archive,rows)
        result=make_result(report,annual,trial,diag,mode='exact_girona_experimental',coverage=coverage,archive_candidates=ac,history_counts=oc,held=held,club_counts=cc,club_diagnostic=club_audit(rows,old,cur,ctx,obs),medical_diagnostic=medical_audit(old,cur,members,rows,obs),development_diagnostic=development_audit(old,cur,members,archive),mobility_diagnostic=mobility,mobility_isolated=isolated_previews(rows,candidates),warnings=dict(metadata=w,old_metadata=ow,archive=hw,old_archive=aw))
    else:
        for r in data['rows']:
            r['season_start']=diag[r['competition']]['season_start'];r['advanced']={}
        rows=enrich(data,old,cur)['rows'];proposals,held=decisions(rows,False);annual=annual_preview(rows,proposals,diag)
        result=make_result(report,annual,rows,diag,mode='profile_active_local_only' if scope_profile is not None else 'manual_active_local_only',coverage=coverage,held=held,profile_held=profile_held,scope_coverage=scope_coverage(settings,selection,diag,profile_held),warnings=dict(metadata=w))
    if sha(baseline)!=old['sha'] or sha(current)!=cur['sha']:raise ValueError('Guardado modificado durante lectura')
    result['limitations']=['Solo lectura; no autoriza escrituras.', 'Girona: historia y archivo experimentales; medicina, desarrollo, contexto y movilidad solo diagnosticos.', 'Otras carreras: filas activas y pares locales; alcance manual por pareja o perfil previamente confirmado; temporadas abiertas admisibles con calendario y tabla concordantes; ventana movil completa no acreditada.', 'Identidad nativa y equilibrio longitudinal no verificados; cierre oficial no exigido.']
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('baseline',type=Path);p.add_argument('current',type=Path);p.add_argument('output',type=Path);g=p.add_mutually_exclusive_group();g.add_argument('--selection-report',type=Path);g.add_argument('--scope-profile',type=Path);p.add_argument('--career');a=p.parse_args()
    r=evaluate_pair(a.baseline,a.current,json.loads(a.selection_report.read_text(encoding='utf-8-sig')) if a.selection_report else None,scope_profile=json.loads(a.scope_profile.read_text(encoding='utf-8-sig')) if a.scope_profile else None,career=a.career)
    with a.output.open('x',encoding='utf-8') as f:json.dump(r,f,ensure_ascii=False,indent=2,allow_nan=False)
if __name__=='__main__':main()
