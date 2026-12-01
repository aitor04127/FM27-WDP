"""Controlled read-only comparison for discovery of native league-mode fields.

This is evidence gathering, never a playable-mode decoder or a write gate.
A/B: independent fresh careers, identical setup; C: identical except one
male country's playable vs view-only mode. No Continue in any career.
"""
import argparse
import hashlib
import json
from pathlib import Path

MAX_SECTION = 8 * 1024**2
MAX_TOTAL = 96 * 1024**2
MAX_EXAMPLES = 32
BUILD = "27.1.1+2511875"
FLAGS = dict(automatic_playable_detection=False,
             native_save_identity_verified=False, season_closure_verified=False,
             write_authorized=False, game_writes=0)


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024**2), b""):
            digest.update(chunk)
    return digest.hexdigest()


def row_map(rows):
    result = {}
    for r in rows:
        key = (r["nation_code"], r["sex"])
        if key in result or r["playable_mode"] != "UNKNOWN":
            raise ValueError("Resumen duplicado o con modalidad no demostrada")
        result[key] = r
    return result


def compare_rows(a, b, c, nation):
    maps = [row_map(rows) for rows in (a, b, c)]
    if not maps[0] or maps[0].keys() != maps[1].keys() or maps[0].keys() != maps[2].keys():
        raise ValueError("Los tres guardados deben seleccionar los mismos paises y sexos")
    target = (nation, "MALE")
    if target not in maps[0]:
        raise ValueError("Pais masculino objetivo ausente")
    changes = []
    for key in sorted(maps[0]):
        x, y, z = (m[key] for m in maps)
        if len({r["division_label"] for r in (x, y, z)}) != 1:
            raise ValueError("La profundidad/etiqueta de las divisiones ha cambiado")
        if x["raw_values"] != y["raw_values"]:
            raise ValueError("Los controles no tienen el mismo resumen de configuracion")
        if key != target and x["raw_values"] != z["raw_values"]:
            raise ValueError("El resumen cambia tambien fuera del pais objetivo")
        if x["raw_values"] != z["raw_values"]:
            changes.append(dict(nation_code=key[0], sex=key[1],
                                control=x["raw_values"], variant=z["raw_values"]))
    return dict(target_nation=nation, selected_rows=len(maps[0]),
                target_row_changed=bool(changes), changes=changes,
                playable_mode="UNKNOWN")


def classify(a, b, c):
    if any(v is None for v in (a, b, c)):
        return "SECTION_MISSING"
    if a == b == c:
        return "IDENTICAL"
    if a == b:
        return "CONTROL_STABLE_VARIANT_CHANGED"
    if c == a or c == b:
        return "CONTROL_VARIES_VARIANT_MATCHES_ONE"
    return "CONTROL_AND_VARIANT_VARY"


def byte_candidates(a, b, c):
    """Same-length byte positions are only candidates, never a semantic field."""
    if len(a) != len(b) or len(a) != len(c):
        return dict(status="LENGTH_DIFFERS_NO_ALIGNMENT", stable_changed=None,
                    control_changed=None, offsets=[])
    count = noise = 0
    examples = []
    for offset, (x, y, z) in enumerate(zip(a, b, c)):
        if x != y:
            noise += 1
        elif x != z:
            count += 1
            if len(examples) < MAX_EXAMPLES:
                examples.append(offset)
    return dict(status="SAME_LENGTH_OFFSETS_ONLY", stable_changed=count,
                control_changed=noise, offsets=examples,
                offsets_truncated=count > len(examples))


def read_metadata(path):
    # Use the same library as Work. No decoding of players or match statistics.
    import fmsave
    from fmsave._container import read_index
    from fmsave._version import read_save_info
    from alcance_resumen import read_summary
    import warnings
    from collections import Counter

    before = sha(path)
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always")
        index = read_index(path)
        info = read_save_info(index)
        rows = read_summary(path)
    if info.game != "FM27" or info.build != BUILD or info.game_date is None:
        raise ValueError("Build o fecha incompatible con el lector de Work")
    return dict(path=path, sha=before, index=index, rows=rows,
                context=(info.game, info.build, info.db_version,
                         info.game_date.isoformat(), info.time_slot),
                reader=fmsave.__version__, warnings=dict(Counter(
                    w.category.__name__ for w in captured)))


