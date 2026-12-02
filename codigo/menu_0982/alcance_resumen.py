"""Read the league list in the supported FM27 summary without inferring playable mode."""
import struct

HEADER = b"\x03\x01tad.\x1f\x00"
BUILD = "27.1.1+2511875"


def parse_summary(data):
    if not data.startswith(HEADER):
        raise ValueError("Formato de resumen desconocido")
    pos = len(HEADER)

    def number():
        nonlocal pos
        if pos + 4 > len(data):
            raise ValueError("Resumen truncado")
        value = struct.unpack_from("<I", data, pos)[0]
        pos += 4
        return value

    def string():
        nonlocal pos
        size = number()
        if not size or pos + size > len(data):
            raise ValueError("Longitud de texto incorrecta")
        value = data[pos:pos + size].decode("utf-8")
        pos += size
        return value

    fields = string().split(",")
    if string() != BUILD:
        raise ValueError("Build de resumen desconocida")
    count = number()
    if not count or len(fields) != 4 * count:
        raise ValueError("Numero de divisiones incompatible")
    rows = []
    seen = set()
    for i in range(0, len(fields), 4):
        nation, sex, first, second = fields[i:i + 4]
        if sex not in ("MALE", "FEMALE") or not all(
            field.isascii() and field.isdecimal() for field in (nation, first, second)
        ):
            raise ValueError("Fila de configuracion desconocida")
        key = (int(nation), sex)
        if key in seen:
            raise ValueError("Configuracion duplicada")
        seen.add(key)
        rows.append(dict(nation_code=key[0], sex=sex, division_label=string(),
                         raw_values=[int(first), int(second)], playable_mode="UNKNOWN"))
    return rows


def read_summary(path):
    from fmsave._errors import FmsaveError
    from fmsave._container import read_index, read_section

    try:
        index = read_index(path)
        section = index.sections.get("save_game_summary")
        if section is None or section.decompressed_size > 1_048_576:
            raise ValueError("Resumen ausente o demasiado grande")
        return parse_summary(read_section(index, "save_game_summary"))
    except FmsaveError as exc:
        raise ValueError(str(exc)) from exc
