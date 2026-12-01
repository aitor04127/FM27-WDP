"""Local display-only history export, joined on UID and birthday. Never writes to FM."""
from registro import history, ancestors, hex_valid
from automatizacion import atomic_json
import re, json


def export(c, state, references):
    if state.get('status')!='KNOWN_STATE_READ_ONLY' or state.get('write_authorized') is not False or state.get('ui_authorized') is not False:
        raise ValueError('Unverified population state')
    sha=hex_valid(state['checkpoint']); ck=ancestors(c,sha)[0]
    if (ck['career'],ck['date'],ck['count'])!=(state['career'],state['date'],state['count']):raise ValueError('Checkpoint mismatch')
    ref=references.get(sha)
    if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='enrolled_reference'").fetchone():
        custom=c.execute('SELECT reference_json FROM enrolled_reference WHERE checkpoint=?',(sha,)).fetchone()
        if custom:ref=json.loads(custom[0])
    if ref is None:raise ValueError('No verified index reference for checkpoint')
    if (ref['date'],ref['count'])!=(ck['date'],ck['count']):raise ValueError('Index reference mismatch')
    by_identity={};indices=set();uids=set()
    for index,uid,birth,aliases in ref['rows']:
        if type(index) is not int or not 0<=index<16777216 or index in indices or type(uid) is not int or uid<=0 or uid in uids or type(birth) is not int or not aliases or any(not isinstance(a,str) or not a.strip() for a in aliases):raise ValueError('Invalid or ambiguous reference')
        indices.add(index);uids.add(uid);by_identity[uid,birth]=(index,aliases)
    rows=history(c,sha);records=[]
    for r in rows:
        match=by_identity.get((r['uid'],r['birth']))
        if match is None:continue
        index,aliases=match
        if not re.fullmatch(r'\d{4}/\d{2}',r['season']) or not -3<=r['delta_ca']<=3 or not -5<=r['delta_pa']<=20:raise ValueError('Invalid history record')
        records.append(dict(index=index,uid=r['uid'],birth=r['birth'],name=r['name'],aliases=aliases,season=r['season'],delta_ca=r['delta_ca'],delta_pa=r['delta_pa'],evidence=r['evidence']))
    return dict(schema=1,scope='registered_test_history_read_only',checkpoint_id=sha,career_id=ck['career'],game_date=ck['date'],generation=state['generation'],records=records)


def publish_history(c,state,references,path):
    if state.get('status')!='KNOWN_STATE_READ_ONLY':return state
    result=export(c,state,references)
    atomic_json(path,result)
    state.update(history_generation=result['generation'],history_visible=len(result['records']))
    return state
