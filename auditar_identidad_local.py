"""Persist local observed-path UUIDs, never native identity or production registration.
The input is a snapshot of the existing observed registry, not live game state.
Only the isolated local UUID database is writable; no automatic merge of UUIDs.
Annual candidates are pending observations, not reservations or applied history.
"""
import argparse
import datetime as dt
import json
import sqlite3
import uuid
from contextlib import closing
from pathlib import Path
from auditar_ascendencia_observada import audit, DEFAULT_FOLDER
from auditar_componentes_residentes import describe
from registro_observado import local_observation_folder
from identidad_carrera import FLAGS
from registro import hex_valid
from fecha_anual import as_date, load_settings, schedule

NAME = 'wdp_identidad_local_observada.sqlite3'
SCHEMA = '''CREATE TABLE local_identity(
    id TEXT PRIMARY KEY NOT NULL, root TEXT UNIQUE NOT NULL,
    first_reference_date INTEGER NOT NULL);
CREATE TABLE local_member(
    sha TEXT PRIMARY KEY NOT NULL, id TEXT NOT NULL REFERENCES local_identity(id));
PRAGMA user_version=1;'''
CYCLE_SCHEMA = '''CREATE TABLE local_annual_candidate(
    id TEXT NOT NULL REFERENCES local_identity(id), cycle_year INTEGER NOT NULL,
    sha TEXT NOT NULL REFERENCES local_member(sha), observed_date INTEGER NOT NULL,
    due_date TEXT NOT NULL, PRIMARY KEY(id,cycle_year));'''



def open_store(path):
    path = Path(path)
    if path.name != NAME or path.is_symlink():
        raise ValueError('Ruta ajena al registro local observado')
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=5)
    try:
        db.execute('PRAGMA foreign_keys=ON')
        db.execute('BEGIN IMMEDIATE')
        names = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        version = db.execute('PRAGMA user_version').fetchone()[0]
        if not names and version == 0:
            # Do not use executescript: it would commit the lock prematurely.
            for sql in SCHEMA.split(';'):
                if sql.strip(): db.execute(sql)
        elif (names,version) not in (({'local_identity','local_member'},1),
                                     ({'local_identity','local_member','local_annual_candidate'},2)):
            raise ValueError('Esquema local no reconocido')
        if version in (0,1):
            db.execute(CYCLE_SCHEMA)
            db.execute('PRAGMA user_version=2')
        if db.execute('PRAGMA foreign_key_check').fetchone():
            raise ValueError('Registro local inconsistente')
        db.commit()
        return db
    except BaseException:
        db.close()
        raise


