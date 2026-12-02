"""WDP 0.9.35: explicit registration of a saved state, never native lineage or writes."""
import argparse, json, sqlite3, uuid, warnings, collections
from pathlib import Path
from contextlib import closing
from registro import connect, snapshot_state, sha_file, hex_valid, history, ancestors, BUILD
from automatizacion import probe
from identificar_guardado import match_registry,inventory
from lectura_guardado import decode,compare,candidate_word
from menu_bridge import challenge_valid, session, single_game, now
SAVE_BUILD='27.1.1+2511875'

def birthday(p):
    d=p['dateOfBirth']; return d['year']*10000+d['month']*100+d['day'] if d else None

def migrate(c):
    c.execute('CREATE TABLE IF NOT EXISTS enrolled_reference(checkpoint TEXT PRIMARY KEY REFERENCES checkpoint(sha), reference_json TEXT NOT NULL, evidence_json TEXT NOT NULL)')
    c.commit()

def reference(c,sha,seed):
    r=c.execute('SELECT reference_json FROM enrolled_reference WHERE checkpoint=?',(sha,)).fetchone()
    return json.loads(r[0]) if r else seed.get(sha)

def continuity(c,parent,report,second,seed):
    # Heuristic evidence, never automatic lineage. A selected parent must be explicit.
    old=reference(c,parent,seed)
    if old is None or not old['rows']:raise ValueError('Padre sin referencias de continuidad suficientes; no heredar historial')
    prev={r[1]:r[2] for r in old['rows']};current={r[1]:r[2] for r in report['rows']}
    common=prev.keys()&current.keys()
    if any(prev[u]!=current[u] for u in common):raise ValueError('Conflicto de fecha de nacimiento con padre')
    if len(common)*100<70*len(prev):raise ValueError('Continuidad insuficiente (<70% de identidades del padre)')
    # Preserve applied PA evidence. Reject incompatible historical branch, not merely date.
    live={x['uid']:x for x in second['players']};latest={}
    for r in history(c,parent):latest.setdefault((r['uid'],r['birth']),r)
    checked=0
    for (u,b),r in latest.items():
        if r['delta_pa'] and u in live and birthday(live[u])==b:
            checked+=1
            if live[u]['potentialAbility']!=r['pa_after']:raise ValueError('PA historico incompatible; no heredar UID '+str(u))
    return dict(overlap=len(common),parent_reference_count=len(prev),historical_pa_checked=checked,native_lineage_verified=False)

