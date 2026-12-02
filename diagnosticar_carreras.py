"""Read-only multi-save identity evidence. Unknown words never authorize writes or enrollment."""
import argparse
import collections
import datetime as dt
import itertools
import json
from pathlib import Path
import warnings
from diagnosticar_identidad_disco import opaque_words, FLAGS, SAVE_BUILD, sha_file
from alcance_resumen import read_summary


def capture(path):
    from fmsave._container import read_index, read_section
    from fmsave._version import read_save_info
    path = Path(path)
    before, _ = sha_file(path)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        index = read_index(path)
        info = read_save_info(index)
        if info.game != 'FM27' or info.build != SAVE_BUILD or info.game_date is None:
            raise ValueError('Build o fecha incompatible')
        words = opaque_words(read_section(index, 'game_info'), info.build)
        settings = read_summary(path)
    if sha_file(path)[0] != before:
        raise ValueError('Guardado modificado durante lectura')
    return dict(file=path.name, sha=before, game_date=info.game_date.isoformat(),
                build=info.build, words=words, settings=settings,
                warnings=dict(collections.Counter(w.category.__name__ for w in caught)))


def compare(a, b):
    """Classify observations, not the ancestry of a save tree."""
    da, db = (dt.date.fromisoformat(x['game_date']) for x in (a, b))
    wa, wb = (x['words'] for x in (a, b))
    result = dict(a=a['file'], b=b['file'], sha_a=a['sha'], sha_b=b['sha'],
                  date_delta_days=(db-da).days, same_settings=a['settings']==b['settings'],
                  registration_authorized=False, **FLAGS)
    if a['build'] != SAVE_BUILD or b['build'] != SAVE_BUILD or any(
            w.get('status') != 'OPAQUE_WORDS_OBSERVED' or any(type(w.get(k)) is not int or not 0 <= w[k] < 2**32 for k in ('word_at_36', 'word_at_46'))
            for w in (wa, wb)):
        return dict(result, status='UNSUPPORTED_IDENTITY_LAYOUT')
    if a['sha'] == b['sha']:
        if da != db or wa != wb or not result['same_settings']:
            return dict(result, status='INCONSISTENT_SAME_DIGEST')
        return dict(result, status='EXACT_FILE_BYTES')
    if wa['word_at_36'] != wb['word_at_36']:
        return dict(result, status='CANDIDATE_WORD_DIFFERS')
    if wa['word_at_36'] == 0:
        return dict(result, status='ZERO_WORD_NOT_EVIDENCE')
    return dict(result, status='SAME_CANDIDATE_WORD_NOT_LINEAGE',
                word_at_36=wa['word_at_36'], word_at_46_delta=wb['word_at_46']-wa['word_at_46'])


def summarize(captures):
    if len(captures) < 2:
        raise ValueError('Se requieren al menos dos guardados')
    pairs = [compare(a, b) for a,b in itertools.combinations(captures, 2)]
    return dict(status='READ_ONLY_CANDIDATES', captures=captures, pairs=pairs,
                counts=dict(collections.Counter(p['status'] for p in pairs)),
                registration_authorized=False, **FLAGS)


def inspect(paths):
    paths = [Path(p) for p in paths]
    captures = [capture(p) for p in paths]
    if any(sha_file(p)[0] != c['sha'] for p,c in zip(paths,captures)):
        raise ValueError('Guardado modificado entre capturas')
    return summarize(captures)


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('saves', type=Path, nargs='+')
    args=parser.parse_args()
    if args.output.suffix.lower() != '.json' or args.output.exists():
        parser.error('El informe debe ser un JSON nuevo')
    report=inspect(args.saves)
    with args.output.open('x',encoding='utf-8') as f:
        json.dump(report,f,ensure_ascii=False,indent=2,allow_nan=False)
    print(report['status'],report['counts'])
