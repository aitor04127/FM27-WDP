# Traspaso técnico y criterios de aceptación

## Objetivo del producto
WDP debe calcular la evolución anual del potencial (PA) según rendimiento real, expectativas ajustadas por posición, edad, nivel y contexto de competición, pares comparables, estadísticas avanzadas, historial de carrera, lesiones, inactividad, crecimiento tardío, regresión y equilibrio a largo plazo. No modificar CA. Respetar límites 1 <= CA <= PA <= 200. No imponer cuotas de subidas/bajadas ni inflar artificialmente el potencial mundial. El usuario prefiere una calibración inicial conservadora y observar una carrera larga cuando exista la versión definitiva; no quiere simular 20 temporadas para la prueba. Excluir ligas femeninas y divisiones no seleccionadas; incluir las masculinas jugables y de solo visualización (decisión posterior del usuario). El alcance real deberá obtenerse del juego con evidencia, no de un catálogo fijo o del nombre del país.

## Arquitectura existente (no reescribir)
- Menú C# / BepInEx 0.9.49: Menu.cs, History.cs, Menu.csproj; interfaz en juego estable, etiqueta visual 0.9.49. Menú Python, señal de sesión, registro SQLite y guardas de lectura: menu_bridge.py, menu_core.py, registro.py, registro_anual.py, registro_previa.py, identificar_guardado.py, continuidad_observada.py, cierre_competiciones.py, coordinador_temporada.py, automatizacion.py, puente_temporada.py. Historial y altas ya existen; la identidad observada no es identidad nativa.
- Motor aislado 0.9.69: integrado_0969.py y wdp_menu_adapter.py; se ejecuta mediante sys.executable en subproceso, con hashes del par de guardados, resultados contrastados con lectura en vivo. En instalación se halla en wdp0969_engine. Mantener separados los imports del motor y menú (varios módulos tienen nombres iguales).
- 0.9.78: lector con límites de tiempo, watchdog, trazas por etapas (wdp_read_guard_0978.py). 0.9.82: DiskCache (wdp_cache_0982.py) de 64 cabeceras/2 decodificaciones, por SHA real; UnifiedWorker (wdp_safety_0982.py) consulta historial previo y recibos experimentales, sin autorizar escritura. Fuente del puente 0982 coincide con MANIFEST de la entrega. La etiqueta 0.9.49 y evaluation.motor 0.9.69 son normales.
- Rust fmlibre-probe: código en motor_y_escritores/native_source. El lector instalado de solo lectura y los escritores de ensayo son binarios separados. Las variantes 0974/0976 de main.rs y wdp_generic.rs están guardadas como archivos diferenciados. No convertir de forma ciega un ensayo en escritor de producción. 0971 reversible PA individual, 0974 persistencia individual, 0976 lote de PA. 0975/0979 verifican recarga. 0980 registro SQLite experimental, 0981 coordinador bloquea deliberadamente el antiguo ensayo. 0982 no lo conecta a aplicación real; no constituye un instalador limpio.

## Evidencias verificadas en Windows (informes originales)
| Hito | Evidencia y alcance |
|---|---|
| v0.9.69 | menu_estado(2).json: 3567 evaluados, 163 subidas, 45 bajadas, 3359 neutros; +410 PA neto; todas las propuestas CA 0. Solo previa experimental Girona. |
| v0.9.70 | preflight_0970_...json: 208/208 objetivos coinciden con campos directos, 64327 jugadores; 0 escrituras. |
| v0.9.71 | compilacion_0971_...log: BUILD_OK_TEST_ONLY, prueba de PA exclusiva, SHA del exe registrado. |
| v0.9.73 | ensayo_0973_20261201_132139_662652.json: REVERSIBLE_PA_RESTORED_VERIFIED, Soulé CA 154, PA 161->162->161, población completa comprobada. |
| v0.9.75 | verificacion_0975_...json: PERSISTENCE_VERIFIED_DISPOSABLE_ONLY, 63516 identidades contrastadas en disco, 64327 en memoria, Soulé PA 162 al recargar, original intacto. |
| v0.9.76/79 | persistencia_0976_20261201_153011_147004.json y verificacion_lote_0979_...json: BATCH_PERSISTENCE_VERIFIED_DISPOSABLE_ONLY; 184 cambios exactos, 144 subidas y 40 bajadas, +363 neto, 63516 identidades en disco, 64327 en memoria. Original y copia inicial intactos. |
| v0.9.78 | Usuario confirmó que volvieron a aparecer los 3567 evaluados, aunque tardaba. El lote posterior sincronizó al primer intento. |
| v0.9.80/81 | Registro experimental, bloqueos de duplicados en pruebas locales. No verificado como escritor de producción. |
| v0.9.82 | 487 pruebas distintas de motor/menu/integración superadas de nuevo durante migración. El registro de Windows muestra regresión del menú, aún sin resolver. |