def enroll(c,decoded,first,second,*,label=None,parent=None,confirmed=False,seed=None):
    if confirmed is not True or (label is None)==(parent is None):raise ValueError('Alta explicita: nueva carrera o padre concreto, no ambos')
    report=compare(decoded,first,second);sha=hex_valid(decoded['sha']);migrate(c)
    if c.execute('SELECT 1 FROM checkpoint WHERE sha=?',(sha,)).fetchone():raise ValueError('Guardado ya registrado; no duplicar')
    evidence=dict(matched=report['matched'],undecoded=report['undecoded'],warnings=decoded.get('warnings',{}),native_save_identity_verified=False,native_lineage_verified=False,write_authorized=False,user_declared=True)
    if parent:
        ck=c.execute('SELECT * FROM checkpoint WHERE sha=?',(hex_valid(parent),)).fetchone()
        if not ck or report['date']<ck['date'] or ck['build']!=BUILD:raise ValueError('Padre incompatible o fecha anterior')
        cid=ck['career'];prov='explicit_descendant'
    else:
        if not isinstance(label,str) or not label.strip() or len(label)>100:raise ValueError('Nombre de carrera invalido')
        cid=str(uuid.uuid4());prov='explicit_new_root'
    # Same transaction for career, checkpoint and reference. No orphan records.
    with c:
        c.execute('BEGIN IMMEDIATE')
        if c.execute('SELECT 1 FROM checkpoint WHERE sha=?',(sha,)).fetchone():raise ValueError('Guardado registrado durante el alta')
        equal=list(c.execute('SELECT sha,career FROM checkpoint WHERE population=? AND date=? AND build=? AND count=?',(report['population'],report['date'],BUILD,report['count'])))
        if equal:
            # Exact SHA is the key, not population. Only explicitly declared
            # descendants with a fully decoded population and a corroborated
            # disk word may coexist, and only inside the same registered career.
            if not parent or report['undecoded']!=0 or candidate_word(decoded.get('words')) is None or any(x['career']!=cid for x in equal):
                raise ValueError('Estado poblacional ya registrado; falta evidencia de descendencia')
            anchor=c.execute('SELECT evidence_json FROM enrolled_reference WHERE checkpoint=?',(parent,)).fetchone()
            observed=json.loads(anchor[0]).get('disk_identity_observation') if anchor else None
            if not isinstance(observed,dict) or observed.get('sha')!=parent or observed.get('build')!=SAVE_BUILD or candidate_word(observed.get('words'))!=candidate_word(decoded['words']):
                raise ValueError('Padre sin palabra de identidad corroborada para poblacion identica')
            evidence['identical_population_distinct_checkpoint']=True
        if parent:
            # Recheck parent and history inside the write transaction, not just before it.
            ck=c.execute('SELECT * FROM checkpoint WHERE sha=?',(parent,)).fetchone()
            if not ck or ck['career']!=cid or report['date']<ck['date'] or ck['build']!=BUILD:raise ValueError('Padre cambiado durante el alta')
            evidence.update(continuity(c,parent,report,second,seed or {}))
        # Persist only an observation tied to exact bytes and the explicit UUID.
        # Never choose a parent from an opaque word, including its second counter.
        word=candidate_word(decoded.get('words'))
        if parent:
            for ancestor in ancestors(c,parent):
                row=c.execute('SELECT evidence_json FROM enrolled_reference WHERE checkpoint=?',(ancestor['sha'],)).fetchone()
                if row is None:continue
                recorded=json.loads(row[0]).get('disk_identity_observation')
                if recorded is None:continue  # old checkpoint, no observation
                if not isinstance(recorded,dict) or recorded.get('sha')!=ancestor['sha'] or recorded.get('build')!=SAVE_BUILD or candidate_word(recorded.get('words')) is None:
                    raise ValueError('Evidencia de identidad registrada incompatible')
                if word is None or candidate_word(recorded['words'])!=word:
                    raise ValueError('Palabra de identidad ausente o contradictoria con ascendencia declarada')
        if word is not None:
            evidence['disk_identity_observation']=dict(sha=sha,build=SAVE_BUILD,words=decoded['words'])
        if not parent:c.execute('INSERT INTO career VALUES(?,?,0)',(cid,label.strip()))
        c.execute('INSERT INTO checkpoint VALUES(?,?,?,?,?,?,?,?,?)',(sha,cid,parent,report['date'],BUILD,decoded.get('name','Guardado registrado'),prov,report['population'],report['count']))
        c.execute('INSERT INTO enrolled_reference VALUES(?,?,?)',(sha,json.dumps(dict(date=report['date'],count=report['count'],rows=report['rows']),ensure_ascii=False),json.dumps(evidence,ensure_ascii=False)))
    return dict(status='REGISTERED_READ_ONLY',checkpoint=sha,career=cid,**evidence)

