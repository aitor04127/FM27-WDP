"""Fast, read-only snapshot profile; equality is not proof of identity or ancestry."""
import argparse
import collections
import json
from pathlib import Path
from diagnosticar_carreras import capture
from diagnosticar_identidad_disco import FLAGS, sha_file, SAVE_BUILD
from alcance_resumen import parse_summary


def profiles_from_summary(raw):
    from fmsave._layouts import SaveSummaryLayout, find_layout
    from fmsave._version import read_length_prefixed_string, read_u32
    from fmsave._scan import decode_date
    parse_summary(raw)  # Reject unknown summary structure/build before parsing profiles.
    layout = find_layout(SaveSummaryLayout, 'save_game_summary', 31, SAVE_BUILD).layout
    _, pos = read_length_prefixed_string(raw, layout.structured_strings_offset, layout.max_setup_string_bytes)
    _, pos = read_length_prefixed_string(raw, pos, layout.max_version_bytes)
    count = read_u32(raw, pos)
    pos += 4
    for _ in range(count):
        _, pos = read_length_prefixed_string(raw, pos, layout.max_summary_name_bytes)
    if pos + layout.manager_header_bytes > len(raw):
        raise ValueError('Truncated manager header')
    count = raw[pos + layout.manager_count_offset]
    if not 1 <= count <= 64:
        raise ValueError('Unsupported manager count')
    pos += layout.manager_header_bytes
    clubs = []
    for _ in range(count):
        _, pos = read_length_prefixed_string(raw, pos, layout.max_summary_name_bytes)
        club, pos = read_length_prefixed_string(raw, pos, layout.max_summary_name_bytes)
        if pos + layout.club_uid_bytes > len(raw):
            raise ValueError('Truncated club reference')
        uid = int.from_bytes(raw[pos:pos+layout.club_uid_bytes], 'little')
        pos += layout.club_uid_bytes
        clubs.append(dict(name=club, uid=uid))
    clock = decode_date(raw, pos)
    if clock is None:
        raise ValueError('Unrecognized summary clock')
    return clubs, clock.isoformat()


def profile(path, population_by_sha):
    from fmsave._container import read_index, read_section
    path = Path(path)
    c = capture(path)
    clubs, date = profiles_from_summary(read_section(read_index(path), 'save_game_summary'))
    if sha_file(path)[0] != c['sha']:
        raise ValueError('File changed during read')
    if date != c['game_date']:
        raise ValueError('Summary clock differs from reported game date')
    return dict(file=c['file'], sha=c['sha'], date=date, clubs=clubs, settings=c['settings'],
                population=population_by_sha.get(c['sha']),
                playable_modes_verified=all(s['playable_mode'] != 'UNKNOWN' for s in c['settings']),
                word_candidate=c['words'].get('word_at_36'), **FLAGS)


def compare(a, b):
    # Exact snapshot comparison only. Date, club, leagues and population may evolve.
    def settings_key(p):
        return sorted((s['nation_code'],s['sex'],s['division_label'],tuple(s['raw_values']),s['playable_mode']) for s in p['settings'])
    def clubs_key(p):
        return sorted((x['uid'],x['name']) for x in p['clubs'])
    fields=dict(settings=settings_key(a)==settings_key(b),date=a['date']==b['date'],
                clubs=clubs_key(a)==clubs_key(b),population=None if a['population'] is None or b['population'] is None else a['population']==b['population'])
    if a['sha']==b['sha'] and False in fields.values():
        status='INCONSISTENT_SAME_DIGEST'
    elif a['sha']==b['sha']:
        status='EXACT_FILE_BYTES'
    elif all(v is True for v in fields.values()):
        status='INDISTINGUISHABLE_OBSERVED_PROFILE'
    elif False in fields.values():
        status='DIFFERENT_OBSERVED_PROFILE'
    else:
        status='INCOMPLETE_OBSERVED_PROFILE'
    return dict(a=a['file'],b=b['file'],status=status,fields=fields,
                modes_verified=a['playable_modes_verified'] and b['playable_modes_verified'],
                registration_authorized=False,**FLAGS)


def population_evidence(paths):
    counts={}
    for path in paths:
        data=json.loads(Path(path).read_text(encoding='utf-8'))
        for row in [data['copy'],*data['comparisons']]:
            sha=row['sha']; count=row['rows']
            if type(count) is not int or count <= 0 or row.get('undecoded',0):
                continue
            if sha in counts and counts[sha]!=count:
                raise ValueError('Conflicting counts for same digest')
            counts[sha]=count
    return counts


def main():
    import itertools
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path);parser.add_argument('saves',type=Path,nargs='+')
    parser.add_argument('--population-report',type=Path,action='append',default=[])
    a=parser.parse_args()
    if a.output.exists() or a.output.suffix.lower()!='.json':parser.error('Use a new JSON output')
    counts=population_evidence(a.population_report)
    profiles=[profile(p,counts) for p in a.saves]
    pairs=[compare(x,y) for x,y in itertools.combinations(profiles,2)]
    report=dict(profiles=profiles,pairs=pairs,counts=dict(collections.Counter(p['status'] for p in pairs)),registration_authorized=False,**FLAGS)
    with a.output.open('x',encoding='utf-8') as out:json.dump(report,out,ensure_ascii=False,indent=2)
    print(report['counts'])

if __name__=='__main__':main()