No confundir propuestas con aplicaciones ni contabilizar los ensayos desechables como cambios de una carrera real. Los recibos antiguos deben mantenerse separados. Los 24 cambios con fuente archivada (Ligue 1 y Bundesliga) se reservaron del lote: 184 de 208 respaldados por filas activas. La prueba colectiva no certifica el resto de propuestas ni todas las temporadas. `UnknownBuildWarning` (2) en las lecturas del ensayo; no ignorar en versión de producción.

## Motor y decisiones anteriores
- 0.9.53–55: estadísticas avanzadas y calibración centered_bounded (provisional). Una estadística neutra no debe anular una buena nota media.
- 0.9.56: corroboración histórica en 15894/16571 elegibles, varios IDs de competición sin verificar.
- 0.9.57–59: catálogo de ligas, reconstrucción de 326 clubes en 17 grupos de 12 divisiones; 2856 evaluados en primera etapa. Los modos de catálogo son UNKNOWN, no evidencia automática.
- 0.9.60–62: recuperar archivos de Bundesliga/Ligue 1, grupos de divisiones españolas y contraste histórico; 3567 evaluados, +711 respecto a v59. Las 24 propuestas archivadas siguen experimentales.
- 0.9.63–66: lesiones, desarrollo/inactividad, contexto y movilidad/cantera son diagnósticos; no hay atribución segura de duración, retorno, préstamos/regens ni penalizaciones generalizadas. Ocho candidatos aislados de movilidad no se incluyen en el resumen de 3567.
- 0.9.67: límites iniciales anuales +8/-6; +12 excepcional solo con evidencia e identidad/cierre confirmados (no habilitado); si PA 180–189 subida máxima +3; PA>=190 +1. Alertas de balance (media absoluta >0.25 o cambio de proporción de PA>=180/190 >1 punto porcentual, grupos >=40) no son cuotas. El prototipo de escritor histórico tenía límites más estrechos en bajas; no ampliar sin revisar.
- 0.9.68: otras carreras requieren alcance confirmado para el par exacto de hashes y solo modelo local con filas activas; no hay detección automática. El Girona usa contexto experimental exacto.

### Alcance confirmado únicamente en la prueba Girona 2028
Alemania Bundesliga (grupo 16); Bélgica Profvoetbal 1A (0); España LaLiga (51), LaLiga 2 (52), Primera Federación (6026–6027), Segunda Federación (6400–6404); Francia Ligue 1 (11); Inglaterra Premier League (7), Championship (8); Italia Serie A (22); Países Bajos Eredivisie (20); Portugal Liga Portugal (45). Argentina, Austria, Brasil, Croacia, Turquía y todas las ligas femeninas: excluir en ese ensayo por configuración. 17 grupos, 326 equipos. No extrapolar a carreras nuevas ni equiparar round_robin_and_table con cierre oficial. En España hay fases/playoffs que deben considerarse, no basarse solo en el fin de la fase regular.

