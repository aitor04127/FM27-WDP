"""WDP 0.9.58: catalogo y filtro explicito de ligas, exclusivamente offline."""
import argparse, collections, datetime as dt, json, warnings
from pathlib import Path
from comparar import SAVES
from extraer_temporada import BUILD, read_save, unique, sha, verify_motor, prepare, date
from cobertura_mundial import UNKNOWN_COMP, active, valid_row
from contrastar_historial import reader_index
from auditar_avanzado import enrich
from calibrar import audit as calibrate


def catalog(cur, tables, teams, competitions, prepared, start, end):
    groups=collections.defaultdict(list)
    for f in cur['fixtures']:
        c,y=f.get('comp'),f.get('season')
        if type(c) is not int or c<0 or c in UNKNOWN_COMP or type(y) is not int or not f.get('date'):continue
        if start<=date(f['date'])<=end:groups[c,y].append(f)
    table_index=collections.defaultdict(list)
    for t in tables:
        if t['competition'] not in UNKNOWN_COMP:table_index[t['competition']].append(t)
    players=unique(cur['players']); ix=reader_index(players)
    by_team=collections.defaultdict(set); league_by_team=collections.defaultdict(set)
    for u,p in players.items():by_team[p.get('team')].add(u)
    for r in cur['league']:
        u=ix.get(r['reader'])
        if u is not None and active(r) and valid_row(r):league_by_team[r['team']].add(u)
    counts=collections.Counter((r['competition'],r['season_start']) for r in prepared['rows'])
    result=[]
    for (c,y),fs in sorted(groups.items()):
        member={f[k] for f in fs for k in ('home','away') if type(f.get(k)) is int and f[k]>=0}
        if len(member)<2:continue
        table_rows=[]
        for t in table_index[c]:
            tm={r['team'] for r in t['rows'] if r['team'] is not None}
            overlap=len(tm&member)
            if overlap:
                table_rows.append(dict(team_count=len(tm),overlap=overlap,teams=t['rows'],membership_exact=tm==member))
        roster=set().union(*(by_team[t] for t in member)); sample=set().union(*(league_by_team[t] for t in member))
        result.append(dict(key=f'{c}:{y}',competition=c,season=y,database_id_candidate=competitions.get(c,{}).get('database_id'),name_candidate=competitions.get(c,{}).get('name'),mode='UNKNOWN',fixture_count=len(fs),played=sum(f.get('played') is True for f in fs),first=min(f['date'] for f in fs),last=max(f['date'] for f in fs),teams=[dict(team=t,clubs=teams.get(t,[])) for t in sorted(member)],table_candidates=table_rows,roster_candidates=len(roster),valid_sample_team_candidates=len(sample),original_comparative_candidates=counts[c,y],write_authorized=False))
    return result


def parse_selection(value, catalog_rows):
    keys=[x.strip() for x in value.split(',') if x.strip()]
    if not keys or len(set(keys))!=len(keys):raise ValueError('Seleccion vacia o repetida')
    known={x['key'] for x in catalog_rows}
    if any(k not in known for k in keys):raise ValueError('ID:temporada no presente en este guardado')
    if len({k.split(':')[0] for k in keys})!=len(keys):raise ValueError('No se permiten dos temporadas de una misma competicion')
    return set(keys)


def scoped(cur, prepared, catalog_rows, selection):
    chosen=[c for c in catalog_rows if c['key'] in selection]
    if not selection or {c['key'] for c in chosen}!=selection:raise ValueError('Seleccion no confirmada')
    members=collections.defaultdict(set)
    for c in chosen:
        for t in c['teams']:members[t['team']].add(c['key'])
    players=unique(cur['players']); ix=reader_index(players); by=collections.defaultdict(list)
    for r in cur['league']:
        u=ix.get(r['reader'])
        if u is not None and active(r):by[u].append(r)
    initial={r['uid']:r for r in prepared['rows']}; counts=collections.Counter(); admitted=[]
    for u,p in players.items():
        opts=members.get(p.get('team'),set()); rs=by[u]
        if not opts:
            status='outside_observed_roster'
            if any(members.get(r.get('team')) for r in rs):status='outside_roster_with_scoped_activity_review'
        elif len(opts)!=1:status='ambiguous_roster_membership'
        elif u not in initial:status='in_scope_original_gate_held'
        else:
            row=initial[u]; key=f"{row['competition']}:{row['season_start']}"
            if key not in opts or len(rs)!=1 or rs[0]['team']!=p['team']:status='in_scope_attribution_held'
            else:status='in_scope_preview_candidate';admitted.append(row)
        counts[status]+=1
    assert sum(counts.values())==len(players)
    return dict(rows=admitted,inactivity_candidates=[]),dict(status='USER_DECLARED_SCOPE_EXPERIMENTAL',selected_keys=sorted(selection),exclusive_statuses=dict(counts),undecoded_or_invalid=len(cur['players'])-len(players),candidate_count=len(admitted),playable_mode_verified=False,write_authorized=False)


