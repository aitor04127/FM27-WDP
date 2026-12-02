"""Durable observed lineage, isolated from the production registry.

An exact registered SHA can anchor a component to an existing WDP UUID, but
observations never register checkpoints, assign parents or authorize writes.
Only edges derived from coherent observations connect files, not opaque words.
"""
import sqlite3
import ntpath,posixpath
from pathlib import PureWindowsPath, PurePosixPath
from contextlib import closing
from pathlib import Path
from registro import hex_valid,date_valid

NAME='wdp_linaje_observado.sqlite3'
FLAGS=dict(registration_authorized=False,native_save_identity_verified=False,
           native_lineage_verified=False,write_authorized=False,game_writes=0)
SCHEMA='''
CREATE TABLE IF NOT EXISTS observed_node(sha TEXT PRIMARY KEY, word INTEGER NOT NULL, date INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS observed_edge(source TEXT NOT NULL REFERENCES observed_node(sha), destination TEXT NOT NULL REFERENCES observed_node(sha), run TEXT NOT NULL, seq INTEGER NOT NULL, PRIMARY KEY(source,destination,run,seq));
CREATE TABLE IF NOT EXISTS observed_conflict(sha TEXT PRIMARY KEY REFERENCES observed_node(sha));
CREATE TABLE IF NOT EXISTS observed_path(path_key TEXT NOT NULL, sha TEXT NOT NULL REFERENCES observed_node(sha), path TEXT NOT NULL, first_utc INTEGER NOT NULL, last_utc INTEGER NOT NULL, PRIMARY KEY(path_key,sha));
'''


def path_key(path):
    """Only absolute paths can be indexed; basename-only archival evidence cannot."""
    if not isinstance(path,str) or not path or '\x00' in path:return None
    if PureWindowsPath(path).is_absolute():
        # Do not silently interpret device paths or alternate data streams.
        if path.replace('/','\\').startswith(('\\\\?\\','\\\\.\\')):return None
        value=ntpath.normcase(ntpath.normpath(path))
        if ':' in ntpath.splitdrive(value)[1] or not value.endswith('.fm'):return None
        return 'win:'+value
    if PurePosixPath(path).is_absolute() and path.lower().endswith('.fm'):
        return 'posix:'+posixpath.normpath(path)
    return None


def observed_path(record):
    from eventos_guardado import observed_filename,name_hash
    from diagnostico_sesion import candidate
    c=candidate(record)
    event=observed_filename(record['events'],record['challenge'],record['captured_utc'],diagnostic_max_age=900)
    if not c or not event or not event[4]:return None
    matches=[p for p in record['gate']['inventory'].get(c['sha'],[]) if name_hash(p)==event[-1]]
    if len(matches)!=1:return None
    path=matches[0];key=path_key(path)
    return (key,c['sha'],path,record['captured_utc'],record['captured_utc']) if key else None


def path_summary(rows,nodes,components):
    """Lookup aliases by path, retain every observed SHA, never join by filename."""
    by_sha={sha:component for component in components for sha in component['files']}
    paths={}
    for key,sha,path,first,last in rows:
        component=by_sha[sha]
        paths.setdefault(key,[]).append(dict(sha=sha,path=path,first_utc=first,last_utc=last,
            word=nodes[sha][0],date=nodes[sha][1],career_candidate=component['career_candidate'],component_status=component['status']))
    out={}
    for key,versions in sorted(paths.items()):
        versions.sort(key=lambda v:(v['last_utc'],v['sha']),reverse=True)
        words={v['word'] for v in versions};careers={v['career_candidate'] for v in versions if v['career_candidate'] is not None}
        if len(words)>1 or len(careers)>1 or any(v['component_status']=='CONFLICT' for v in versions):status='PATH_CONFLICT_RECHECK_CONTENT'
        elif len(versions)>1:status='MULTIPLE_VERSIONS_RECHECK_CONTENT'
        else:status='OBSERVED_PATH_CANDIDATE_ONLY'
        out[key]=dict(status=status,versions=versions,**FLAGS)
    return out


