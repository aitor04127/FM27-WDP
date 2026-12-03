# Calendario anual condicionado a identidad candidata (03/12/2026)

Base remota declarada y visible en captura `523cd50`; árbol local reconstruido a partir del parche anterior y comprobado por inventario. Captura residente parcial Girona superada. El calendario ya existía en `fecha_anual.schedule`; se reutiliza sin cambiar sus reglas. Esta fase no modifica `assess_date`, el planificador, el escritor, las reglas deportivas ni el registro anual experimental o de producción.

## Puente de solo lectura

`candidate_calendar` obtiene la raíz única de una carrera candidata del registro existente y contrasta todas sus cadenas registradas (mismo career/build, raíz, fechas no decrecientes). Si el SHA ya está registrado, debe coincidir su carrera y fecha. Calcula la fecha anual con la configuración existente (`fecha_anual.json`, por defecto 20/06). No decide que el archivo candidato desciende de esa raíz. No elige padre, no reserva ciclo, no comprueba el historial de aplicación, no habilita producción. `CONDITIONAL_CALENDAR_ONLY` y `calendar_if_same_career` son distintos del estado operativo `DATE_REACHED_READ_ONLY`; una fecha alcanzada no acredita que el ciclo deba aplicarse de nuevo. Los permisos permanecen falsos.

`calendar_from_advice` exige candidato de carrera, candidato concreto de archivo corroborado por nombre y población, fecha concordante y flags falsos, sin padre/checkpoint seleccionado. CLI y menú fuente publican la proyección anidada como `candidate_calendar`. La publicación residente sigue ligada al cursor y sesión mediante el asesor. No se modifica la rama que habilita las previsualizaciones conocidas. El menú instalado aún no incorpora este cambio.

## Validación offline sin repetir cargas

`auditar_calendario_candidato.py --registry RUTA/carreras.sqlite3 --observations RUTA/wdp_identidad_parcial.sqlite3 --settings RUTA/fecha_anual.json --output INFORME_NUEVO.json` abre ambas bases en modo SQLite `ro` y `query_only`, contrasta digest canónico, perfil, cobertura y flags del recibo histórico, y devuelve el calendario condicional. No exige que FM esté abierto, ni lee el escritor. El digest detecta corrupción accidental, no autentica datos manipulados; el resultado es histórico (`live_state_verified:false`). El Girona ya tiene ciclo experimental 2028 cerrado, no repetirlo. Con raíz 21/06/2027 y fecha observada 21/06/2028, si se mantiene el día por defecto, se espera ciclo candidato 2028, fecha 20/06/2028, próxima 20/06/2029; no es una nueva autorización.

## Optimización acotada

`lectura_guardado.context_metadata` reutiliza un único índice para cabecera, `game_info` y `save_game_summary`, conserva el SHA antes y después de ambas secciones, comprueba fecha/build y límite de tamaño. Antes abría dos índices y calculaba tres SHA; ahora uno y dos respectivamente. No cambia la decodificación de jugadores ni la comprobación completa del inventario. El ahorro de operaciones está comprobado con lectores simulados; latencia real Windows aún no medida.

## Pruebas y próximos pasos

10 nuevas pruebas incluidas en `validar_release.py`: calendario condicional, configuración, raíz/contradicciones, flags, recibo histórico leído sin cambios de bytes, corrupción, recuento de lecturas, cambios de archivo y fecha. 26/26 raíz (incluye las 10 nuevas), 94/94 menú, 36/38 reconocedor; dos errores por `backports.zstd` no instalado en Linux Python 3.13.5. No nueva regresión general ni compilación nativa. Ver logs. Validar estos grupos en Windows y auditar recibo existente sin reinstalar. Captura automática de SAVE completo, evaluación genérica anual, optimización de latencia real, identidad/ascendencia universal y registro aplicado de producción permanecen pendientes. 22 objetivos y 13/8/1 intactos.

## Windows validado y contraste de ciclo experimental (base remota b1e1c24)

La captura Windows confirma la proyección 2028 (fecha debida 20/06/2028, próxima 20/06/2029) para el SHA del resultado deportivo Girona. Ver `evidencia/calendario_ciclo_experimental_20261203/CALENDARIO_WINDOWS.md`. No se repite carga ni ensayo.

Se reutiliza `estado_ciclo_copia.read_cycle_rows` para leer el registro experimental existente sin crear o modificar tablas. `auditar_calendario_candidato.py` admite `--copy-ledger` apuntando a `%LOCALAPPDATA%/WDP/beta_deportiva_nativa/registered_copy_cycles.sqlite3`; los tres SQLite se consultan en modo de solo lectura. El bloque `experimental_cycle` separa `EXACT_EXPERIMENTAL_RESULT_VERIFIED` (SHA exacto, fecha, carrera y recibo coherentes), `EXPERIMENTAL_CYCLE_EXISTS_OTHER_FILE` (otra rama, no presume aplicación al archivo), `CANDIDATE_EXPERIMENTAL_UNRESOLVED`, `FUTURE_CYCLE_REQUIRES_VERIFIED_LINEAGE`, ausencia de evidencia y bloqueo por inconsistencia. Las reservas existentes y el bloqueo experimental no se alteran. Se comprueba coherencia de cobertura, CA, cambios y checkpoint; no se recalculan hashes de guardados ni se acredita autenticidad del recibo frente a manipulación. La consulta es histórica, no una nueva verificación en memoria. No se convierte el calendario en un gate operativo, ni el registro experimental en ledger aplicado de producción. Todos los permisos siguen falsos.

8 pruebas nuevas: 34 CLI/empaquetado y 67 menú/pipeline PASS en Linux (101 total). Sin nueva regresión general, sin instalación ni compilación Rust. Validar offline con el recibo real Windows antes de decidir conexión con una previsualización deportiva anual genérica. Se mantiene la exigencia de identidad/ascendencia y registro aplicado de producción; no reevaluar Girona 2028. 22 objetivos y 13/8/1 intactos.

Windows confirma el recibo exacto del Girona 2028 (commit remoto `ae17b16`): `EXACT_EXPERIMENTAL_RESULT_VERIFIED`, mismo SHA de resultado/plan y bloqueo experimental condicional. Ver `evidencia/ciclo_deportivo_generico_20261203/CICLO_WINDOWS.md`. Se integra la previsualización deportiva de pareja registrada sin nuevos permisos en `CICLO_DEPORTIVO_GENERICO.md`. No repetir el ensayo.
