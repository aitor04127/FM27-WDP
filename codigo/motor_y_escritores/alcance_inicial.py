"""Prepare a shortlist of male division candidates at enrollment, without simulating a season.
The save summary is not a proven division-depth map. No automatic selection or writes.
"""
import argparse
import collections
import datetime as dt
import json
from pathlib import Path
from extraer_temporada import BUILD, sha, date
from alcance_anual import selected_settings, previous_year
from perfil_alcance_anual import identity, create_profile
from ligas_jugables import read_catalog_metadata


def shortlist(settings, fixtures, tables, teams, comps, current):
    groups=collections.defaultdict(list)
    for f in fixtures:
        c,y=f.get('comp'),f.get('season')
        if type(c) is int and 0<=c<4294967295 and c!=65535 and type(y) is int and 1900<=y<=current.year+1:
            groups[c,y].append(f)
    table_index=collections.defaultdict(list)
    for table in tables:
        table_index[table['competition']].append(table['rows'])
    candidates=[];held=collections.Counter();nations={r['nation_code'] for r in settings}
    for (c,y),fs in sorted(groups.items()):
        if any(type(f.get(k)) is not int or f[k]<0 for f in fs for k in ('home','away')) or any(f['home']==f['away'] or type(f.get('played')) is not bool for f in fs):
            held['INVALID_FIXTURE_IDENTITY_OR_STATUS']+=1;continue
        ids={f[k] for f in fs for k in ('home','away')}
        if not 4<=len(ids)<=64:
            held['INVALID_OR_SMALL_GROUP']+=1;continue
        row=dict(key=f'{c}:{y}',database_id_candidate=comps.get(c,{}).get('database_id'),
                 name_candidate=comps.get(c,{}).get('name'),teams=[dict(team=t,clubs=teams.get(t,[])) for t in sorted(ids)])
        try:db,nation=identity(row,settings)
        except (ValueError,TypeError,KeyError):held['UNCONFIRMED_MALE_NATION_OR_ID']+=1;continue
        if any(not f.get('date') for f in fs):
            held['MISSING_DATE']+=1;continue
        days=[date(f['date']) for f in fs]
        if min(days)<previous_year(current) or min(days)>current+dt.timedelta(days=90) or max(days)<current:
            held['OTHER_SEASON']+=1;continue
        if len({(f['home'],f['away'],f['date']) for f in fs})!=len(fs):
            held['DUPLICATE_FIXTURE_EVENT']+=1;continue
        if any(f['played'] is True and day>current for f,day in zip(fs,days)):
            held['FUTURE_FIXTURE_MARKED_PLAYED']+=1;continue
        pairs=collections.Counter((f['home'],f['away']) for f in fs)
        if any((a,b) not in pairs for a in ids for b in ids if a!=b) or any(a==b for a,b in pairs):
            held['ROUND_ROBIN_NOT_DEMONSTRATED']+=1;continue
        exact_tables=[tb for tb in table_index[c] if len(tb)==len(ids)]
        if exact_tables and any({t['team'] for t in tb}!=ids for tb in exact_tables):
            held['TABLE_MEMBERSHIP_CONFLICT']+=1;continue
        played=collections.Counter(t for f in fs if f['played'] for t in (f['home'],f['away']))
        if any(type(t.get('played')) is not int or t['played']!=played.get(t['team'],0) for tb in exact_tables for t in tb):
            held['TABLE_PLAYED_COUNT_MISMATCH']+=1;continue
        # A preseason schedule can be complete before a table exists. Keep it as a
        # user-review candidate only; the annual resolver still requires a table.
        table_status='TABLE_MEMBERSHIP_CANDIDATE' if exact_tables else 'TABLE_PENDING_ANNUAL_CHECK'
        candidates.append(dict(row,nation_code=nation,expected_teams=len(ids),first=min(days).isoformat(),last=max(days).isoformat(),fixtures=len(fs),played=sum(f.get('played') is True for f in fs),table_status=table_status,division_scope_verified=False))
    counts=collections.Counter(r['database_id_candidate'] for r in candidates)
    unique=[r for r in candidates if counts[r['database_id_candidate']]==1]
    held['AMBIGUOUS_DATABASE_ID']+=len(candidates)-len(unique)
    return dict(status='INITIAL_SCOPE_CANDIDATES_ONLY',settings=settings,candidates=unique,held=dict(held),
                countries_without_candidates=sorted(nations-{r['nation_code'] for r in unique}),
                automatic_division_detection=False,division_scope_verified=False,rolling_period_verified=False,write_authorized=False,game_writes=0)


