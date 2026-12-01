"""Decoder and comparison functions preserved from 0.9.35, without enrollment CLI."""
import collections, warnings
from registro import snapshot_state,sha_file
SAVE_BUILD='27.1.1+2511875'

def birthday(p):
    d=p['dateOfBirth']; return d['year']*10000+d['month']*100+d['day'] if d else None

def decode(path):
    try: import fmsave
    except ImportError as e: raise ValueError('Se requiere fmsave 0.14.10 y su dependencia Zstandard (Python >=3.12).') from e
    sha,_=sha_file(path)
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter('always')
        with fmsave.open(path,strict=True) as s:
            info=s.info
            if info.game!='FM27' or info.build!=SAVE_BUILD or not info.game_date:raise ValueError('Guardado no compatible')
            date=int(info.game_date.strftime('%Y%m%d'))
            with s._context.section('game_db'):
                rec=s._context.player_records();rows=[]
                for p in s.players():
                    ix=int(rec.pindexes[rec.position_by_uid[p.uid]])+1
                    rows.append(dict(index=ix,uid=p.unique_id,birth=int(p.birth_date.strftime('%Y%m%d')) if p.birth_date else None,ca=p.ability.current,pa=p.ability.potential,name=p.name))
    if sha_file(path)[0]!=sha:raise ValueError('Guardado cambiado durante lectura')
    return dict(sha=sha,date=date,build=SAVE_BUILD,rows=rows,warnings=dict(collections.Counter(w.category.__name__ for w in captured)))

def compare(decoded,first,second):
    d,b,p,n=snapshot_state(second)
    if snapshot_state(first)!=(d,b,p,n) or first['saves_loaded']!=second['saves_loaded']:raise ValueError('Estado activo cambiado durante lectura')
    if decoded['date']!=d or decoded['build']!=SAVE_BUILD or len(decoded['rows'])!=n:raise ValueError('Fecha/build/poblacion diferente')
    live={x['uid']:x for x in second['players']}; seen=set();indices=set();ref=[];unknown=0
    for x in decoded['rows']:
        i=x['index'];u=x['uid'];birth=x['birth']
        if type(i) is not int or not 1<=i<16777216 or i in indices:raise ValueError('Indice duplicado o invalido')
        indices.add(i)
        if u is None or birth is None:unknown+=1;continue
        if type(u) is not int or u in seen or u not in live:raise ValueError('UID ausente o duplicado')
        seen.add(u);q=live[u]
        if (birth,x['ca'],x['pa'])!=(birthday(q),q['currentAbility'],q['potentialAbility']):raise ValueError('Discrepancia guardado/activo UID '+str(u))
        aliases=list(dict.fromkeys(a for a in (x['name'],q['name'],q['fullName']) if isinstance(a,str) and a.strip()))
        if not aliases:raise ValueError('Nombre no decodificado')
        ref.append([i,u,birth,aliases])
    if n<1 or len(ref)*100<95*n:raise ValueError('Cobertura de identidad menor del 95%')
    return dict(date=d,build=b,population=p,count=n,matched=len(ref),undecoded=unknown,rows=ref,write_authorized=False,native_save_identity_verified=False)
