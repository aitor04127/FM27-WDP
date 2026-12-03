"""Independent, opt-in disk evidence of a completed named SAVE.

This never selects the currently loaded file, creates an observed graph edge,
registers a career or authorizes writes. A later SAVE cannot erase a receipt
captured before it. If the cursor changes during hashing, do not issue a receipt.
"""
import json
import hashlib
from pathlib import Path
from threading import Event, Thread
from automatizacion import atomic_json
from eventos_guardado import observed_filename, read_event_rows, latest_run, name_hash, same_observer_cursor
from menu_core import challenge_valid, session
from registro import sha_file, hex_valid
from identidad_carrera import FLAGS
from diagnostico_sesion import encoded

DIRECTORY = 'save_event_disk_evidence'
SCOPE = 'early_named_save_disk_evidence_only'


def same_context(first, last, now):
    return (challenge_valid(last, now) and session(first) == session(last)
            and same_observer_cursor(first, last))


def capture_once(folder, saves, trace, read_ch, clock, enabled, expected_pid, *, hasher=sha_file):
    """Return a receipt only while the exact completed SAVE is still current.

    No full inventory decode, game memory read or SQLite operation here. Only
    one unambiguous local basename and its stable bytes are read.
    """
    if not enabled(): return None
    root = Path(folder).resolve()
    target_dir = root / DIRECTORY
    if target_dir.resolve().parent != root: return None
    first = read_ch(); t = clock()
    if not challenge_valid(first, t) or first['pid'] != expected_pid: return None
    rows = read_event_rows(trace)
    last = read_ch()
    if not same_context(first, last, clock()): return None
    event = observed_filename(rows, last, clock())
    if event is None: return None
    g, _, op, when, correlated, cursor, structural, wanted = event
    if not correlated or op['operation'] != 'SAVE': return None
    path = target_dir / (f"{g[0]['run']}_{cursor[1]}.json")
    if path.exists(): return None  # never refresh a historical receipt
    matches = [p for p in Path(saves).iterdir()
               if p.suffix.lower() == '.fm' and name_hash(p.name) == wanted]
    if len(matches) != 1 or not matches[0].is_file() or matches[0].is_symlink(): return None
    save = matches[0]
    digest, stat = hasher(save)
    hex_valid(digest)
    # Recheck the raw log as well as the heartbeat; the latter can lag a SAVE.
    after_rows = latest_run(read_event_rows(trace))
    after = read_ch(); captured = clock()
    if (not enabled() or not same_context(first, after, captured)
            or after_rows != g or not 0 <= captured - when <= 180): return None
    end_stat = save.stat()
    if (stat.st_size, stat.st_mtime_ns, stat.st_ino) != (end_stat.st_size, end_stat.st_mtime_ns, end_stat.st_ino): return None
    if len([p for p in Path(saves).iterdir() if p.suffix.lower() == '.fm' and name_hash(p.name) == wanted]) != 1: return None
    receipt = dict(schema=1, scope=SCOPE, status='NAMED_SAVE_DISK_BYTES_OBSERVED_ONLY',
                   run=g[0]['run'], pid=first['pid'], loads=first['loads'], nonce=first['nonce'],
                   request_seq=op['request_seq'], completion_seqs=op['completion_seqs'],
                   observer_cursor=dict(run=cursor[0], seq=cursor[1]),
                   completion_utc_ms=op['completion_utc_ms'], captured_utc=captured,
                   name_hash=wanted, sha=digest, size=stat.st_size,
                   structural_name=bool(structural),
                   event_prefix_sha=hashlib.sha256(encoded(g)).hexdigest(),
                   challenge=after, **FLAGS)
    # The folder is diagnostic-only; the existing graph never consumes these files.
    if not enabled() or path.exists(): return None
    atomic_json(path, receipt)
    return receipt


def target_receipts(folder, sha, filename):
    """Locate historical disk evidence. Not an authenticated capture receipt."""
    hex_valid(sha); wanted = name_hash(filename)
    root = Path(folder).resolve(); directory = root / DIRECTORY
    if directory.resolve().parent != root or not directory.is_dir(): return []
    result = []
    for path in sorted(directory.glob('*.json')):
        try:
            if path.is_symlink() or path.stat().st_size > 8192: continue
            r = json.loads(path.read_text(encoding='utf-8'))
            if (r.get('schema') == 1 and r.get('scope') == SCOPE
                    and r.get('status') == 'NAMED_SAVE_DISK_BYTES_OBSERVED_ONLY'
                    and r.get('sha') == sha and r.get('name_hash') == wanted
                    and all(type(r.get(k)) is type(v) and r[k] == v for k, v in FLAGS.items())):
                result.append(r)
        except (OSError, ValueError, TypeError, AttributeError): continue
    return result


class FastSaveCapture:
    """Poll separately from the slow full-population analysis, while opted in."""
    def __init__(self, folder, saves, trace, read_ch, clock, enabled, expected_pid):
        self.args = (folder, saves, trace, read_ch, clock)
        self.enabled = enabled; self.pid = expected_pid
        self.stop = Event(); self.thread = None

    def _enabled(self): return not self.stop.is_set() and self.enabled()

    def _run(self):
        while not self.stop.is_set():
            try:
                capture_once(*self.args, self._enabled, self.pid)
            except (OSError, ValueError, TypeError, KeyError, AttributeError):
                pass  # incomplete/changed evidence remains unrecorded; retry only while current
            self.stop.wait(.5)

    def __enter__(self):
        self.thread = Thread(target=self._run, name='WDP-early-save-evidence', daemon=True)
        self.thread.start(); return self

    def __exit__(self, *exc):
        self.stop.set(); self.thread.join(timeout=2)
