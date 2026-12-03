"""Decoder and comparison functions preserved from 0.9.35, without enrollment CLI."""
import collections, warnings
from registro import snapshot_state,sha_file
SAVE_BUILD='27.1.1+2511875'

FLAGS=dict(native_save_identity_verified=False,native_lineage_verified=False,write_authorized=False,game_writes=0)
# Only this observed layout: prefix, separators, and build are pinned. The
# two words at 36 and 46 are opaque, not a declared career ID/save sequence.
PREFIX=bytes.fromhex('03 01 74 61 64 2e 2f 00 08 00 00 00 32 37 2e 30 2e 30 2b 30 00 20 6d 66 2e 00 00 00 00 00 ff 01 ff ff 7f ff')
BETWEEN=bytes.fromhex('01 00 6c 07 00 00')
def opaque_words(raw,build):
    if build!=SAVE_BUILD or len(raw)!=7359 or raw[:36]!=PREFIX or raw[40:46]!=BETWEEN:
        return dict(status='LAYOUT_NOT_RECOGNIZED',**FLAGS)
    return dict(status='OPAQUE_WORDS_OBSERVED',word_at_36=int.from_bytes(raw[36:40],'little'),word_at_46=int.from_bytes(raw[46:50],'little'),**FLAGS)


def candidate_word(words):
    """Only a nonzero, build-scoped observation; never a career ID or parent."""
    if not isinstance(words,dict) or words.get('status')!='OPAQUE_WORDS_OBSERVED' or any(type(words.get(k)) is not type(v) or words[k]!=v for k,v in FLAGS.items()):
        return None
    a,b=words.get('word_at_36'),words.get('word_at_46')
    return a if type(a) is int and 0<a<2**32 and type(b) is int and 0<=b<2**32 else None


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
            with s._context.section('game_info') as raw:
                words=opaque_words(bytes(raw),info.build)
            with s._context.section('game_db'):
                rec=s._context.player_records();rows=[]
                for p in s.players():
                    ix=int(rec.pindexes[rec.position_by_uid[p.uid]])+1
                    rows.append(dict(index=ix,uid=p.unique_id,birth=int(p.birth_date.strftime('%Y%m%d')) if p.birth_date else None,ca=p.ability.current,pa=p.ability.potential,name=p.name))
    if sha_file(path)[0]!=sha:raise ValueError('Guardado cambiado durante lectura')
    return dict(sha=sha,date=date,build=SAVE_BUILD,rows=rows,words=words,warnings=dict(collections.Counter(w.category.__name__ for w in captured)))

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

def _identity_from_index(index):
    """Read the header and opaque word using the caller's single index."""
    from fmsave._container import read_section
    from fmsave._version import read_save_info
    info = read_save_info(index)
    if info.game != 'FM27' or info.build != SAVE_BUILD or info.game_date is None:
        raise ValueError('Cabecera o build no compatible')
    return dict(date=int(info.game_date.strftime('%Y%m%d')), build=info.build,
                words=opaque_words(read_section(index, 'game_info'), info.build))


def identity_metadata(path):
    """Read only the header and opaque game_info word; no player decode."""
    from fmsave._container import read_index
    before, _ = sha_file(path)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        meta = _identity_from_index(read_index(path))
    if sha_file(path)[0] != before:
        raise ValueError('Archivo cambiado durante metadatos')
    return dict(meta, sha=before)


def context_metadata(path):
    """SHA-bound summary context. Never infer playable/visible from raw values.

    One index, one SHA before and one after both section reads. No additional
    hash/index from a nested identity_metadata call, no relaxed integrity check.
    """
    from fmsave._container import read_index, read_section
    from alcance_resumen import parse_summary, profiles_from_summary
    before, _ = sha_file(path)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        index = read_index(path)
        meta = _identity_from_index(index)
    section = index.sections.get('save_game_summary')
    if section is None or section.decompressed_size > 1_048_576:
        raise ValueError('Resumen ausente o demasiado grande')
    raw = read_section(index, 'save_game_summary')
    settings = parse_summary(raw)
    clubs, date = profiles_from_summary(raw)
    if int(date.replace('-', '')) != meta['date'] or sha_file(path)[0] != before:
        raise ValueError('Contexto de disco cambiado o fecha distinta')
    return dict(meta, sha=before, settings=settings, clubs=clubs)
