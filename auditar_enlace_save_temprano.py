"""Join early disk evidence, a prior resident LOAD and a later full observation.
Advisory only. Never insert an observed edge, infer native parentage or authorize writes.
A later unnamed SAVE remains unresolved, even if a subsequent LOAD corroborates bytes.
"""
import argparse
import hashlib
import json
from pathlib import Path
from auditar_ascendencia_observada import audit, DEFAULT_FOLDER
from auditar_continuidad_residente import assess
from captura_save_temprana import target_receipts, SCOPE
from diagnostico_sesion import DiagnosticRecorder, encoded, make_observation
from eventos_guardado import observed_filename, parse_operations, unique_population_name, name_hash
from identidad_carrera import FLAGS
from menu_core import challenge_valid, session
from registro import hex_valid, sha_file, date_valid
from registro_observado import local_observation_folder, full_observation_receipt


def correlate(graph, source, destination, filename, early, records, since=0):
    source=hex_valid(source);destination=hex_valid(destination)
    if source==destination:raise ValueError('Source equals destination')
    prior=assess(graph,source,since=since)
    base=dict(schema=1,scope='early_save_lineage_advisory_only',source=source,destination=destination,
              selected_parent=None,selected_checkpoint=None,**FLAGS)
    def result(status,**kw):return dict(base,status=status,**kw)
    if prior['status']!='SOURCE_AUTOMATIC_LOAD_CORROBORATED':return result('SOURCE_NOT_CORROBORATED')
    wanted=name_hash(filename)
    if not early:return result('EARLY_RECEIPT_MISSING')
    # assess() has checked all full-receipt digests, profiles, flags and cursor conflicts.
    full=[x['receipt'] for x in graph['capture_receipts'] if x['receipt']['origin']=='MENU_MULTIFACTOR_READ_ONLY']
    source_receipts=[r for r in full if r['operation']=='LOAD' and r['sha']==source and r['captured_utc']>=since]
    valid=[]
    for r in records:
        try:
            if make_observation(r['gate'],r['menu'],r['events'],r['challenge'],r['challenge'],r['captured_utc'])==r:valid.append(r)
        except (ValueError,TypeError,KeyError,AttributeError):continue
    findings=[];reasons=set()
    for e in early:
        try:
            if (e['schema']!=1 or e['scope']!=SCOPE or e['status']!='NAMED_SAVE_DISK_BYTES_OBSERVED_ONLY'
                    or e['sha']!=destination or e['name_hash']!=wanted or any(type(e.get(k)) is not type(v) or e[k]!=v for k,v in FLAGS.items())):raise ValueError('INVALID_EARLY_RECEIPT')
            t=e['captured_utc'];ch=e['challenge'];seq=e['observer_cursor']['seq'];request=e['request_seq']
            if (not challenge_valid(ch,t) or session(ch)!=(e['pid'],e['nonce'],e['loads']) or ch['observer_cursor']!=e['observer_cursor']
                    or e['run']!=ch['observer_cursor']['run'] or type(seq) is not int or type(request) is not int
                    or not 1<request<seq<512 or type(e['size']) is not int or e['size']<=0 or t<since):raise ValueError('INVALID_EARLY_CONTEXT')
            loads=[l for l in source_receipts if (l['run'],l['pid'],l['nonce'],l['loads'])==(e['run'],e['pid'],e['nonce'],e['loads']) and l['seq']+1==request]
            if len(loads)!=1:raise ValueError('NO_DIRECT_RESIDENT_LOAD')
            load=loads[0]
            old=[]
            for r in valid:
                receipt=full_observation_receipt(r)
                if receipt and json.loads(receipt[2])==load:old.append(r)
            if len(old)!=1:raise ValueError('SOURCE_FULL_OBSERVATION_MISSING_OR_AMBIGUOUS')
            old=old[0];old_gate=old['gate'];old_aliases=old_gate['inventory'][source]
            origin_event=observed_filename(old['events'],old['challenge'],old['captured_utc'])
            if not origin_event or origin_event[2]['operation']!='LOAD' or not origin_event[4]:raise ValueError('SOURCE_EVENT_UNVERIFIED')
            origin_name=origin_event[-1]
            source_paths=[p for p in old_aliases if name_hash(p)==origin_name]
            if len(source_paths)!=1:raise ValueError('SOURCE_PATH_AMBIGUOUS')
            src=unique_population_name(old_gate,origin_name)
            if not src or src[0]!=source or old_gate['uncertain']!=[]:raise ValueError('SOURCE_POPULATION_UNVERIFIED')
            word=src[1]['disk_identity_candidate'];date=date_valid(old_gate['date'])
            if type(word) is not int or not 0<word<2**32 or graph['node_metadata'].get(source)!=[word,date]:raise ValueError('SOURCE_METADATA_CONFLICT')
            candidates=[]
            for r in valid:
                rows=r['events'];g=r['gate'];captured=r['captured_utc']
                if session(r['challenge'])!=session(ch) or len(rows)<seq or rows[:len(old['events'])]!=old['events']:continue
                if hashlib.sha256(encoded(rows[:seq])).hexdigest()!=e['event_prefix_sha']:continue
                event=observed_filename(rows[:seq],ch,t)
                if event is None:continue
                _,_,op,_,correlated,cursor,structural,name=event
                if (not correlated or name!=wanted or cursor!=(e['run'],seq) or op['operation']!='SAVE'
                        or op['request_seq']!=request or op['completion_seqs']!=e['completion_seqs']
                        or op['completion_utc_ms']!=e['completion_utc_ms'] or bool(structural)!=e['structural_name']):continue
                if not load['captured_utc']*1000<rows[request-1]['utc'] or not op['completion_utc_ms']//1000<=t<=captured:continue
                # The receipt is bound to the exact prefix, before any subsequent request.
                if len(rows)>seq and t*1000+999>=rows[seq]['utc']:continue
                ops,_,complete=parse_operations(rows)
                later=[o for o in ops if o['request_seq']>seq]
                if not complete or any(o['operation']!='SAVE' for o in later):continue
                if not 0<=captured-t<=900 or g.get('uncertain')!=[] or g.get('status') not in ('AMBIGUOUS_SAVED_POPULATION','UNREGISTERED_POPULATION_CANDIDATE','REGISTERED_POPULATION_CANDIDATE'):continue
                if source_paths[0] not in g.get('inventory',{}).get(source,[]):continue
                source_hits=[(h,p) for h,paths in g['inventory'].items() for p in paths if name_hash(p)==origin_name]
                if source_hits!=[(source,source_paths[0])]:continue
                dest=unique_population_name(g,wanted)
                if not dest or dest[0]!=destination or dest[1]['disk_identity_candidate']!=word or date_valid(g['date'])<date:continue
                candidates.append(dict(population=g['players'],date=g['date'],later_saves=[o['request_seq'] for o in later],capture_utc=captured))
            if not candidates:raise ValueError('NO_COMPATIBLE_POST_SAVE_FULL_OBSERVATION')
            if len({(c['date'],c['population']) for c in candidates})!=1:raise ValueError('CONFLICTING_POST_SAVE_OBSERVATIONS')
            # Never resolve conflicting persistent ancestry using weaker evidence.
            comps=[c for c in graph['components'] if destination in c['files']]
            if any(c['issues'] or c['career_candidate'] not in (None,prior['career_candidate']) or c['parent_candidates'].get(destination,[]) not in ([],[source]) for c in comps):raise ValueError('DESTINATION_GRAPH_CONFLICT')
            c=min(candidates,key=lambda x:x['capture_utc'])
            meta=graph['node_metadata'].get(destination)
            if meta is not None and meta!=[word,c['date']]:raise ValueError('DESTINATION_METADATA_CONFLICT')
            reloads=[r for r in full if r['sha']==destination and r['operation']=='LOAD' and r['run']!=e['run'] and r['pid']!=e['pid'] and r['nonce']!=e['nonce'] and r['captured_utc']>c['capture_utc'] and meta==[word,c['date']]]
            findings.append(dict(run=e['run'],save_seq=seq,source_seq=load['seq'],disk_word_candidate=word,
                                 career_candidate=prior['career_candidate'],early_captured_utc=t,**c,
                                 restart_load_correlated=bool(reloads)))
        except (ValueError,TypeError,KeyError,AttributeError) as ex:reasons.add(str(ex))
    if not findings:return result('EARLY_SAVE_LINK_NOT_CORROBORATED',reasons=sorted(reasons))
    if len(findings)!=1 or reasons:return result('EARLY_SAVE_EVIDENCE_CONFLICT',reasons=sorted(reasons),candidate_count=len(findings))
    f=findings[0]
    return result('EARLY_SAVE_AND_RELOAD_CANDIDATE_ONLY' if f['restart_load_correlated'] else 'EARLY_SAVE_LINK_CANDIDATE_ONLY',
                  evidence=f,unresolved_later_saves=bool(f['later_saves']),source_bytes_at_load_verified=False)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--folder',type=Path,default=DEFAULT_FOLDER);p.add_argument('--observations',type=Path)
    p.add_argument('--source',required=True);p.add_argument('--save',type=Path,required=True)
    p.add_argument('--since',type=int,default=0);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();local=a.observations or local_observation_folder();sha,st=sha_file(a.save)
    graph=audit(a.folder,[],local,persistent_only=True)['graph']
    records=[]
    for folder in (local,a.folder):
        for r in DiagnosticRecorder(folder).load():
            if r not in records:records.append(r)
    early=target_receipts(local,sha,a.save.name)
    report=correlate(graph,a.source,sha,a.save.name,early,records,a.since)
    report['resident_continuity']=assess(graph,a.source,sha,a.since)
    report['early_receipt_count']=len(early)
    again,end=sha_file(a.save)
    if (again,end.st_size,end.st_mtime_ns)!=(sha,st.st_size,st.st_mtime_ns):raise ValueError('Destination changed during audit')
    with a.output.open('x',encoding='utf-8') as f:json.dump(report,f,indent=2,ensure_ascii=False)
    print(json.dumps(report,indent=2,ensure_ascii=False))

if __name__=='__main__':main()