def compressed_hash(index, entry):
    digest = hashlib.sha256()
    remaining = entry.compressed_size
    with index.path.open("rb") as f:
        f.seek(entry.frame_offset)
        while remaining:
            chunk = f.read(min(remaining, 1024**2))
            if not chunk:
                raise ValueError("Seccion truncada")
            digest.update(chunk)
            remaining -= len(chunk)
    return digest.hexdigest()


def compare_sections(captures):
    from fmsave._container import read_section

    indexes = [x["index"] for x in captures]
    names = set().union(*(set(i.sections) for i in indexes))
    # Summary and settings-like sections first; this is prioritization, not proof.
    def priority(name):
        return (0 if name == "save_game_summary" else
                1 if any(s in name.lower() for s in
                         ("league", "nation", "setup", "setting", "game_info", "competition"))
                else 2, name)
    remaining = MAX_TOTAL
    result = []
    for name in sorted(names, key=priority):
        entries = [i.sections.get(name) for i in indexes]
        sizes = [e.decompressed_size if e is not None else None for e in entries]
        digests = [compressed_hash(i, e) if e is not None else None
                   for i, e in zip(indexes, entries)]
        row = dict(section=name, decompressed_sizes=sizes,
                   compressed_sha256=digests, compressed_class=classify(*digests),
                   decompressed_status="NOT_READ")
        if all(e is not None for e in entries) and max(sizes) <= MAX_SECTION and sum(sizes) <= remaining:
            data = [read_section(i, name) for i in indexes]
            if [len(d) for d in data] != sizes:
                raise ValueError("Longitud de seccion incompatible")
            remaining -= sum(sizes)
            hashes = [hashlib.sha256(d).hexdigest() for d in data]
            row.update(decompressed_status="READ", decompressed_sha256=hashes,
                       decompressed_class=classify(*hashes))
            if len(set(hashes)) != 1:
                row["byte_candidates"] = byte_candidates(*data)
        result.append(row)
    return result


def compare(paths, nation):
    captures = [read_metadata(Path(p)) for p in paths]
    if len(captures) != 3 or len({c["sha"] for c in captures}) != 3:
        raise ValueError("Se requieren tres guardados distintos, no copias renombradas")
    if len({c["context"] for c in captures}) != 1:
        raise ValueError("Fecha, hora, base de datos o build distintos")
    summary = compare_rows(*(c["rows"] for c in captures), nation)
    sections = compare_sections(captures)
    if any(sha(c["path"]) != c["sha"] for c in captures):
        raise ValueError("Un guardado cambio durante la lectura")
    return dict(schema=1, tool="WDP controlled league mode comparison",
                status="CANDIDATES_ONLY", context=captures[0]["context"],
                captures=[dict(role=role, sha=c["sha"], reader=c["reader"],
                               warnings=c["warnings"])
                          for role, c in zip(("control_a", "control_b", "variant"), captures)],
                summary=summary, sections=sections,
                limitations=["La configuracion A/B/C es una declaracion del operador.",
                             "Las diferencias tambien pueden depender de la semilla y otros datos.",
                             "No se deduce jugabilidad de un offset ni de una huella.",
                             "Las secciones grandes se comparan solo por datos comprimidos.",
                             "No autoriza escrituras."], **FLAGS)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("control_a", type=Path)
    parser.add_argument("control_b", type=Path)
    parser.add_argument("variant", type=Path)
    parser.add_argument("nation", type=int, help="Codigo del pais masculino objetivo")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    paths = (args.control_a, args.control_b, args.variant)
    if args.output.suffix.lower() != ".json" or args.output.exists():
        parser.error("El informe debe ser un JSON nuevo")
    if args.output.resolve() in [p.resolve() for p in paths]:
        parser.error("La salida no puede ser un guardado")
    report = compare(paths, args.nation)
    with args.output.open("x", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2, allow_nan=False)
    print("CANDIDATES_ONLY — sin escrituras. Informe:", args.output)


if __name__ == "__main__":
    main()
