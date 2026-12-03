"""Read-only identities for observed components, including unregistered careers.
An observed root is a local content namespace, not a native career identifier.
No database updates, registration, parent selection or production authorization.
"""
import argparse
import hashlib
import json
from pathlib import Path
from auditar_ascendencia_observada import audit, DEFAULT_FOLDER
from auditar_continuidad_residente import validated_receipts
from registro import hex_valid
from registro_observado import local_observation_folder
from identidad_carrera import FLAGS


def describe(graph, sha, since=0):
    sha=hex_valid(sha)
    if type(since) is not int or since<0:raise ValueError('Invalid since')
    base=dict(sha=sha,observed_component_id=None,observed_root=None,
              selected_parent=None,selected_checkpoint=None,**FLAGS)
    matches=[c for c in graph['components'] if sha in c['files']]
    if len(matches)!=1:return dict(base,status='MISSING_OR_AMBIGUOUS_OBSERVED_CONTENT')
    c=matches[0]
    if c['issues']:return dict(base,status='BLOCKED_COMPONENT_CONFLICT',issues=c['issues'])
    receipts,invalid,conflict=validated_receipts(graph)
    if invalid or conflict:return dict(base,status='BLOCKED_RECEIPT_CONFLICT',invalid_receipts=invalid)
    members=set(c['files']);parents=c['parent_candidates']
    roots=members-set(parents)
    if len(roots)!=1 or set(parents)-members:return dict(base,status='AMBIGUOUS_OBSERVED_ROOT')
    root=next(iter(roots))
    root_loads=[r for r in receipts if r['sha']==root and r['operation']=='LOAD']
    if not root_loads:return dict(base,status='ROOT_AUTOMATIC_LOAD_MISSING')
    # Require each path to be a tree of corroborated transitions. An unrelated
    # or unverified edge must not silently enlarge an identity namespace.
    checked=[]
    for dest in sorted(members-{root}):
        path=set();cur=dest
        while cur!=root:
            ps=parents.get(cur,[])
            if cur in path or len(ps)!=1 or ps[0] not in members:
                return dict(base,status='BLOCKED_COMPONENT_CONFLICT')
            path.add(cur);cur=ps[0]
        parent=parents[dest][0]
        pairs=[(l,s) for l in receipts if l['sha']==parent and l['operation']=='LOAD'
               for s in receipts if s['sha']==dest and s['operation']=='SAVE'
               and (l['run'],l['pid'],l['nonce'],l['loads'])==(s['run'],s['pid'],s['nonce'],s['loads'])
               and l['seq']+1==s['request_seq'] and l['captured_utc']<=s['captured_utc']
               and any(e['source']==parent and e['destination']==dest and e['run']==s['run'] and e['seq']==s['seq'] for e in graph['edge_evidence'])]
        if not pairs:return dict(base,status='OBSERVED_COMPONENT_EDGE_UNCORROBORATED',blocked_edge=[parent,dest])
        checked.append([parent,dest])
    loads=[r for r in receipts if r['sha']==sha and r['operation']=='LOAD' and r['captured_utc']>=since]
    # Content root is stable on extension of the observed tree, not guaranteed
    # stable if an earlier ancestor is discovered. Never use as a native UUID.
    namespace='wdp-observed-root-v1:'+root
    return dict(base,status='OBSERVED_COMPONENT_LOAD_CORROBORATED_ONLY' if loads else 'OBSERVED_COMPONENT_CURRENT_LOAD_MISSING',
                observed_component_id=hashlib.sha256(namespace.encode('ascii')).hexdigest(),observed_root=root,
                registered_career_candidate=c['career_candidate'],component_size=len(members),
                automatic_load_correlated=bool(loads),load_receipts=loads,corroborated_edges=checked,
                identity_scope='local_observed_root_not_native_or_permanent')


def compare_components(graph,left,right,since=0):
    a,b=describe(graph,left),describe(graph,right,since)
    base=dict(schema=1,scope='observed_component_identity_advisory_only',left=a,right=b,
              selected_parent=None,selected_checkpoint=None,**FLAGS)
    if not a['observed_component_id'] or not b['observed_component_id']:
        return dict(base,status='COMPONENT_EVIDENCE_INCOMPLETE')
    if not b['automatic_load_correlated']:
        return dict(base,status='RIGHT_AUTOMATIC_LOAD_MISSING')
    if a['observed_component_id']==b['observed_component_id']:
        return dict(base,status='SAME_CORROBORATED_OBSERVED_COMPONENT_ONLY')
    return dict(base,status='DISTINCT_CORROBORATED_OBSERVED_COMPONENTS_ONLY')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--folder',type=Path,default=DEFAULT_FOLDER)
    p.add_argument('--observations',type=Path)
    p.add_argument('--left',required=True);p.add_argument('--right',required=True)
    p.add_argument('--since',type=int,default=0);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();r=audit(a.folder,[],a.observations or local_observation_folder(),persistent_only=True)
    result=compare_components(r['graph'],a.left,a.right,a.since);result['sources']=r['sources']
    with a.output.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2)
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
