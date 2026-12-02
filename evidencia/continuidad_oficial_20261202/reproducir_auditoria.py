"""Audit the already archived real snapshots; no FM file writes or availability inference."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys
root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root/'codigo/motor_y_escritores'))
from continuidad_oficial import preview_participation
base=root/'evidencia/motor_oficial_20261202/divisiones'
load=lambda name:json.loads((base/(name+'.json')).read_text(encoding='utf-8'))
a=defaultdict(list);b=defaultdict(list)
for r in load('old_players')['players']:a[r['uid']].append(r)
for r in load('current_players')['players']:b[r['uid']].append(r)
pairs=[(a[u][0],b[u][0]) for u in a.keys()&b.keys() if type(u) is int and u>0 and len(a[u])==len(b[u])==1 and a[u][0]['birth'] and a[u][0]['birth']==b[u][0]['birth'] and a[u][0]['name']==b[u][0]['name']]
moved=[(x,y) for x,y in pairs if x['team']!=y['team']]
rows=load('resultado')['bound_rows']; previews=[preview_participation(r) for r in rows]
assert all(not p['write_authorized'] and 'new_pa' not in p for p in previews)
summary=dict(window=load('resultado')['window'],matched_native_identity=len(pairs),team_changed=len(moved),both_team_ids_present=sum(bool(x['team'] and y['team']) for x,y in moved),other_team_changes=sum(not(x['team'] and y['team']) for x,y in moved),bound_rows=len(rows),participation_status=dict(Counter(p['status'] for p in previews)),few_ratings_with_sufficient_minutes=sum(r['combined']['minutes']>=900 and r['combined']['rated_appearances']<15 for r in rows),explicit_zero_appearances=sum(r['combined']['starts']+r['combined']['substitute_appearances']==0 for r in rows),negative_proposals=0,write_authorized=False,game_writes=0,notes=['Different team IDs do not establish transfer type or dates.','Previously held players are not automatically available or healthy.','Previously filtered zero appearances are not present in the bound rows.'])
print(json.dumps(summary,ensure_ascii=False,indent=2))
