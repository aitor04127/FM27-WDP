"""WDP selected male league policy; read-only discovery, no modality inference.
A selected country/sex row is not a verified division. Never authorize writes.
"""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import warnings

from alcance_resumen import read_summary, BUILD

POLICY = 'SELECTED_MALE_PLAYABLE_OR_VIEW_ONLY'


def selected_male_settings(rows):
    seen = set()
    result = []
    for r in rows:
        key = (r['nation_code'], r['sex'])
        if (type(key[0]) is not int or key[0] < 0 or key[1] not in ('MALE', 'FEMALE')
                or key in seen or not isinstance(r['division_label'], str)
                or not r['division_label'].strip()):
            raise ValueError('Configuracion de ligas incompatible')
        seen.add(key)
        if key[1] == 'MALE':
            result.append(dict(nation_code=key[0], division_label=r['division_label'],
                               sex='MALE', playable_mode='UNKNOWN', policy=POLICY))
    return result


def classify_group(team_ids, teams, selected_nations):
    """Team map uses save-local team IDs -> list of own club records.
    Country and gender are reader-derived candidates, not verified division depth.
    """
    if not team_ids or any(type(t) is not int or len(teams.get(t, ())) != 1 for t in team_ids):
        return 'HOLD_AMBIGUOUS_TEAM', None
    clubs = [teams[t][0] for t in team_ids]
    genders = {c['gender'] for c in clubs}
    nations = {c['nation'] for c in clubs}
    if genders == {'WOMEN'}:
        return 'EXCLUDED_FEMALE', None
    if genders != {'MEN'}:
        return 'HOLD_UNKNOWN_OR_MIXED_GENDER', None
    if len(nations) != 1 or None in nations:
        return 'HOLD_UNKNOWN_OR_MIXED_NATION', None
    nation = next(iter(nations))
    if nation not in selected_nations:
        return 'EXCLUDED_UNSELECTED_NATION', nation
    if any(c['slot'] != 0 for c in clubs):
        return 'HOLD_NON_PRIMARY_TEAM_SLOT', nation
    return 'CANDIDATE_DIVISION_UNVERIFIED', nation


def inventory(rows, teams, fixtures, tables):
    settings = selected_male_settings(rows)
    nations = {r['nation_code'] for r in settings}
    groups = collections.defaultdict(list)
    for f in fixtures:
        if type(f['comp']) is int and f['comp'] not in (65535, 4294967295) and type(f['season']) is int:
            groups[f['comp'], f['season']].append(f)
    table_sets = collections.defaultdict(list)
    for t in tables:
        table_sets[t['comp']].append(frozenset(t['teams']))
    result = []
    for (comp, season), fs in sorted(groups.items()):
        ids = {f[k] for f in fs for k in ('home', 'away')}
        status, nation = classify_group(ids, teams, nations)
        candidate = status == 'CANDIDATE_DIVISION_UNVERIFIED'
        if candidate and len(ids) < 4:
            status = 'HOLD_SMALL_GROUP'
        if candidate and not any(ids == ts for ts in table_sets[comp]):
            if status != 'HOLD_SMALL_GROUP':
                status = 'HOLD_TABLE_NOT_EXACT'
        clubs = sorted({teams[t][0]['name'] for t in ids if len(teams.get(t, ())) == 1})
        result.append(dict(competition=comp, season=season, nation_code=nation,
                           status=status, teams=len(ids), fixtures=len(fs),
                           played=sum(f['played'] is True for f in fs),
                           exact_table_membership=any(ids == ts for ts in table_sets[comp]),
                           club_examples=clubs[:6], division_verified=False,
                           season_closure_verified=False, write_authorized=False))
    return dict(policy=POLICY, selected_male_settings=settings,
                female_settings_excluded=sum(r['sex'] == 'FEMALE' for r in rows),
                counts=dict(collections.Counter(r['status'] for r in result)),
                groups=result, automatic_playable_detection=False,
                automatic_division_detection=False, native_save_identity_verified=False,
                season_closure_verified=False, write_authorized=False, game_writes=0)


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def extract(path):
    import fmsave
    path = Path(path)
    before = digest(path)
    rows = read_summary(path)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        with fmsave.open(path, strict=True) as s:
            if s.info.game != 'FM27' or s.info.build != BUILD:
                raise ValueError('Build incompatible')
            pairs = [(n.nation_id, n.database_id) for n in s.nations()]
            nation_map = dict(pairs)
            if len(nation_map) != len(pairs) or len(set(nation_map.values())) != len(pairs):
                raise ValueError('Mapa de paises ambiguo')
            if not {r['nation_code'] for r in rows} <= set(nation_map.values()):
                raise ValueError('Pais seleccionado sin correspondencia')
            teams = collections.defaultdict(list)
            for c in s.clubs():
                for t in c.teams:
                    if not t.is_affiliate:
                        teams[t.team_id].append(dict(nation=nation_map.get(c.nation_id),
                            gender=c.gender.label.name if c.gender else None, slot=t.slot, name=c.name))
            fixtures = [dict(comp=f.competition_id, season=f.season_start_year,
                             home=f.home_team_id, away=f.away_team_id, played=f.played) for f in s.fixtures()]
            tables = [dict(comp=t.competition_id, teams=[r.team_id for r in t.rows]) for t in s.league_tables()]
            report = inventory(rows, teams, fixtures, tables)
            report.update(checkpoint=before, build=s.info.build, date=str(s.info.game_date))
    if digest(path) != before:
        raise ValueError('Guardado modificado durante lectura')
    report['warnings'] = dict(collections.Counter(w.category.__name__ for w in caught))
    report['limitations'] = ['Club gender, team slots and nation joins are reader-derived, not verified by FM for every build.',
        'A candidate is not proof of division, selection depth, official closure or eligibility to write.',
        'No mode inference, no changes to PA or CA.']
    return report


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('save', type=Path)
    p.add_argument('out', type=Path)
    args = p.parse_args()
    data = extract(args.save)
    with args.out.open('x', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2, allow_nan=False)
