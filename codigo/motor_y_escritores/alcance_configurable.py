"""WDP 0.9.68: configurable scope, offline only; never infers playable mode."""
import argparse, collections, datetime as dt, json, re
from pathlib import Path
from comparar import SAVES
from extraer_temporada import read_save, sha, verify_motor, prepare, date
from ligas_jugables import catalog, read_catalog_metadata
from evaluar_jugables import SCOPE, regular_core, preview_rows
from auditar_avanzado import enrich
from recuperar_jugables import decisions
from equilibrio_anual import annual_preview


def known_selection(old,cur):
    # The user's explicit settings are evidence for this exact pair only.
    if (old['sha'],old['game_date'],cur['sha'],cur['game_date']) == (SAVES[0][1],SAVES[0][2],SAVES[2][1],SAVES[2][2]):
        return {f'{c}:2027':(label,n) for c,(label,n) in SCOPE.items()}
    return None


def parse_selection(value, inventory):
    """Explicit key:size selection; never accepts empty, duplicate or unknown keys."""
    lookup={r['key']:r for r in inventory}; selected={}; comps=set()
    for token in value.split(','):
        m=re.fullmatch(r'(\d+):(\d{4}):(\d+)',token.strip())
        if not m:raise ValueError('Formato requerido: competicion:temporada:equipos')
        c,y,n=map(int,m.groups());key=f'{c}:{y}'
        if key not in lookup or c in comps or not 4<=n<=64 or n>len(lookup[key]['teams']):
            raise ValueError('Seleccion desconocida, duplicada o numero de equipos invalido: '+key)
        comps.add(c);selected[key]=(lookup[key].get('name_candidate') or key,n)
    if not selected:raise ValueError('Seleccion vacia')
    return selected


def resolve(cur,inventory,selection,start,end):
    """Use each explicitly chosen year, not a global fixed year or competition ID."""
    groups=collections.defaultdict(list)
    for f in cur['fixtures']:groups[f.get('comp'),f.get('season')].append(f)
    lookup={r['key']:r for r in inventory};members=collections.defaultdict(set);diagnostics={}
    for key,(label,n) in selection.items():
        c,y=map(int,key.split(':'));row=lookup.get(key);core=set();reason='catalog_missing'
        if row:
            fs=groups[c,y]
            # Missing dates within a selected season are ambiguous, not silently discarded.
            if any(not f.get('date') for f in fs):reason='undated_fixture'
            else:core,reason=regular_core(fs,n,start,end)
            if core:
                maps={t['team']:t['clubs'] for t in row['teams']}
                if any(len(maps.get(t,[]))!=1 for t in core):core=set();reason='club_mapping_ambiguous'
            if core:
                tables=[{t['team'] for t in tb['teams']} for tb in row['table_candidates'] if tb['team_count']==n and all(t['played']==2*(n-1) for t in tb['teams'])]
                if tables and any(t!=core for t in tables):core=set();reason='table_conflict'
                elif tables:reason='round_robin_and_table'
        for t in core:members[t].add(c)
        diagnostics[c]=dict(label=label,season_start=y,expected_teams=n,regular_teams=len(core),status=reason,season_closure_verified=False)
    conflicts={c for opts in members.values() if len(opts)>1 for c in opts}
    if conflicts:
        for c in conflicts:diagnostics[c].update(regular_teams=0,status='overlapping_selected_competitions')
        members={t:opts-conflicts for t,opts in members.items() if opts-conflicts}
    return members,diagnostics


def scoped_preview(old,cur,inventory,selection,original, *, nations=None):
    start,end=map(date,(old['game_date'],cur['game_date']))
    if nations is None:members,diag=resolve(cur,inventory,selection,start,end)
    else:
        from alcance_anual import resolve_annual
        members,diag=resolve_annual(cur,inventory,selection,start,end,nations)
    data,coverage=preview_rows(old,cur,members,diag,original)
    for r in data['rows']:
        r['season_start']=diag[r['competition']]['season_start']
        r['advanced']={} # arbitrary careers: do not assume advanced attribution
    rows=enrich(data,old,cur)['rows']
    proposals,held=decisions(rows,False) # local peers only; Spanish checkpoint IDs are not universal
    return dict(competitions=diag,coverage=coverage,held=held,annual=annual_preview(rows,proposals,diag),write_authorized=False)