def annual_candidate(db, graph, ident, path, observed_date, cal):
    """One pending observation per local UUID/year; never an applied cycle.

    Compare against current corroborated paths, not a stored assertion of ancestry.
    Caller owns the transaction. No branch switch, older cycle or changed policy
    can silently replace a pending candidate. No writer consumes this table.
    """
    def result(status, **extra):
        return dict(scope='local_annual_candidate_only',status=status,
                    applied_ledger_verified=False,selected_checkpoint=None,
                    selected_parent=None,**FLAGS,**extra)
    if cal is None or not cal['date_reached_if_same_observed_path']:
        return result('LOCAL_ANNUAL_NOT_DUE',next_due_date=cal['next_due_date'] if cal else None)
    year,due=cal['cycle_year'],cal['due_date'];sha=path[-1]
    rows=db.execute('SELECT cycle_year,sha,observed_date,due_date FROM local_annual_candidate WHERE id=? ORDER BY cycle_year DESC',(ident,)).fetchall()
    for y,old,old_date,old_due in rows:
        if type(y) is not int or dt.date.fromisoformat(old_due).isoformat()!=old_due or as_date(old_date).isoformat()<old_due or old_due[:4]!=str(y) or db.execute('SELECT id FROM local_member WHERE sha=?',(old,)).fetchone()!=(ident,):
            raise ValueError('Candidato anual local inconsistente')
        hex_valid(old)
    if rows:
        y,old,old_date,old_due=rows[0]
        info=dict(cycle_year=year,existing_year=y,existing_candidate_sha=old)
        if year<y:
            return result('LOCAL_ANNUAL_OLDER_CYCLE_REVIEW',**info)
        if year==y and due!=old_due:
            return result('LOCAL_ANNUAL_POLICY_CHANGED_REVIEW',**info)
        old_advice=describe(graph,old).get('requested_root_path',{})
        if old_advice.get('status')!='REQUESTED_PATH_LOAD_CORROBORATED_ONLY':
            return result('LOCAL_ANNUAL_PREVIOUS_PATH_UNCORROBORATED',**info)
        old_path=old_advice['path']
        if old_advice['observed_root']!=path[0] or graph['node_metadata'][old][1]!=old_date:
            return result('LOCAL_ANNUAL_PREVIOUS_PATH_UNCORROBORATED',**info)
        if sha==old and year==y:
            return result('LOCAL_ANNUAL_CANDIDATE_REUSED',**info)
        if old not in path:
            return result('LOCAL_ANNUAL_OLDER_PATH_REVIEW' if sha in old_path else 'LOCAL_ANNUAL_OTHER_BRANCH_REVIEW',**info)
        if observed_date<old_date:
            return result('LOCAL_ANNUAL_OLDER_PATH_REVIEW',**info)
        if year==y:
            db.execute('UPDATE local_annual_candidate SET sha=?,observed_date=? WHERE id=? AND cycle_year=?',(sha,observed_date,ident,year))
            return result('LOCAL_ANNUAL_CANDIDATE_ADVANCED',cycle_year=year,candidate_sha=sha)
    db.execute('INSERT INTO local_annual_candidate VALUES(?,?,?,?,?)',(ident,year,sha,observed_date,due))
    return result('LOCAL_ANNUAL_CANDIDATE_CREATED',cycle_year=year,candidate_sha=sha)


def reconcile(db, graph, sha, settings_path, guard=lambda:None):
    sha = hex_valid(sha)
    base = dict(sha=sha, scope='persistent_local_observed_path_only',
                local_observed_uuid=None, selected_parent=None, selected_checkpoint=None,
                applied_ledger_verified=False, **FLAGS)
    advice = describe(graph, sha)
    p = advice.get('requested_root_path', {})
    if p.get('status') != 'REQUESTED_PATH_LOAD_CORROBORATED_ONLY':
        return dict(base, status='LOCAL_PATH_NOT_CORROBORATED', evidence_status=p.get('status',advice['status']))
    try:
        path = [hex_valid(s) for s in p['path']]
        root = hex_valid(p['observed_root'])
        if not path or path[0] != root or path[-1] != sha or len(set(path)) != len(path):
            raise ValueError('Camino incompatible')
        dates = [graph['node_metadata'][s][1] for s in path]
        parsed = [as_date(d) for d in dates]
        if parsed != sorted(parsed): raise ValueError('Cronologia incompatible')
        month, day = load_settings(settings_path)
        db.execute('BEGIN IMMEDIATE')
        try:
            ids = {row[0] for s in path for row in db.execute('SELECT id FROM local_member WHERE sha=?',(s,))}
            if len(ids)>1:
                raise ValueError('Dos UUID existentes: fusion prohibida')
            created = not ids
            if created:
                ident = str(uuid.uuid4()); first = dates[0]
                db.execute('INSERT INTO local_identity VALUES(?,?,?)',(ident,root,first))
            else:
                ident = next(iter(ids))
                stored = db.execute('SELECT root,first_reference_date FROM local_identity WHERE id=?',(ident,)).fetchone()
                if stored is None or str(uuid.UUID(ident)) != ident:
                    raise ValueError('UUID local inconsistente')
                old_root,first = stored
                as_date(first)
                if db.execute('SELECT id FROM local_member WHERE sha=?',(old_root,)).fetchone() != (ident,):
                    raise ValueError('Raiz local no vinculada')
                if old_root != root:
                    if old_root not in path:
                        raise ValueError('Cambio de raiz sin camino corroborado')
                    db.execute('UPDATE local_identity SET root=? WHERE id=?',(root,ident))
            for s in path:
                db.execute('INSERT OR IGNORE INTO local_member VALUES(?,?)',(s,ident))
                if db.execute('SELECT id FROM local_member WHERE sha=?',(s,)).fetchone() != (ident,):
                    raise ValueError('Miembro asignado a otro UUID')
            # The first tracked date is frozen, even if an older root is found.
            # A newly encountered earlier checkpoint must not backdate the cycle.
            cal = None
            if as_date(dates[-1]) >= as_date(first):
                raw = schedule(dates[-1],first,month,day)
                cal = {k:raw[k] for k in ('game_date','cycle_year','due_date','next_due_date','month','day')}
                cal['date_reached_if_same_observed_path'] = raw['status']=='DATE_REACHED_READ_ONLY'
            annual = annual_candidate(db,graph,ident,path,dates[-1],cal)
            guard()
            db.commit()
        except BaseException:
            db.rollback()
            raise
        return dict(base, status='LOCAL_OBSERVED_UUID_CREATED' if created else 'LOCAL_OBSERVED_UUID_REUSED',
                    local_observed_uuid=ident, observed_root=root, observed_path=path,
                    first_reference_date=first, observed_date=dates[-1], calendar_candidate=cal,
                    calendar_status='CONDITIONAL_LOCAL_CALENDAR_ONLY' if cal else 'OBSERVED_DATE_BEFORE_FIRST_REFERENCE',
                    annual_candidate=annual, component_complete=advice['component_complete'],
                    uncorroborated_edges=advice['uncorroborated_edges'])
    except (ValueError,TypeError,KeyError,AttributeError,OverflowError,OSError,sqlite3.Error) as e:
        return dict(base,status='LOCAL_IDENTITY_BLOCKED',error=str(e)[:250])