## Bloqueo actual: prioridad 0
Archivo evidencia/wdp_0978_etapas.log (registro real). Hay lecturas correctas de 64327 jugadores, inventario de 11 .fm y cache hits. En algunos ciclos gate_result=REGISTERED_POPULATION_CANDIDATE. Después engine_start y cycle_error ValueError: `Motor integrado: ... fmsave/readers/span.py, line 1055, in _collect_table_blocks; block_end = head + matches_offset + row_bytes * match_count; TypeError: unsupported operand type(s) for +: '`. El error está truncado (wdp_menu_adapter.py conserva solo últimos 300 caracteres de stderr); no conocemos los tipos concretos. Otro ciclo registra STATE_OR_FILES_CHANGED. No asumir que tienen una única causa. El registro muestra el fallo, no demuestra incompatibilidad de versión ni causalidad de la caché. Entorno Windows observado Python 3.14; el wheel archivado es 0.14.10; hay que verificar qué módulo importó realmente ese subproceso. No sustituir fmsave global ni alterar los archivos de partidas para corregirlo.

Ya se creó FM27_Diagnostico_Motor_0982.zip (código en diagnostico_actual), solo lectura. Aún no se ha recibido el JSON de diagnóstico en el chat. Usarlo o reproducir el mismo análisis con acceso local autorizado. Capturar traceback completo y firma de las dos lecturas (no volcar innecesariamente todos los datos), señalar discrepancia de archivos/sesión/campos, reproducir con par exacto y crear prueba de regresión del bug real. Primero solucionar y volver a comparar 3567/163/45/3359/+410 sin escrituras. Medir carga fría y caliente. No inventar tiempo prometido.

## Pendientes reales y orden de trabajo
1. Estabilizar 0982, reproducir el fallo y documentar causa/corrección/tiempos. Mantener última previa válida solo como visualización de la misma sesión, jamás como autorización para escribir.
2. Revisar módulos previos de identidad, historial y cierre. Verificar identidad nativa de carrera/guardado, lineage con bifurcaciones y recargas, divisiones masculinas seleccionadas y cierre de cada competición. Mantener estados desconocidos bloqueados. No autorizar por nombre/ruta, coincidencia de población o huella de archivo aislada. Para una carrera nueva, falta evidencia suficiente.
3. Integrar registro persistente con aplicación real cuando los requisitos anteriores estén demostrados: transacción/lock, claves de carrera + temporada + identidad del jugador + continuidad/alcance, reserva, manifiesto, verificación previa y posterior, interrupción y recuperación; impedir reintento tras reload, cambio de nombre, guardado descendiente o rama incompatible. Separar historial antiguo, propuestas y recibos de ensayos. Verificar con pruebas sintéticas antes de una prueba real autorizada.
4. Integrar escritor separado con controles de versión/build, cambios de sesión, valores actuales, alcance, no CA, rollback y reconciliación si se corta la sesión. Guardado original/backup intacto; verificar persistencia en archivo nuevo. No usar 184 como límite funcional definitivo; estudiar escalabilidad en lotes sin saltarse protecciones.
5. Unificar interfaz/instalador con rollback y dependencias reproducibles, sin romper DLL, BepInEx, lector de solo lectura, historial o partidas. La versión final debe ser estable, no docenas de CMD manuales. Un cambio de producción exige consentimiento del usuario y validación en Windows.

## Criterios de aceptación para WDP 1.0
- Lectura estable en Windows y compatibilidad real documentada; sin error de 0982 y con tiempos medidos.
- Nuevas carreras y guardados identificados mediante evidencia suficiente, incluso si se renombran o se recargan; unknown => no escritura.
- Solo ligas masculinas seleccionadas confirmadas (jugables o solo visualizables), evaluación al cierre correcto; no duplicados incluso tras reinicio/ramas; casos de excepción comprobados.
- Motor conservador y explicable, CA intacto, solo cambios PA válidos, registro por jugador/temporada y recuperación ante fallos; excluir datos sin suficiente evidencia.
- Automatización del ciclo de producción verificada, no solo ensayos manuales; prueba end-to-end en copia con permisos y respaldo; ninguna modificación en originales; persistencia y protección tras recarga.
- Un instalador coherente, fuentes, manifest, changelog, rollback y pruebas de regresión, más instrucciones simples. Solo lectura hasta demostrar las autorizaciones. No se fija porcentaje de progreso arbitrario.