def output_catalog(inventory,path):
    with path.open('x',encoding='utf-8') as f:
        f.write('CANDIDATOS NO VERIFICADOS: pueden ser copas, juveniles, femenino o ligas no seleccionadas.\n')
        f.write('No selecciones nada que no puedas confirmar en la configuracion de FM.\n')
        for r in inventory:
            names=sorted({c.get('name') or '?' for t in r['teams'] for c in t['clubs']})
            f.write(f"\n{r['key']} | {len(r['teams'])} equipos observados | {r['name_candidate'] or '?'} | DB={r['database_id_candidate']} | {r['first']} - {r['last']}\n")
            f.write('  '+', '.join(names)+'\n')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('baseline',type=Path);p.add_argument('current',type=Path);p.add_argument('--career');p.add_argument('--profile-output',type=Path);a=p.parse_args();verify_motor()
    if (a.career is None)!=(a.profile_output is None):raise ValueError('Perfil requiere carrera y salida')
    if a.baseline.resolve()==a.current.resolve():raise ValueError('Necesitas dos guardados distintos')
    old,cur=read_save(a.baseline,False),read_save(a.current,True)
    selection=known_selection(old,cur)
    if selection is None and input('Confirma que ambos guardados son de la misma carrera (SI): ').strip()!='SI':raise ValueError('Carrera no confirmada')
    original,_,report=prepare(old,cur)
    tables,teams,comps,w=read_catalog_metadata(a.current,annual_identity=selection is None)
    inventory=catalog(cur,tables,teams,comps,original,date(old['game_date']),date(cur['game_date']))
    root=Path(__file__).resolve().parent;stamp=dt.datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    if selection is None:
        catfile=root/('catalogo_configurable_'+stamp+'.txt');output_catalog(inventory,catfile)
        print('Catalogo:',catfile,flush=True)
        print('Abre el catalogo y selecciona SOLO ligas masculinas seleccionadas en FM (jugables o Solo ver).\nFormato: competicion:temporada:equipos, separados por comas. Ejemplo: 7:2027:20. Los IDs no son universales.',flush=True)
        selection=parse_selection(input('Seleccion (vacio para salir): '),inventory)
        print('Seleccion:',selection,flush=True)
        if input('Confirmas que TODAS son masculinas, seleccionadas (jugables o Solo ver) y del periodo elegido (SI): ').strip()!='SI':raise ValueError('Alcance no confirmado')
        source='manual_confirmation_current_pair'
    else:source='known_girona_exact_pair'
    from alcance_anual import selected_settings
    settings=selected_settings(a.current) if source=='manual_confirmation_current_pair' else None
    preview=scoped_preview(old,cur,inventory,selection,original,nations={r['nation_code'] for r in settings} if settings is not None else None)
    if a.profile_output is not None:
        if settings is None:raise ValueError('Perfil requiere confirmacion manual, no el ensayo Girona')
        from perfil_alcance_anual import create_profile
        profile=create_profile(a.career,settings,inventory,selection)
    for path,s in ((a.baseline,old),(a.current,cur)):
        if sha(path)!=s['sha']:raise ValueError('Guardado modificado durante lectura')
    result=dict(schema=1,tool='WDP 0.9.68 configurable scope',scope_source=source,selected=selection,extraction=report,metadata_warnings=w,preview=preview,automatic_playable_detection=False,playable_mode_verified=False,season_closure_verified=False,native_save_identity_verified=False,write_authorized=False,limitations=['Manual division confirmation; generic previews additionally cross-check reader-derived club gender and selected male nation.','Exact Girona pair may reuse prior confirmation; all other pairs require explicit confirmation.','Generic preview requires coherent scheduled double round-robin and table membership; competition need not have finished.','Local peers and active rows only; archive, history, advanced metrics and tier fallback disabled in generalized preview.','Existing integrated Girona preview remains unchanged.','No game or mod writes.'])
    out=root/('alcance_configurable_'+stamp+'.json')
    with out.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False)
    if a.profile_output is not None:
        if a.profile_output.suffix.lower()!='.json':raise ValueError('Salida perfil JSON requerida')
        with a.profile_output.open('x',encoding='utf-8') as f:json.dump(profile,f,ensure_ascii=False,indent=2,allow_nan=False)
    print('Informe creado:',out,flush=True)
if __name__=='__main__':main()
