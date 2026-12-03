"""Read-only retrospective SAVE diagnosis from the existing event log and bundles.
Never replay into the installed registry, infer a native parent or read game memory.
"""
import argparse
import hashlib
import json
from pathlib import Path
from auditar_ascendencia_observada import DEFAULT_FOLDER, audit
from diagnostico_sesion import DiagnosticRecorder, evidence_hint, summarize
from eventos_guardado import (read_event_rows, latest_run, parse_operations, name_hash,
                              observed_filename, observer_cursor, HINT_TTL)
from registro_observado import local_observation_folder, profile_from_observation
from identidad_carrera import FLAGS


def operations_for(rows, filename):
    run=latest_run(rows);ops,_,complete=parse_operations(run);wanted=name_hash(filename)
    return dict(run=run[0]['run'],pid=run[0]['pid'],complete=complete,operations=[dict(
        operation=o['operation'],request_seq=o['request_seq'],completion_seqs=o['completion_seqs'],
        completion_utc_ms=o['completion_utc_ms'],duration_ms=o['duration_ms'],
        target_name_matches=wanted in o['observed_name_hashes']+o['structural_filename_hashes'],
        known_name_count=len(o['observed_name_hashes']),structural_name_count=len(o['structural_filename_hashes'])) for o in ops])


def inspect_record(r, sha, filename):
    g=r['gate'];ch=r['challenge'];menu=r['menu'];t=r['captured_utc'];run=latest_run(r['events'])
    ops=operations_for(run,filename);last=ops['operations'][-1] if ops['operations'] else {}
    target=[c for c in g.get('candidates',[]) if c['sha']==sha]
    wanted=name_hash(filename)
    paths=[]
    for key,aliases in g.get('inventory',{}).items():
        for path in aliases:
            try:
                if name_hash(path)==wanted:paths.append(key)
            except ValueError:pass
    hint=evidence_hint(g,run,ch,t,menu)
    m=(menu.get('career_identity_candidate') or {}).get('multifactor') or {}
    age=t-last['completion_utc_ms']//1000 if last else None
    profile=profile_from_observation(r)
    return dict(captured_utc=t,origin=menu.get('capture_origin'),gate_status=g.get('status'),
                menu_status=menu.get('status'),run=ops['run'],pid=ch.get('pid'),loads=ch.get('loads'),
                cursor=observer_cursor(ch),operation=last,age_seconds=age,within_live_ttl=age is not None and 0<=age<=HINT_TTL,
                event_filename_valid_at_capture=observed_filename(run,ch,t) is not None,
                event_filename_valid_archived=observed_filename(run,ch,t,diagnostic_max_age=900) is not None,
                target_in_inventory=sha in g.get('inventory',{}),target_name_shas=paths,
                target_population=[{k:c.get(k) for k in ('matched','undecoded','disk_identity_candidate')} for c in target],
                players=g.get('players'),uncertain_count=len(g.get('uncertain') or []),
                hint_sha=(hint or {}).get('checkpoint_candidate'),hint_revalidated=hint==r.get('hint'),
                multifactor_status=m.get('status'),multifactor_sha=m.get('file_candidate'),
                context_errors=m.get('context_errors'),valid_profile_sha=profile[0] if profile else None)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--folder',type=Path,default=DEFAULT_FOLDER)
    p.add_argument('--observations',type=Path,default=None)
    p.add_argument('--save',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();local=a.observations or local_observation_folder()
    with a.save.open('rb') as f:sha=hashlib.file_digest(f,'sha256').hexdigest()
    out=dict(schema=1,scope='retrospective_save_diagnosis_only',target_sha=sha,target_name=a.save.name,**FLAGS)
    try:out['events']=operations_for(read_event_rows(a.folder/'wdp_eventos_guardado.jsonl'),a.save.name)
    except (OSError,ValueError,TypeError,KeyError) as e:out['events_error']=str(e)
    try:
        menu=json.loads((a.folder/'menu_estado.json').read_text(encoding='utf-8-sig'))
        advice=menu.get('career_identity_candidate') or {};multi=advice.get('multifactor') or {}
        out['current_menu']=dict(status=menu.get('status'),career_status=advice.get('status'),multifactor_status=multi.get('status'),file_candidate=multi.get('file_candidate'),name_observation=multi.get('name_observation'),context_errors=multi.get('context_errors'))
    except (OSError,ValueError,TypeError,AttributeError) as e:out['current_menu_error']=str(e)
    out['bundles']={}
    for label,folder in [('installed',a.folder),('local',local)]:
        try:
            records=DiagnosticRecorder(folder).load();items=[]
            for r in records:
                try:items.append(inspect_record(r,sha,a.save.name))
                except (ValueError,TypeError,KeyError,AttributeError) as e:items.append(dict(error=str(e)))
            out['bundles'][label]=dict(count=len(records),records=items,unresolved_saves=summarize(records)['unresolved_saves'])
        except (OSError,ValueError,TypeError,KeyError) as e:out['bundles'][label]=dict(error=str(e))
    from captura_save_temprana import target_receipts
    try:out['early_save_disk_evidence']=target_receipts(local,sha,a.save.name)
    except (OSError,ValueError,TypeError,KeyError) as e:out['early_save_disk_evidence_error']=str(e)
    try:
        graph=audit(a.folder,[],local,persistent_only=True)['graph']
        out['persistent']=dict(nodes=graph['nodes'],edges=graph['edges'],target_registered=sha in graph['node_metadata'],
                               target_receipts=[x['receipt'] for x in graph['capture_receipts'] if x['sha']==sha],
                               target_edges=[x for x in graph['edge_evidence'] if x['destination']==sha],
                               recent_receipts=[x['receipt'] for x in sorted(graph['capture_receipts'],key=lambda x:x['receipt']['captured_utc'])[-12:]])
    except (OSError,ValueError,TypeError,KeyError) as e:out['persistent_error']=str(e)
    with a.save.open('rb') as f:out['file_unchanged_during_audit']=hashlib.file_digest(f,'sha256').hexdigest()==sha
    with a.output.open('x',encoding='utf-8') as f:json.dump(out,f,indent=2,ensure_ascii=False)
    print('Informe:',a.output)
    print('SHA:',sha)
    print('Solo lectura; sin registro ni escrituras en FM.')

if __name__=='__main__':main()