def observe_resident(folder, local, receipt, anchor, guard):
    """Use only the just-recorded automatic event, never an old matching SHA.
    Called after the observation lock is released; the only mutable store is NAME.
    A SAVE without a corroborated LOAD of its destination remains pending.
    """
    from eventos_guardado import observer_cursor
    from auditar_continuidad_residente import validated_receipts
    folder,local=Path(folder),Path(local)
    if receipt.get('status') not in ('OBSERVATION_RECORDED','OBSERVATION_ALREADY_RECORDED'):
        return dict(status='RESIDENT_LOCAL_CAPTURE_NOT_FULL')
    sha=hex_valid(receipt['file_candidate']);cursor=observer_cursor(anchor)
    guard()
    graph=audit(folder,[],local,persistent_only=True)['graph']
    rows,invalid,conflict=validated_receipts(graph)
    if invalid or conflict or cursor is None or not any(
            (r['run'],r['seq'])==cursor and r['sha']==sha and r['operation']==receipt['operation']
            and (r['pid'],r['nonce'],r['loads'])==(anchor['pid'],anchor['nonce'],anchor['loads']) for r in rows):
        return dict(status='RESIDENT_LOCAL_RECEIPT_NOT_CORROBORATED')
    guard()
    with closing(open_store(local/NAME)) as db:
        guard()
        return reconcile(db,graph,sha,folder/'fecha_anual.json',guard)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--folder',type=Path,default=DEFAULT_FOLDER)
    p.add_argument('--observations',type=Path)
    p.add_argument('--store',type=Path)
    p.add_argument('--settings',type=Path)
    p.add_argument('--sha',action='append',required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--persist-local',action='store_true',required=True)
    a=p.parse_args()
    local=a.observations or local_observation_folder()
    store=a.store or local/NAME
    if a.output.exists(): p.error('El informe ya existe')
    shas=list(dict.fromkeys(hex_valid(s) for s in a.sha))
    report=audit(a.folder,[],local,persistent_only=True)
    with closing(open_store(store)) as db:
        rows=[reconcile(db,report['graph'],s,a.settings or a.folder/'fecha_anual.json') for s in shas]
    result=dict(schema=1,scope='local_observed_uuid_registry_only',results=rows,
                sources=report['sources'],applied_ledger_verified=False,**FLAGS)
    with a.output.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2)
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
