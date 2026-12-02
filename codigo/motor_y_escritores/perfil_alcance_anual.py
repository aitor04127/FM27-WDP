"""One explicit confirmation per career/settings where stable division IDs are unique.
Never infers selection from country alone. All matching remains preview-only.
"""
import uuid
from collections import Counter

POLICY='CONFIRMED_SELECTED_MALE_DIVISIONS'

def valid_career(career):
    if not isinstance(career,str) or str(uuid.UUID(career))!=career:raise ValueError('Carrera invalida')

def expected_depths(settings):
    """The first raw word + 1 agrees with the UI sample for this build.
    A minimum number of distinct competition IDs is necessary, not sufficient:
    a level can have several groups, and the IDs do not identify their tier.
    """
    result={}
    for r in settings:
        nation=r['nation_code']
        if type(nation) is not int or nation<0 or nation in result:raise ValueError('Configuracion de pais duplicada o invalida')
        raw=r.get('raw_values')
        if raw is None:  # Older diagnostics lack depth; do not claim depth proof.
            result[nation]=None;continue
        if not isinstance(raw,list) or len(raw)!=2 or any(type(v) is not int or v<0 for v in raw):raise ValueError('Profundidad candidata invalida')
        result[nation]=raw[0]+1
    return result


def depth_coverage(settings, divisions):
    expected=expected_depths(settings)
    observed=Counter()
    ids=set()
    for d in divisions:
        key=(d['nation_code'],d['database_id'])
        if key in ids:continue
        ids.add(key);observed[key[0]]+=1
    return [dict(nation_code=n,minimum_levels_candidate=v,distinct_competitions=observed[n],
                 missing_minimum=max(0,v-observed[n]) if v is not None else None,
                 tier_mapping_verified=False) for n,v in sorted(expected.items())]


def require_depth(settings,divisions):
    if any(r['missing_minimum'] for r in depth_coverage(settings,divisions)):
        raise ValueError('Perfil incompleto: faltan competiciones para la profundidad candidata seleccionada')


def identity(row,settings):
    db=row.get('database_id_candidate')
    if type(db) is not int or db<=0:raise ValueError('ID de division no verificado')
    if not row['teams'] or any(len(t['clubs'])!=1 for t in row['teams']):raise ValueError('Clubes ambiguos')
    clubs=[t['clubs'][0] for t in row['teams']];ns={c.get('nation_code') for c in clubs}
    if any(c.get('gender')!='MEN' or c.get('slot')!=0 for c in clubs) or len(ns)!=1 or not ns<={r['nation_code'] for r in settings}:raise ValueError('Pais o sexo no confirmado')
    return db,next(iter(ns))

def create_profile(career, settings, inventory, selection):
    valid_career(career); lookup={r['key']:r for r in inventory}; rows=[]
    for key,(label,n) in selection.items():
        if key not in lookup:raise ValueError('Division ausente')
        db,nation=identity(lookup[key],settings)
        if n!=len(lookup[key]['teams']):raise ValueError('Tamano ambiguo')
        rows.append(dict(database_id=db,nation_code=nation,expected_teams=n,label=label))
    if not rows or len({r['database_id'] for r in rows})!=len(rows):raise ValueError('IDs no unicos; mantener confirmacion por pareja')
    if {r['nation_code'] for r in rows}!={r['nation_code'] for r in settings}:raise ValueError('Faltan paises masculinos seleccionados; no confirmar perfil parcial')
    require_depth(settings,rows)
    if len({k.split(':')[0] for k in selection})!=len(selection):raise ValueError('Temporadas incompatibles en perfil')
    return dict(schema=1,policy=POLICY,career=career,settings=settings,divisions=rows,write_authorized=False)

def reuse_profile(profile,career,settings,inventory):
    valid_career(career)
    if profile.get('schema')!=1 or profile.get('policy')!=POLICY or profile.get('career')!=career or profile.get('settings')!=settings or profile.get('write_authorized') is not False:raise ValueError('Perfil de otra carrera o configuracion; confirmar de nuevo')
    divisions=profile['divisions'];ids=[r['database_id'] for r in divisions]
    if not ids or len(ids)!=len(set(ids)):raise ValueError('Perfil ambiguo')
    if {r['nation_code'] for r in divisions}!={r['nation_code'] for r in settings}:raise ValueError('Perfil parcial; faltan paises seleccionados')
    require_depth(settings,divisions)
    selected={};held=[]
    for d in divisions:
        db=d['database_id']; matches=[]
        for row in inventory:
            if row.get('database_id_candidate')!=db:continue
            try:
                if identity(row,settings)==(db,d['nation_code']) and len(row['teams'])==d['expected_teams']:
                    matches.append(row)
            except ValueError:continue
        # No guessing which year or group represents current statistics.
        if len(matches)!=1:
            held.append(dict(database_id=db,status='MISSING_OR_AMBIGUOUS_DIVISION',matches=len(matches)));continue
        row=matches[0]
        if row['key'] in selected or any(k.split(':')[0]==row['key'].split(':')[0] for k in selected):
            raise ValueError('Dos divisiones del perfil resuelven a la misma competicion')
        selected[row['key']]=(d['label'],d['expected_teams'])
    return selected,held
