"""Read-only evidence for a candidate save lineage; never registers or authorizes.
Usage: python diagnosticar_identidad_disco.py COPY.fm A.fm B.fm C.fm
The unknown words in game_info are observations, not documented identifiers.
"""
import argparse
import json
from pathlib import Path
import sys
import warnings
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'codigo/menu_0982'))
sys.path.insert(0,str(ROOT/'dependencias/fmsave_01410'))
from lectura_guardado import decode, SAVE_BUILD
from registro import sha_file, date_valid, hex_valid

FLAGS=dict(native_save_identity_verified=False,native_lineage_verified=False,write_authorized=False,game_writes=0)
# Only this observed layout: prefix, separators, and build are pinned. The
# two words at 36 and 46 are opaque, not a declared career ID/save sequence.
PREFIX=bytes.fromhex('03 01 74 61 64 2e 2f 00 08 00 00 00 32 37 2e 30 2e 30 2b 30 00 20 6d 66 2e 00 00 00 00 00 ff 01 ff ff 7f ff')
BETWEEN=bytes.fromhex('01 00 6c 07 00 00')
def opaque_words(raw,build):
    if build!=SAVE_BUILD or len(raw)!=7359 or raw[:36]!=PREFIX or raw[40:46]!=BETWEEN:
        return dict(status='LAYOUT_NOT_RECOGNIZED',**FLAGS)
    return dict(status='OPAQUE_WORDS_OBSERVED',word_at_36=int.from_bytes(raw[36:40],'little'),word_at_46=int.from_bytes(raw[46:50],'little'),**FLAGS)

def read_words(path):
    import fmsave
    before,_=sha_file(path)
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter('always')
        with fmsave.open(path,strict=True) as s:
            with s._context.section('game_info') as raw:
                r=opaque_words(bytes(raw),s.info.build)
    if sha_file(path)[0]!=before:raise ValueError('File changed during read')
    return dict(r,sha=before,reader_warnings=sorted({w.category.__name__ for w in captured}))

def indexed(decoded):
    hex_valid(decoded['sha']);date_valid(decoded['date'])
    if decoded['build']!=SAVE_BUILD:raise ValueError('Unsupported build')
    if not decoded['rows']:raise ValueError('Empty population')
    rows={};indices=set();missing=0
    for x in decoded['rows']:
        i,u,b=x['index'],x['uid'],x['birth']
        if type(i) is not int or not 1<=i<16777216 or i in indices:raise ValueError('Invalid or duplicate index')
        indices.add(i)
        if u is None or b is None:missing+=1;continue
        if type(u) is not int or u<=0 or u in rows:raise ValueError('Invalid or duplicate UID')
        date_valid(b)
        ca,pa=x['ca'],x['pa']
        if type(ca) is not int or type(pa) is not int or not 1<=ca<=pa<=200:raise ValueError('Invalid CA/PA')
        rows[u]=x
    return rows,missing

def compare_decoded(copy,original):
    c,cm=indexed(copy);r,rm=indexed(original);common=c.keys()&r.keys()
    fields=('birth','ca','pa','index','name')
    diff={k:sum(r[u][k]!=c[u][k] for u in common) for k in fields}
    contradictions=sum(any(r[u][k]!=c[u][k] for k in ('birth','ca','pa')) for u in common)
    exact=not (cm or rm or c.keys()!=r.keys() or any(diff.values()) or copy['date']!=original['date'])
    return dict(status='EXACT_DECODED_POPULATION' if exact else 'CONTRADICTORY_POPULATION' if contradictions else 'POPULATION_NOT_FULLY_EQUIVALENT',
        sha=original['sha'],date=original['date'],rows=len(original['rows']),decoded=len(r),undecoded=rm,copy_undecoded=cm,
        common=len(common),only_original=len(r.keys()-c.keys()),only_copy=len(c.keys()-r.keys()),differences=diff,contradictions=contradictions,warnings=original['warnings'],**FLAGS)

def inspect(copy,originals):
    c=decode(copy); cw=read_words(copy)
    if c['sha']!=cw['sha']:raise ValueError('Copy changed between reads')
    comparisons=[]
    for p in originals:
        d=decode(p); w=read_words(p)
        if d['sha']!=w['sha']:raise ValueError('Original changed between reads')
        report=compare_decoded(c,d)
        comparisons.append(dict(file=p.name,**report,words=w))
    if sha_file(copy)[0]!=c['sha'] or any(sha_file(p)[0]!=r['sha'] for p,r in zip(originals,comparisons)):
        raise ValueError('Files changed during comparison')
    return dict(copy=dict(file=copy.name,sha=c['sha'],date=c['date'],rows=len(c['rows']),warnings=c['warnings'],words=cw),comparisons=comparisons,**FLAGS)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('copy',type=Path);p.add_argument('originals',type=Path,nargs='+');a=p.parse_args()
    print(json.dumps(inspect(a.copy,a.originals),indent=2))
if __name__=='__main__':main()