def select_enrollment_candidate(g, parent, hint=None):
    """Explicit selection; a correlated name disambiguates but never confirms ancestry."""
    if g['status']=='UNREGISTERED_POPULATION_CANDIDATE':
        if len(g['candidates'])!=1 or g.get('uncertain')!=[] or g['candidates'][0].get('registered') is not False:raise ValueError('Candidato unico incompatible')
        return g['candidates'][0]
    if g['status']!='AMBIGUOUS_SAVED_POPULATION' or not parent:raise ValueError('Alta bloqueada: '+g['status'])
    if not isinstance(hint,dict) or hint.get('status')!='EVENT_NAME_POPULATION_CANDIDATE_ONLY' or hint.get('event_cursor_correlated') is not True or hint.get('loads')!=g.get('loads') or any(hint.get(k) is not False for k in ('registration_authorized','native_lineage_verified','native_save_identity_verified','write_authorized')) or g.get('uncertain')!=[]:
        raise ValueError('Alta ambigua sin evento correlacionado')
    pair=hint.get('observed_save_pair')
    if pair is not None and (pair.get('source_sha')!=parent or pair.get('destination_sha')!=hint['checkpoint_candidate']):raise ValueError('Padre declarado contradictorio con pareja observada')
    matches=[x for x in g['candidates'] if x['sha']==hint['checkpoint_candidate'] and x.get('registered') is False and x.get('undecoded')==0 and x.get('matched')==g.get('players')]
    if len(matches)!=1:raise ValueError('Candidato ambiguo ya registrado o ausente')
    return matches[0]

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--folder',type=Path,required=True,help='Carpeta FM27WDPMenu instalada');p.add_argument('--save',type=Path,required=True);g=p.add_mutually_exclusive_group(required=True);g.add_argument('--new');g.add_argument('--parent');a=p.parse_args()
    f=a.folder;cfg=json.loads((f/'menu_config.json').read_text(encoding='utf-8-sig'));exe=Path(cfg['probe']);save=a.save.resolve();saves=Path(cfg['saves']).resolve()
    if save.parent!=saves or save.suffix.lower()!='.fm':raise ValueError('Selecciona un .fm dentro de la carpeta configurada')
    def challenge():
        ch=json.loads((f/'menu_sesion.json').read_text(encoding='utf-8-sig'))
        if not challenge_valid(ch,now()) or not single_game(ch['pid']):raise ValueError('Sesion FM no confirmada')
        return ch
    print('Carga el guardado seleccionado y no avances. Alta local: no autoriza escrituras.');print(save)
    if input('Escribe REGISTRAR para confirmar la carrera/ascendencia indicada: ').strip()!='REGISTRAR':return
    ch=challenge()
    def stable_read():
        if session(challenge())!=session(ch):raise ValueError('Sesion cambiada')
        snap=probe(exe,ch['pid'])
        if session(challenge())!=session(ch) or snap['saves_loaded']!=ch['loads']:raise ValueError('Sesion cambiada')
        return snap
    with closing(connect(f/'carreras.sqlite3')) as c:
        gate=match_registry(c,saves,stable_read)
        # For an ambiguous population, the user explicitly names the file and
        # parent, and a fresh correlated event must select that very same SHA.
        from eventos_guardado import read_candidate_hint,same_observer_cursor
        def selected(g):
            if g['status']=='UNREGISTERED_POPULATION_CANDIDATE':return select_enrollment_candidate(g,a.parent)
            before=challenge();hint=read_candidate_hint(f/'wdp_eventos_guardado.jsonl',g,before,now());after=challenge()
            if not same_observer_cursor(ch,before) or not same_observer_cursor(before,after):raise ValueError('Alta ambigua sin evento correlacionado')
            return select_enrollment_candidate(g,a.parent,hint)
        chosen=selected(gate)
        if str(save) not in chosen['aliases']:raise ValueError('Selecciona el candidato compatible')
        first=stable_read();decoded=decode(save);decoded['name']=save.name;second=stable_read()
        from identificar_guardado import same
        if not same(first,second) or snapshot_state(second)!=(gate['date'],BUILD,gate['population'],gate['players']):raise ValueError('Estado cambiado desde el inventario')
        if decoded['sha']!=chosen['sha'] or sha_file(save)[0]!=decoded['sha'] or {h:[str(a) for a in paths] for h,paths in inventory(saves).items()}!=gate['inventory']:raise ValueError('Archivos cambiados')
        if session(challenge())!=session(ch):raise ValueError('Sesion cambiada')
        if gate['status']=='AMBIGUOUS_SAVED_POPULATION' and selected(gate)['sha']!=chosen['sha']:raise ValueError('Evento cambiado durante el alta')
        seed=json.loads((f/'indices_historial.json').read_text(encoding='utf-8-sig'))
        result=enroll(c,decoded,first,second,label=a.new,parent=a.parent,confirmed=True,seed=seed)
    print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
