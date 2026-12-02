"""Check a controlled restart/fork experiment from immutable save files.
The caller attests the procedure was followed; the files cannot establish it alone.
No writes to FM, registry, save files, or authorizations.
"""
import argparse
import datetime as dt
import json
from pathlib import Path
from diagnosticar_carreras import capture, compare, FLAGS, SAVE_BUILD, sha_file


def evaluate(parent, restart, branch, control):
    a,b,c,d=parent,restart,branch,control
    pairs={'restart':compare(a,b),'branch':compare(a,c),'siblings':compare(b,c),'negative_control':compare(a,d)}
    criteria={
        'same_restart_day': a['game_date']==b['game_date'],
        'branch_next_day': (dt.date.fromisoformat(c['game_date'])-dt.date.fromisoformat(a['game_date'])).days==1,
        'same_settings': a['settings']==b['settings']==c['settings']==d['settings'],
        'distinct_files': len({r['sha'] for r in (a,b,c,d)})==4,
        'restart_word_retained': pairs['restart']['status']=='SAME_CANDIDATE_WORD_NOT_LINEAGE',
        'branch_word_retained': pairs['branch']['status']=='SAME_CANDIDATE_WORD_NOT_LINEAGE',
        'siblings_word_retained': pairs['siblings']['status']=='SAME_CANDIDATE_WORD_NOT_LINEAGE',
        'independent_word_differs': pairs['negative_control']['status']=='CANDIDATE_WORD_DIFFERS',
        'supported_build': all(r['build']==SAVE_BUILD for r in (a,b,c,d)),
    }
    return dict(status='CONSISTENT_WITH_REPORTED_EXPERIMENT' if all(criteria.values()) else 'HOLD_EXPERIMENT_NOT_CONCLUSIVE',
                criteria=criteria,comparisons=pairs,procedure_independently_verified=False,
                registration_authorized=False,**FLAGS)


def inspect(paths):
    paths=[Path(p) for p in paths]
    if len(paths)!=4 or len({p.resolve() for p in paths})!=4:raise ValueError('Cuatro rutas distintas requeridas')
    captures=[capture(p) for p in paths]
    if any(sha_file(p)[0]!=r['sha'] for p,r in zip(paths,captures)):
        raise ValueError('Guardado modificado durante el experimento')
    return dict(evaluate(*captures),captures=captures)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('parent','restart','branch','control','output'):p.add_argument(arg,type=Path)
    a=p.parse_args()
    if a.output.exists() or a.output.suffix.lower()!='.json':p.error('Informe JSON nuevo requerido')
    report=inspect([a.parent,a.restart,a.branch,a.control])
    with a.output.open('x',encoding='utf-8') as f:json.dump(report,f,ensure_ascii=False,indent=2,allow_nan=False)
    print(report['status'],report['criteria'])
