"""Contrast archived career candidates with existing observed-save evidence.
Only reads installed files; replay writes to a temporary diagnostic database.
Never assigns a production parent, registers a career or runs the game/writer.
"""
import argparse
import hashlib
import json
import sqlite3
import sys
import tempfile
from contextlib import closing
from pathlib import Path

_source_menu=Path(__file__).resolve().parent / 'codigo/menu_0982'
if _source_menu.is_dir():sys.path.insert(0,str(_source_menu))
from diagnostico_sesion import DiagnosticRecorder, encoded
from registro_observado import NAME, project
from registro import hex_valid, date_valid
from identidad_carrera import FLAGS

DEFAULT_FOLDER = Path(r'C:\Program Files (x86)\Steam\steamapps\common\Football Manager 27\BepInEx\plugins\FM27WDPMenu')


def readonly(path):
    db = sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True, timeout=5)
    db.execute('PRAGMA query_only=ON')
    return db


def corroborate_recorded_file(report, files, graph):
    """Historical evidence only: retain all population candidates and permissions.
    A report must bind its exact SHA/profile to a stored context; an observed
    SAVE edge additionally has to match the run and completed event cursor.
    Neither a report nor the local database proves native parentage.
    """
    base=dict(status='NO_CORROBORATED_RECORDED_FILE', file_candidate=None,
              observed_parent_candidate=None, **FLAGS)
    try:
        m=report['multifactor']; receipt=report['observation_recording']
        if any(type(m.get(k)) is not type(v) or m[k]!=v for k,v in FLAGS.items()):return base
        if m['status']!='MULTIFACTOR_FILE_CANDIDATE_ONLY' or m['name_observation']!='CORRELATED_EVENT_AND_FULL_POPULATION':return base
        if m['selected_parent'] is not None or m['selected_checkpoint'] is not None:return base
        if m.get('career_candidate')!=report.get('career_candidate'):return base
        from registro_observado import FLAGS as OBS_FLAGS
        if any(type(receipt.get(k)) is not type(v) or receipt[k]!=v for k,v in OBS_FLAGS.items()):return base
        if receipt['status'] not in ('OBSERVATION_RECORDED','OBSERVATION_ALREADY_RECORDED'):return base
        sha=hex_valid(m['file_candidate']);event=m['event'];op=event['operation']
        if receipt['file_candidate']!=sha or receipt['operation']!=op or op not in ('LOAD','SAVE'):return base
        if event['loads']!=report['loads'] or event['observer_cursor']['run']!=event['run']:return base
        seq=event['observer_cursor']['seq']
        if type(seq) is not int or type(event['request_seq']) is not int or seq<=event['request_seq']:return base
        selected=[f for f in files if f['sha']==sha]
        if len(selected)!=1 or any(f['issues'] for f in files):return base
        item=selected[0]
        c=[x for x in m['candidates'] if x['sha']==sha]
        if len(c)!=1 or c[0]['undecoded']!=0 or c[0]['matched']!=report['players']:return base
        if (c[0]['date'],c[0]['disk_word_candidate'])!=(report['date'],graph.get('node_metadata',{}).get(sha,[None])[0]):return base
        profile=c[0]['profile'];meta=graph.get('node_metadata',{}).get(sha)
        if meta is None or [profile['disk_word_candidate'],profile['date']]!=meta or profile['sha']!=sha:return base
        digest=hashlib.sha256(encoded(profile)).hexdigest()
        if not any(x['sha']==sha and x['digest']==digest and x['first_utc']<=event['event_utc']+180 and x['last_utc']>=event['event_utc'] for x in graph['context_references']):return base
        parent=None
        if op=='SAVE':
            parents=item['observed_parents']
            if len(parents)!=1:return base
            links=graph.get('edge_evidence',[])
            if not any(e['source']==parents[0] and e['destination']==sha and e['run']==event['run'] and e['seq']==seq for e in links):return base
            parent=parents[0]
        return dict(base,status='RECORDED_SAVE_PARENT_CANDIDATE_ONLY' if parent else 'RECORDED_LOAD_FILE_CANDIDATE_ONLY',
                    file_candidate=sha,observed_parent_candidate=parent,operation=op,profile_digest=digest,
                    observed_career=item['observed_career'],event_run=event['run'],event_seq=seq)
    except (KeyError,ValueError,TypeError,AttributeError):return base


