# Previsualización anual deportiva genérica (03/12/2026)

## Objetivo y límites

Base remota declarada `ae17b16`. Windows confirma el resultado experimental de Girona 2028 por SHA exacto y bloqueo de repetición si misma carrera. No se repite el ensayo nativo ni se altera la política de producción. Se conservan las fórmulas del motor oficial, filtros de participación, retenciones, CA, PA y comparables; se reutilizan `beta_deportiva.build_report`, `capturar_beta_deportiva.from_saves`, `fecha_anual.candidate_calendar`, `registro.ancestors` y `estado_ciclo_copia`.

La nueva CLI `previsualizar_ciclo_deportivo.py` une selección explícita de dos guardados registrados, calendario e historial experimental con el motor oficial de liga/copa/continental. Es una previsualización offline, no un escritor, ni una reserva anual, ni un servicio residente. La pertenencia y ascendencia provienen del registro local declarado; no son identidad nativa demostrada. El resultado histórico no habilita evaluaciones de producción. No se importa el escritor ni se conecta con FM.

## Condiciones

- SHA real de cada archivo y cadena registrada, con el inicio como antecesor del final; no elige padres a partir del nombre o la población.
- Ventana de 365–366 días que cruza la fecha anual correspondiente, sin comenzar antes de la fecha anual previa. Se conservan las restricciones de la lectura oficial.
- Historial experimental existente y legible. Si no está disponible, se bloquea, no se presupone que está vacío. Cualquier reserva pendiente, ciclo ya verificado para ese año u otra rama compatible con ciclo anterior bloquea. Para un ciclo futuro con resultado anterior, reutiliza la comprobación de vínculo explícito de copia existente y exige que el inicio sea el resultado o un descendiente suyo.
- Revalidación de hashes de ambos archivos y consulta del mismo calendario/registro antes de publicar la previsualización. Los SQLite se abren `mode=ro`/`query_only`; la salida es un JSON nuevo. No crea ni migra tablas de producción. No acredita historial aplicado de producción.
- Las referencias de división siguen siendo locales al guardado. `--divisiones` permite selección supervisada; sin selección se muestran referencias candidatas, no se calculan PA. `--automaticas` propone alcance estructural conservador en países masculinos seleccionados: ventana válida, una fase de liga a doble vuelta por temporada y una tabla exacta en la temporada más reciente. Revalida el recuento y la correspondencia club/equipo de los encuentros, retiene clubes no estables y descarta todas las referencias que se solapen en clubes seleccionados. Se indexan encuentros de las referencias candidatas una sola vez. No acredita nivel seleccionado, modalidad jugable/visible, ligas complejas ni cobertura anual de todos los jugadores. No confundir con detección universal de divisiones.

## Uso futuro, solo con dos guardados registrados y un ciclo aún no evaluado

```powershell
$env:PYTHONPATH = "$PWD\dependencias\fmsave_01410"
python -B previsualizar_ciclo_deportivo.py --registry "RUTA\carreras.sqlite3" --copy-ledger "RUTA\registered_copy_cycles.sqlite3" --settings "RUTA\fecha_anual.json" --baseline "RUTA\inicio.fm" --checkpoint "RUTA\final.fm" --automaticas --output "previa_nueva.json"
```

También admite `--divisiones N M` en lugar de `--automaticas`. No usar para repetir Girona 2028. El informe indica `ANNUAL_OFFICIAL_PREVIEW_ONLY` cuando se calcula una previa; `WAITING_DIVISION_SCOPE` si faltan referencias válidas. Las demás salidas bloqueadas explican el motivo. El calendario es el existente, sin exigir que coincida con el final deportivo de todas las ligas. Los avisos y retenciones del motor se conservan. Si no hay pareja admisible, no se invoca el cálculo deportivo.

## Evidencia y validación

- Captura Windows transcrita en `evidencia/ciclo_deportivo_generico_20261203/CICLO_WINDOWS.md`.
- 14 pruebas nuevas, 61 pruebas deportivas/calendario y 67 menú/pipeline = 128 pruebas específicas superadas en Linux Python 3.13.5. No se ha ejecutado una regresión general ni Rust. Las pruebas nuevas pasan con registros temporales, lectores simulados y datos históricos archivados; no constituyen una lectura nueva de .fm ni una nueva modificación de PA.
- El calendario histórico Girona propone referencias 7, 22, 51, 124 por estructura y tabla, sin afirmar que sean todas las ligas activas. La referencia austríaca 293 queda retenida por formato complejo; sigue disponible el modo supervisado anterior. La reproducción del motor oficial con la selección supervisada archivada conserva 230 evaluados, 13 subidas, 217 sin cambio y cero descensos; no se ejecuta el escritor.
- Próximo: validar en Windows la batería offline; después probar una pareja anual de otra carrera ya existente, si hay una registrada con las condiciones anteriores. Si no existe, avanzar offline en cobertura estadística, modalidades y ventanas de ligas complejas antes de solicitar nuevas partidas. Pendientes: evaluación de pareja nueva real, optimización medida, captura residente SAVE, identidad/ascendencia nativa, registro aplicado, automatización e instalador. Los 22 objetivos y los estados 13/8/1 permanecen sin cambio.

## Corrección de reproducción multiplataforma

Windows informa un fallo en igualdad exacta de `test_real_divisions_replay` (60/61). Se simula una perturbación de un ULP de `math.exp` sobre los datos históricos y se reproduce una diferencia de residual sin alterar decisiones. El test compara todos los tipos, claves, longitudes, orden y valores exactamente, salvo `preview.rows[i].residual`, que debe ser float finito y coincidir con tolerancia absoluta 1e-12 (sin tolerancia relativa). Se prueba el rechazo de diferencias materiales, NaN, infinito, tipos y cambios de PA/CA/permisos. Fixtures y motor intactos. 63 raíz + 67 menú PASS en Linux 3.13.5. No se conoce aún la discrepancia completa Windows; si persiste, se informa la ruta exacta del primer campo discrepante. No nueva regresión general ni Rust, ni prueba real nueva.