def read_catalog_metadata(path, *, annual_identity=False):
    import fmsave
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter('always')
        with fmsave.open(path,strict=True) as s:
            if s.info.game!='FM27' or s.info.build!=BUILD:raise ValueError('Build incompatible')
            comps={c.id:dict(database_id=c.database_id,name=c.name) for c in s.competitions()}
            nation_map={}
            if annual_identity:
                pairs=[(n.nation_id,n.database_id) for n in s.nations()]
                nation_map=dict(pairs)
                if len(nation_map)!=len(pairs) or len(set(nation_map.values()))!=len(pairs):raise ValueError('Mapa de paises ambiguo')
            teams=collections.defaultdict(list)
            for c in s.clubs():
                for t in c.teams:
                    if not t.is_affiliate:
                        item=dict(name=c.name,club_uid=c.uid,slot=t.slot,nation_id=c.nation_id)
                        if annual_identity:item.update(nation_code=nation_map.get(c.nation_id),gender=c.gender.label.name if c.gender else None)
                        if item not in teams[t.team_id]:teams[t.team_id].append(item)
            tables=[dict(competition=t.competition_id,rows=[dict(team=r.team_id,club=r.club_name,played=r.played,points=r.points,position=r.position) for r in t.rows]) for t in s.league_tables()]
    return tables,dict(teams),comps,dict(collections.Counter(x.category.__name__ for x in w))


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder',type=Path);p.add_argument('--select',help='IDs:temporada separados por comas, confirmados por el usuario en FM');a=p.parse_args();verify_motor()
    refs=[SAVES[0],SAVES[2]]; paths=[a.folder/r[0] for r in refs]
    for path,ref in zip(paths,refs):
        if not path.is_file() or sha(path)!=ref[1]:raise ValueError('Referencia incorrecta: '+path.name)
    old=read_save(paths[0],False);cur=read_save(paths[1],True)
    for s,ref in zip((old,cur),refs):
        if (s['sha'],s['game_date'],len(s['players']))!=(ref[1],ref[2],ref[3]):raise ValueError('Estado incompatible')
    data,_,report=prepare(old,cur)
    print('Leyendo equipos, competiciones y clasificaciones...',flush=True)
    tables,teams,comps,w=read_catalog_metadata(paths[1])
    inventory=catalog(cur,tables,teams,comps,data,date(old['game_date']),date(cur['game_date']))
    result=dict(schema=1,tool='WDP 0.9.58 playable scope',extraction=report,catalog=inventory,metadata_warnings=w,automatic_playable_detection=False,playable_mode_verified=False,scope_status='WAITING_USER_GAME_SETTINGS',write_authorized=False,native_save_identity_verified=False,season_closure_verified=False,limitations=['Fixture groups may be cups, youth leagues, view-only or playable; no mode is inferred.','Table competition is inferred by reader; club names and database IDs are unconfirmed.','Selection applies only to these exact test saves; no live mode detection or auto update.','Scoped previews use original extraction gates; no loans, youth or inactivity expansion yet.','Advanced experiment remains counterfactual; medical and historical weights not enabled.'])
    if a.select is not None:
        selection=parse_selection(a.select,inventory)
        filtered,scope=scoped(cur,data,inventory,selection)
        result.update(scope_status=scope['status'],scope=scope,experiment=calibrate(enrich(filtered,old,cur)))
    for path,ref in zip(paths,refs):
        if sha(path)!=ref[1]:raise ValueError('Guardado modificado durante lectura')
    out=Path(__file__).resolve().parent/('ligas_jugables_'+dt.datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json')
    with out.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False)
    print('Informe creado:',out,flush=True)
    print('No se ha modificado el juego. La modalidad jugable debe contrastarse con FM.',flush=True)
if __name__=='__main__':main()
