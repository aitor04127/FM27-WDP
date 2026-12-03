"""Compare exact saved-content hashes using corroborated resident observations.
Read-only advisory: never select a production parent, checkpoint or annual cycle.
"""
import argparse
import json
from pathlib import Path
from auditar_ascendencia_observada import audit, DEFAULT_FOLDER
from auditar_continuidad_residente import assess
from registro import hex_valid
from registro_observado import local_observation_folder
from identidad_carrera import FLAGS


def compare(graph, left, right):
    left, right = hex_valid(left), hex_valid(right)
    base = dict(schema=1, scope='resident_branch_advisory_only', left=left, right=right,
                selected_parent=None, selected_checkpoint=None, **FLAGS)
    by_sha = {sha: c for c in graph['components'] for sha in c['files']}
    a, b = by_sha.get(left), by_sha.get(right)
    if a is None or b is None:
        return dict(base, status='MISSING_OBSERVED_CONTENT')
    if a['issues'] or b['issues']:
        return dict(base, status='BLOCKED_COMPONENT_CONFLICT', issues=sorted(set(a['issues']+b['issues'])))
    if not a['career_candidate'] or not b['career_candidate']:
        return dict(base, status='UNANCHORED_COMPONENT_ONLY')
    base.update(left_career_candidate=a['career_candidate'], right_career_candidate=b['career_candidate'])
    if a is not b:
        return dict(base, status='DISTINCT_REGISTERED_CAREER_CANDIDATES_ONLY' if a['career_candidate'] != b['career_candidate'] else 'DISCONNECTED_SAME_CAREER_CANDIDATE_ONLY')
    if left == right:
        return dict(base, status='SAME_OBSERVED_CONTENT_ONLY')
    def chain(sha):
        path = [sha]
        while a['parent_candidates'].get(path[-1]):
            parents = a['parent_candidates'][path[-1]]
            if len(parents)!=1 or parents[0] in path or parents[0] not in a['files']:
                raise ValueError('Invalid observed ancestry')
            path.append(parents[0])
        return path
    try:
        x,y = chain(left), chain(right)
    except ValueError:
        return dict(base,status='BLOCKED_COMPONENT_CONFLICT')
    common = next((h for h in x if h in y),None)
    if common is None:
        return dict(base,status='NO_COMMON_OBSERVED_ANCESTOR')
    paths = [list(reversed(p[:p.index(common)+1])) for p in (x,y)]
    pairs = sorted(set((s,d) for p in paths for s,d in zip(p,p[1:])))
    evidence = []
    for s,d in pairs:
        r = assess(graph,s,d)
        evidence.append(dict(source=s,destination=d,status=r['status'],checks=r['checks']))
    base.update(common_observed_ancestor=common,left_path=paths[0],right_path=paths[1],edge_checks=evidence)
    if not all(e['checks'].get('observed_parent') is True for e in evidence):
        return dict(base,status='OBSERVED_BRANCH_EVIDENCE_INCOMPLETE')
    if common==left or common==right:
        return dict(base,status='RESIDENT_ANCESTOR_PATH_CORROBORATED_ONLY')
    return dict(base,status='RESIDENT_DIVERGENT_BRANCHES_CORROBORATED_ONLY')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--folder',type=Path,default=DEFAULT_FOLDER)
    p.add_argument('--observations',type=Path)
    p.add_argument('--left',required=True);p.add_argument('--right',required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    r=audit(a.folder,[],a.observations or local_observation_folder(),persistent_only=True)
    result=compare(r['graph'],a.left,a.right);result['sources']=r['sources']
    with a.output.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2)
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
