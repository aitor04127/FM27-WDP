"""Activate/deactivate the opt-in observed identity recorder, never the PA writer."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import actualizar_menu_beta as upgrade
import instalar_menu_beta as installer
import preparar_menu_beta as stage

FLAG = 'automatic_observation.enabled'
TOKEN = b'WDP_OBSERVED_IDENTITY_V1'


def marker_path(game, root):
    plugin, _, _ = upgrade.paths(game)
    config = json.loads(installer.plain(plugin / 'menu_config.json').read_text(encoding='utf-8-sig'))
    saves = installer.plain(Path(config['saves']).absolute()).resolve()
    root = installer.plain(root.absolute()).resolve()
    for protected in (game.resolve(), saves):
        installer.require(not root.is_relative_to(protected) and not protected.is_relative_to(root), 'Carpeta observada solapada con FM o games')
    return installer.plain(root / FLAG)


def manage(game, root, action, closed):
    installer.require(action in ('enable', 'disable'), 'Accion desconocida')
    closed()
    with upgrade.exclusive_operation(game):
        flag = marker_path(game, root)
        if flag.exists():
            installer.require(flag.is_file() and flag.stat().st_size <= 128 and flag.read_bytes().strip() == TOKEN, 'Marcador desconocido; conservar')
        if action == 'enable':
            plugin, _, _ = upgrade.paths(game)
            _, receipt = upgrade.active_candidate(game)
            files = receipt['files']
            # All installed source files must be the current checkout, not a stale menu.
            for name, source in installer.expected_files().items():
                installer.require(files.get(name) == stage.sha(source), 'Menu instalado distinto del codigo actual: ' + name)
            installer.require('wdp1_candidate/native/readonly_manifest.json' in files, 'Falta preflight de solo lectura')
            event_flag = installer.plain(plugin / 'wdp_observar_guardados.flag')
            expected = 'DIAGNOSTIC_ONLY:' + stage.sha(plugin / upgrade.DLL)
            installer.require(event_flag.is_file() and event_flag.stat().st_size <= 256 and event_flag.read_text(encoding='utf-8').strip() == expected, 'Observador de eventos no activado para la DLL actual')
            closed()
            if not flag.exists():
                flag.parent.mkdir(parents=True, exist_ok=True)
                installer.plain(flag)
                with flag.open('xb') as f:
                    f.write(TOKEN); f.flush(); os.fsync(f.fileno())
        else:
            closed()
            flag.unlink(missing_ok=True)
        return dict(status='AUTOMATIC_OBSERVATION_ENABLED' if action == 'enable' else 'AUTOMATIC_OBSERVATION_DISABLED', marker=str(flag), write_authorized=False, registration_authorized=False, game_writes=0)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action', choices=('enable', 'disable'))
    p.add_argument('--game', type=Path, default=stage.DEFAULT)
    a = p.parse_args()
    installer.require(os.name == 'nt', 'Solo Windows')
    spec = importlib.util.spec_from_file_location('legacy', stage.ROOT / 'codigo/base_0949/instalar.py')
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    phrase = 'ACTIVAR OBSERVACION' if a.action == 'enable' else 'DESACTIVAR OBSERVACION'
    if input('Escribe ' + phrase + ': ').strip() != phrase:
        print('CANCELADO'); return 1
    root = Path(os.environ['LOCALAPPDATA']) / 'WDP' / 'identidad_observada'
    print(json.dumps(manage(installer.plain(a.game.absolute()), root, a.action, m.require_closed), indent=2))
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError) as e:
        print('BLOQUEADO:', e); raise SystemExit(1)