def assess(report, graph, registry):
    """Historical evidence per SHA; never select a file among identical populations."""
    base = dict(scope='archived_read_only_lineage_advisory', **FLAGS)
    if report.get('scope') != 'read_only_career_advisory' or report.get('schema') != 1 or any(type(report.get(k)) is not type(v) or report[k] != v for k,v in FLAGS.items()):
        raise ValueError('Informe de identidad incompatible o con permisos')
    if report.get('status') not in ('CAREER_CANDIDATE_ONLY', 'UNKNOWN_CAREER_CANDIDATE', 'EXACT_REGISTERED_POPULATION_CANDIDATE', 'NAME_VARIANT_REGISTERED_POPULATION_CANDIDATE'):
        return dict(base, status='IDENTITY_REPORT_NOT_RESOLVED', identity_status=report.get('status'), files=[])
    shas = report.get('candidate_shas')
    if not isinstance(shas,list) or not shas or len(shas)>256 or len(set(shas))!=len(shas):
        raise ValueError('Candidatos invalidos')
    date = date_valid(report['date']); word = report.get('disk_word_candidate'); career = report.get('career_candidate')
    by_sha = {sha:c for c in graph['components'] for sha in c['files']}
    files = []
    for sha in sorted(map(hex_valid,shas)):
        row = registry.execute('SELECT career,parent,date FROM checkpoint WHERE sha=?',(sha,)).fetchone()
        c = by_sha.get(sha)
        item = dict(sha=sha, registered_career=row[0] if row else None, registered_parent=row[1] if row else None,
                    observed_parents=[], observed_career=None, issues=[])
        if row and (row[2]!=date or (career is not None and row[0]!=career)):
            item['issues'].append('REGISTERED_IDENTITY_CONFLICT')
        if c:
            item['observed_career']=c['career_candidate']; item['observed_parents']=c['parent_candidates'].get(sha,[])
            item['issues'].extend(c['issues'])
            if career is not None and c['career_candidate'] is not None and career!=c['career_candidate']:
                item['issues'].append('OBSERVED_CAREER_CONFLICT')
            meta=graph.get('node_metadata',{}).get(sha)
            if meta is None or meta[1]!=date or (word is not None and meta[0]!=word):
                item['issues'].append('OBSERVED_METADATA_CONFLICT')
        if item['issues']: item['status']='CONFLICT'
        elif row: item['status']='EXISTING_REGISTERED_CHECKPOINT'
        elif c and c['career_candidate'] is not None and career==c['career_candidate'] and len(item['observed_parents'])==1:
            item['status']='OBSERVED_PARENT_CANDIDATE_ONLY'
        elif c: item['status']='OBSERVED_COMPONENT_ONLY'
        else: item['status']='NO_OBSERVED_EVIDENCE'
        files.append(item)
    if any(f['issues'] for f in files): status='BLOCKED_OBSERVED_CONFLICT'
    elif len(files)>1: status='AMBIGUOUS_FILE_NO_PARENT_SELECTED'
    else: status=files[0]['status']
    return dict(base,status=status,identity_status=report['status'],career_candidate=career, disk_word_candidate=word,
                candidate_count=len(files),files=files, selected_parent=None, selected_checkpoint=None,
                recorded_evidence=corroborate_recorded_file(report,files,graph))


def audit(folder, reports, observations_folder=None, *, persistent_only=False):
    folder=Path(folder)
    observations=Path(observations_folder) if observations_folder is not None else folder
    source=observations/NAME; bundle=observations/'WDP_DIAGNOSTICO.zip'
    if persistent_only and not source.is_file():raise ValueError('No existe el registro persistente observado')
    with tempfile.TemporaryDirectory(prefix='wdp_lineage_audit_') as tmp, closing(readonly(folder/'carreras.sqlite3')) as reg:
        # One consistent read transaction for the registry, no writes even if it is WAL.
        reg.execute('BEGIN');reg.execute('SELECT count(*) FROM checkpoint').fetchone()
        temp=Path(tmp)
        if source.exists():
            with closing(readonly(source)) as src, closing(sqlite3.connect(temp/NAME)) as dst:
                src.backup(dst)
        records=DiagnosticRecorder(observations).load() if bundle.exists() and not persistent_only else []
        graph=project(temp,records,reg)
        with closing(readonly(temp/NAME)) as db:
            graph['node_metadata']={sha:[word,date] for sha,word,date in db.execute('SELECT sha,word,date FROM observed_node')}
            graph['capture_receipts']=[dict(digest=digest,sha=sha,receipt=json.loads(raw)) for digest,sha,raw in db.execute('SELECT digest,sha,receipt_json FROM observed_receipt ORDER BY digest')]
            graph['edge_evidence']=[dict(source=a,destination=b,run=run,seq=seq) for a,b,run,seq in db.execute('SELECT source,destination,run,seq FROM observed_edge ORDER BY source,destination,run,seq')]
        results=[dict(report=Path(p).name, **assess(json.loads(Path(p).read_text(encoding='utf-8-sig')),graph,reg)) for p in reports]
        return dict(schema=1,status='OBSERVED_LINEAGE_AUDIT_ONLY',sources=dict(persistent_observed_db=source.exists(), diagnostic_bundle=bundle.exists(),observations=len(records),persistent_only=persistent_only,bundle_replayed=bundle.exists() and not persistent_only),graph=graph,reports=results,**FLAGS)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--folder',type=Path,default=DEFAULT_FOLDER)
    p.add_argument('--identity-report',type=Path,action='append',default=[]);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--local-observations',action='store_true',help='Auditar la carpeta separada AppData/WDP/identidad_observada')
    p.add_argument('--persistent-only',action='store_true',help='No abrir ni reproyectar el ZIP; usar solo la copia temporal de SQLite')
    a=p.parse_args()
    from registro_observado import local_observation_folder
    r=audit(a.folder,a.identity_report,local_observation_folder() if a.local_observations else None,persistent_only=a.persistent_only)
    with a.output.open('x',encoding='utf-8') as f:json.dump(r,f,ensure_ascii=False,indent=2)
    print(json.dumps(dict(status=r['status'],sources=r['sources'],nodes=r['graph']['nodes'],edges=r['graph']['edges'],context_references=len(r['graph']['context_references']),reports=[dict(report=x['report'],status=x['status'],candidate_count=x.get('candidate_count'),recorded_evidence=x.get('recorded_evidence')) for x in r['reports']],output=str(a.output),**FLAGS),indent=2))

if __name__=='__main__':main()