def inspect(path):
    import fmsave
    path=Path(path);before=sha(path);settings=selected_settings(path)
    with fmsave.open(path,strict=True) as s:
        if s.info.game!='FM27' or s.info.build!=BUILD or not s.info.game_date:raise ValueError('Guardado incompatible')
        current=s.info.game_date
        fs=[dict(comp=f.competition_id,season=f.season_start_year,home=f.home_team_id,away=f.away_team_id,date=f.date.isoformat() if f.date else None,played=f.played) for f in s.fixtures()]
    tables,teams,comps,w=read_catalog_metadata(path,annual_identity=True)
    if sha(path)!=before:raise ValueError('Guardado cambiado durante lectura')
    return dict(shortlist(settings,fs,tables,teams,comps,current),checkpoint=before,date=current.isoformat(),warnings=w)


def confirmed_profile(career,report,keys,confirmed):
    if confirmed is not True:raise ValueError('Requiere confirmacion explicita de todas las ligas seleccionadas')
    if report.get('status')!='INITIAL_SCOPE_CANDIDATES_ONLY' or report.get('write_authorized') is not False:raise ValueError('Informe incompatible')
    rows=report['candidates'];lookup={r['key']:r for r in rows}
    if not keys or len(keys)!=len(set(keys)) or any(k not in lookup for k in keys):raise ValueError('Seleccion vacia, repetida o desconocida')
    if {lookup[k]['nation_code'] for k in keys}!={s['nation_code'] for s in report['settings']}:raise ValueError('Faltan paises seleccionados; confirmar en un par anual posterior')
    return create_profile(career,report['settings'],rows,{k:(lookup[k]['name_candidate'] or f"DB {lookup[k]['database_id_candidate']}",lookup[k]['expected_teams']) for k in keys})


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('save',type=Path);p.add_argument('report',type=Path);p.add_argument('--career');p.add_argument('--profile-output',type=Path);p.add_argument('--expected-checkpoint');a=p.parse_args()
    if (a.career is None)!=(a.profile_output is None):raise ValueError('Perfil requiere carrera y salida')
    if a.profile_output is not None and (a.profile_output.suffix.lower()!='.json' or a.profile_output.exists()):raise ValueError('Perfil debe ser nuevo JSON')
    if a.profile_output is not None and not a.expected_checkpoint:raise ValueError('Perfil requiere hash de guardado registrado')
    if a.expected_checkpoint is not None and sha(a.save)!=a.expected_checkpoint:raise ValueError('Guardado distinto del checkpoint registrado')
    report=inspect(a.save)
    if a.expected_checkpoint is not None and report['checkpoint']!=a.expected_checkpoint:raise ValueError('Guardado cambiado durante lectura')
    with a.report.open('x',encoding='utf-8') as f:json.dump(report,f,ensure_ascii=False,indent=2)
    print('Informe de candidatos (no prueba de seleccion):',a.report)
    for row in report['candidates']:
        print(f"{row['key']} | pais {row['nation_code']} | {row['name_candidate'] or '?'} | DB={row['database_id_candidate']} | {row['expected_teams']} equipos | {row['played']} partidos | {row['table_status']}")
        print('  '+', '.join(sorted({str(t['clubs'][0].get('name') or '?') for t in row['teams']})))
    if report['countries_without_candidates']:print('Paises sin candidatos:',report['countries_without_candidates'])
    if a.profile_output is None:return
    if report['countries_without_candidates']:print('Perfil no creado: faltan paises; conservar diagnostico.');return
    keys=[k.strip() for k in input('Claves de TODAS las ligas masculinas seleccionadas en FM, jugables o solo ver (vacio cancela): ').split(',') if k.strip()]
    if not keys:return
    profile=confirmed_profile(a.career,report,keys,input('Confirma por la configuracion de FM y los clubes que son TODAS las divisiones masculinas seleccionadas; tabla pendiente no es prueba de alcance (SI): ').strip()=='SI')
    if sha(a.save)!=report['checkpoint']:raise ValueError('Guardado cambiado durante confirmacion')
    with a.profile_output.open('x',encoding='utf-8') as f:json.dump(profile,f,ensure_ascii=False,indent=2)
    print('Perfil confirmado de solo lectura:',a.profile_output)

if __name__=='__main__':main()
