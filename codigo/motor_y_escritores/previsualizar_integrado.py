"""WDP 0.9.67: one read-only checkpoint report combining history and annual safety guard.
Context, medicine, development and mobility remain diagnostics, not invented confirmed inputs.
"""
import argparse, datetime as dt, json
from pathlib import Path
from comparar import SAVES
from extraer_temporada import read_save, sha, verify_motor, prepare, date
from contrastar_historial import archive_read
from ligas_jugables import catalog, read_catalog_metadata
from evaluar_jugables import SCOPE, scope_members, preview_rows
from recuperar_jugables import recovered, decisions
from auditar_avanzado import enrich
from inteligencia_historica import past_pool, observations
from contexto_club import contexts, audit as club_audit
from inteligencia_medica import medical_audit
from inteligencia_desarrollo import audit as development_audit
from movilidad_cantera import audit as mobility_audit, isolated_previews
from equilibrio_anual import annual_preview

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder',type=Path);a=p.parse_args();verify_motor()
    refs=[SAVES[0],SAVES[2]]; paths=[a.folder/r[0] for r in refs]
    for path,ref in zip(paths,refs):
        if not path.is_file() or sha(path)!=ref[1]:raise ValueError('Referencia incorrecta: '+path.name)
    old,cur=[read_save(path,True) for path in paths]
    for state,ref in zip((old,cur),refs):
        if (state['sha'],state['game_date'],len(state['players']))!=(ref[1],ref[2],ref[3]):raise ValueError('Estado incompatible')
    original,_,report=prepare(old,cur);tables,teams,comps,w=read_catalog_metadata(paths[1]);_,old_teams,_,ow=read_catalog_metadata(paths[0]);start,end=map(date,(old['game_date'],cur['game_date']))
    inventory=catalog(cur,tables,teams,comps,original,start,end);members,diagnostics=scope_members(cur,inventory,start,end)
    data,coverage=preview_rows(old,cur,members,diagnostics,original);archive,hw=archive_read(paths[1]);extra,ac=recovered(old,cur,archive,members,diagnostics,data['rows']);rows=enrich({'rows':data['rows']+extra},old,cur)['rows']
    old_archive,aw=archive_read(paths[0]);past,_=past_pool(old,cur,old_archive,archive);obs,oc=observations(past,rows,old,cur)
    print('Evaluando en modo experimental, sin escribir en FM...',flush=True)
    trial=[dict(x,prior_comparable=[dict(obs[x['uid']],verified=True)] if x['uid'] in obs else []) for x in rows]
    proposals,held=decisions(trial,True)
    guarded=annual_preview(trial,proposals,SCOPE)
    ctx,cc=contexts(old,old_teams,teams,members)
    mobility,candidates=mobility_audit(old,cur,old_teams,teams,members,diagnostics,archive,rows)
    result=dict(schema=1,tool='WDP 0.9.67 annual guarded preview',scope='male playable only, user declared, exact checkpoint',extraction=report,coverage=coverage,archive_candidates=ac,history_counts=oc,held=held,annual=guarded,club_counts=cc,club_diagnostic=club_audit(rows,old,cur,ctx,obs),medical_diagnostic=medical_audit(old,cur,members,rows,obs),development_diagnostic=development_audit(old,cur,members,archive),mobility_diagnostic=mobility,mobility_isolated=isolated_previews(rows,candidates),warnings=dict(metadata=w,old_metadata=ow,archive=hw,old_archive=aw),automatic_playable_detection=False,season_closure_verified=False,native_save_identity_verified=False,write_authorized=False,long_term_validated=False,limitations=['Exact Girona reference only; not a universal reader or live integration.','History and archive attribution remain experimental. The internal historical flag is a counterfactual, not a proof.','Club context, medicine, development and mobility are diagnostic only.','Annual alerts are provisional review thresholds, not a quota or long-term proof.','CA corrections retained as diagnostics, not PA-only candidate changes.','No game or mod writes.'])
    for path,ref in zip(paths,refs):
        if sha(path)!=ref[1]:raise ValueError('Guardado modificado durante lectura')
    out=Path(__file__).resolve().parent/('previsualizacion_integrada_'+dt.datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json')
    with out.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False)
    print('Informe creado:',out,flush=True)
if __name__=='__main__':main()