def project(folder, records, registry):
    # Import here to avoid a circular import with the diagnostic recorder.
    from diagnostico_sesion import summarize, candidate, make_observation
    nodes={}; conflicts=set(); valid=[]; paths=[]
    for r in records:
        reconstructed=make_observation(r['gate'],r['menu'],r['events'],r['challenge'],r['challenge'],r['captured_utc'])
        if reconstructed is None or reconstructed!=r:continue
        c=candidate(r)
        if c is None:continue
        word=c.get('disk_identity_candidate')
        if type(word) is not int or not 0<word<2**32:continue
        sha=hex_valid(c['sha']);date=date_valid(r['gate']['date']);meta=(word,date)
        if sha in nodes and nodes[sha]!=meta:conflicts.add(sha)
        else:nodes[sha]=meta
        valid.append(r)
        path=observed_path(r)
        if path is not None:paths.append(path)
    edges=summarize(valid)['observed_transitions']
    path=Path(folder)/NAME
    with closing(sqlite3.connect(path,timeout=10)) as db:
        db.execute('PRAGMA foreign_keys=ON');db.executescript(SCHEMA)
        with db:
            db.execute('BEGIN IMMEDIATE')
            for sha,meta in nodes.items():
                db.execute('INSERT OR IGNORE INTO observed_node VALUES(?,?,?)',(sha,*meta))
                if db.execute('SELECT word,date FROM observed_node WHERE sha=?',(sha,)).fetchone()!=meta:conflicts.add(sha)
            for sha in conflicts:db.execute('INSERT OR IGNORE INTO observed_conflict VALUES(?)',(sha,))
            for e in edges:
                db.execute('INSERT OR IGNORE INTO observed_edge VALUES(?,?,?,?)',(e['source_sha'],e['destination_sha'],e['run'],e['save_seq']))
            for path in paths:
                db.execute('''INSERT INTO observed_path VALUES(?,?,?,?,?) ON CONFLICT(path_key,sha) DO UPDATE SET first_utc=min(first_utc,excluded.first_utc),last_utc=max(last_utc,excluded.last_utc)''',path)
            path_rows=list(db.execute('SELECT path_key,sha,path,first_utc,last_utc FROM observed_path'))
            stored={sha:(word,date) for sha,word,date in db.execute('SELECT * FROM observed_node')}
            links=list(db.execute('SELECT DISTINCT source,destination FROM observed_edge ORDER BY source,destination'))
            conflicts={x[0] for x in db.execute('SELECT sha FROM observed_conflict')}
        result=resolve(stored,links,conflicts,registry)
        result['path_index']=path_summary(path_rows,stored,result['components'])
        return result


def resolve(nodes, links, conflicts, registry):
    adj={sha:set() for sha in nodes};parents={sha:set() for sha in nodes};children={sha:set() for sha in nodes}
    for a,b in links:
        adj[a].add(b);adj[b].add(a);parents[b].add(a);children[a].add(b)
    # Read exact registered hashes only. No opaque-word lookup or production mutation.
    registered={}
    for sha in nodes:
        row=registry.execute('SELECT career,parent,date FROM checkpoint WHERE sha=?',(sha,)).fetchone()
        if row is not None:registered[sha]=tuple(row)
    remaining=set(nodes);components=[]
    while remaining:
        todo=[min(remaining)];members=set()
        while todo:
            sha=todo.pop()
            if sha in members:continue
            members.add(sha);todo.extend(adj[sha]-members)
        remaining-=members
        anchors={s:registered[s][0] for s in members if s in registered};issues=set()
        if members&conflicts:issues.add('CONTRADICTORY_NODE_METADATA')
        if len({nodes[s][0] for s in members})!=1:issues.add('CONTRADICTORY_WORDS')
        if len(set(anchors.values()))>1:issues.add('MULTIPLE_REGISTERED_CAREERS')
        if any(len(parents[s])>1 for s in members):issues.add('MULTIPLE_OBSERVED_PARENTS')
        if any(nodes[a][1]>nodes[b][1] for a in members for b in children[a]):issues.add('DATE_ROLLBACK')
        if any(registered[s][2]!=nodes[s][1] for s in anchors):issues.add('REGISTERED_DATE_MISMATCH')
        if any(parents[s] and registered[s][1] not in parents[s] for s in anchors):issues.add('REGISTERED_PARENT_MISMATCH')
        # Topological check: a cycle cannot represent save ancestry.
        indegree={s:len(parents[s]) for s in members};ready=[s for s in members if not indegree[s]];visited=0
        while ready:
            s=ready.pop();visited+=1
            for child in children[s]:
                indegree[child]-=1
                if indegree[child]==0:ready.append(child)
        if visited!=len(members):issues.add('OBSERVED_CYCLE')
        status='CONFLICT' if issues else 'EXACT_REGISTERED_ANCHOR_CANDIDATE' if anchors else 'UNANCHORED_OBSERVATIONS'
        components.append(dict(status=status,files=sorted(members),anchors=anchors,
            career_candidate=next(iter(anchors.values())) if anchors and not issues else None,
            parent_candidates={s:sorted(parents[s]) for s in sorted(members) if parents[s]},issues=sorted(issues),**FLAGS))
    return dict(schema=1,status='OBSERVED_REGISTRY_ONLY',nodes=len(nodes),edges=len(links),components=components,**FLAGS)
