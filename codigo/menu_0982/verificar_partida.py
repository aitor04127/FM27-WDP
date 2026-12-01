"""Read-only active population check for the 21 June 2027 Girona test.
This does not identify a save file or authorize any writes.
"""
import collections
import datetime as dt
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
BUILD = 'size of image 0x1849a000, link timestamp 0x6aff57a2'
FIELDS = ('uid','name','fullName','dateOfBirth','age','clubUid','nationUid','positions','contractExpires')

def identity(p):
    return [p[k] for k in FIELDS]

def identity_digest(p):
    return hashlib.sha256(json.dumps(identity(p), ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest()

def assess(snapshot, reference):
    report = {'schema':1, 'scope':'read_only_population_state_not_save_file_identity', 'write_authorized':False,
              'expected_date':reference['game_date'], 'observed_date':snapshot.get('game_date'),
              'expected_build':reference['build'], 'observed_build':snapshot.get('build'),
              'saves_loaded':snapshot.get('saves_loaded'), 'status':'NO_MATCH'}
    if snapshot.get('schema') != 1 or snapshot.get('build') != reference['build'] or snapshot.get('game_date') != reference['game_date'] or type(snapshot.get('saves_loaded')) is not int:
        report['reason']='Snapshot schema, build, date or load counter mismatch'; return report
    expected={r[0]:r[1:] for r in reference['rows']}
    if len(expected)!=62904 or len(reference['rows'])!=62904:
        raise ValueError('Invalid reference population')
    rows=snapshot['players']; counts=collections.Counter(); examples=[]; seen=set()
    for p in rows:
        uid=p['uid']
        if type(uid) is not int or uid in seen:
            counts['invalid_or_duplicate_uid']+=1; continue
        seen.add(uid)
        r=expected.get(uid)
        if r is None:
            counts['unexpected_uid']+=1; continue
        signature,ca,pa,nca,npa=r
        if identity_digest(p)!=signature:
            counts['identity_or_context_mismatch']+=1
            if len(examples)<15: examples.append({'uid':uid,'reason':'identity or context'})
        pair=(p['currentAbility'],p['potentialAbility']); original=(ca,pa); modified=(nca,npa)
        if pair==original==modified: counts['unchanged_match']+=1
        elif pair==original: counts['original_only_match']+=1
        elif pair==modified: counts['modified_only_match']+=1
        else:
            counts['ability_mismatch']+=1
            if len(examples)<15: examples.append({'uid':uid,'observed':pair,'original':original,'modified':modified})
    counts['missing_uid']=len(expected.keys()-seen)
    report.update({'expected_players':len(expected),'observed_players':len(rows),'counts':dict(counts),'examples':examples})
    clean=not any(counts[k] for k in ('invalid_or_duplicate_uid','unexpected_uid','missing_uid','identity_or_context_mismatch','ability_mismatch')) and len(rows)==len(expected)
    if clean and counts['unchanged_match']==54708:
        if counts['modified_only_match']==8196 and counts['original_only_match']==0: report['status']='MATCH_MODIFIED_TEST_STATE'
        elif counts['original_only_match']==8196 and counts['modified_only_match']==0: report['status']='MATCH_ORIGINAL_TEST_STATE'
    report['save_file_identity_verified']=False
    return report

def main():
    stamp=dt.datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    out=ROOT/('estado_partida_'+stamp+'.txt')
    report={'scope':'read_only','write_authorized':False,'status':'ERROR'}
    try:
        reference=json.loads((ROOT/'referencia_girona.json').read_text(encoding='utf-8'))
        default=ROOT/'target_batch_v086'/'release'/'fmlibre-probe.exe'
        exe=default
        if not exe.is_file():
            value=input('Ruta completa de fmlibre-probe.exe de v0.8.6: ').strip().strip('"')
            exe=Path(value)
        if not exe.is_file() or exe.name.lower()!='fmlibre-probe.exe': raise ValueError('Ejecutable no encontrado')
        print('Solo lectura. No avances ni cambies de partida durante la comprobacion.',flush=True)
        with tempfile.TemporaryDirectory(prefix='wdp0917_') as tmp:
            snapshot=Path(tmp)/'snapshot.json'
            run=subprocess.run([str(exe.resolve()),'dynamic-potential','--out',str(snapshot)],capture_output=True,encoding='utf-8',errors='replace',timeout=300)
            if run.returncode!=0 or not snapshot.is_file(): raise RuntimeError('Diagnostico fallido: '+run.stdout[-2000:]+run.stderr[-2000:])
            report=assess(json.loads(snapshot.read_text(encoding='utf-8')),reference)
            report['probe_stdout']=run.stdout.strip()[-1000:]
    except Exception as exc:
        report['error']=str(exc)
    out.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2)); print('\nEnvia el archivo:',out)
    return 0 if report['status'].startswith('MATCH_') else 1

if __name__=='__main__': sys.exit(main())
