# Continuación vigente · cola anual local (03/12/2026)

Windows `c8cd656`: captura de PowerShell confirma menú actualizado, observación automática y evento `automatic_local_identity` para B (PID 16420, utc 1796308878, SHA f2bf5da6…, UUID 72d429a3-1fef-4dfb-9aec-2f2a97e15dee reutilizado, fecha 13/07/2026, siguiente ciclo 20/06/2027 no alcanzado). Repositorio limpio/sincronizado. Evidencia visual, no se dispone del log original de esta sesión. Nuevo registro de candidatos anuales pendientes en el SQLite de UUID: migración transaccional v1→v2, una fila por UUID/año, actualización solo por descendiente corroborado, revisión de otras ramas, años anteriores y cambios de fecha anual. Se usa el observador existente y se registra `annual_candidate`; comprobación de sesión antes de commit. No es registro aplicado ni reserva de producción, no ejecuta motor ni escritor. 8 pruebas nuevas, 183 específicas y 426 menú Linux PASS (solapadas). Validar en Windows sobre copia SQLite de identidad, sin migrar la base activa ni reinstalar todavía. Las fechas alcanzadas son sintéticas; A/B reales aún no llegan al ciclo. 22 objetivos y 13/8/1 intactos. Ver `documentacion/COLA_ANUAL_LOCAL.md`.

---

# Continuación vigente · UUID local en observador residente (03/12/2026)

Windows confirma dos UUID locales distintos y estables en dos ejecuciones: A y su descendiente be02f952-df12-4d8a-81fd-25d8ab2137fa; B 72d429a3-1fef-4dfb-9aec-2f2a97e15dee. Fecha de referencia 13/07/2026, primera evaluación prevista 20/06/2027, aún no alcanzada. Ambos JSON originales archivados con SHA256. El nuevo callback del observador residente, condicionado al marcador de observación automática ya existente, reutiliza `observe_resident` tras una captura completa, comprueba recibo exacto SHA/operación/cursor/sesión, y actualiza exclusivamente el SQLite local con UUID y calendario condicional. Si el destino SAVE no tiene LOAD corroborado, se mantiene pendiente hasta recarga; no se altera el criterio. Fallos locales aislados en el log, sin cambiar el gate ni autorizar producción. El paquete del menú incorpora los cuatro módulos compartidos desde la raíz, sin duplicar implementación. 175 pruebas específicas y 426 menú Linux PASS (solapadas; 6 nuevas). Falta desplegar con autorización y validar un LOAD real con `automatic_local_identity` sin nuevos guardados. Identidad nativa, ramas múltiples y registro aplicado de producción pendientes; 22 objetivos y 13/8/1 intactos. Ver `documentacion/UUID_RESIDENTE_AUTOMATICO.md`.

---

# Continuación vigente · UUID local observado (03/12/2026)

Windows confirma DISTINCT_CORROBORATED_OBSERVED_ROOT_PATHS_ONLY para A/B y SAME_CORROBORATED_OBSERVED_ROOT_PATHS_ONLY para A/descendiente; ambos mantienen COMPONENT_EVIDENCE_INCOMPLETE por la arista antigua sin corroborar. Los dos informes y COMPONENTES_CONTINUIDAD se archivan. Nueva CLI `auditar_identidad_local.py --persist-local` asigna UUID estable a caminos corroborados en SQLite independiente, bloquea fusiones y conflictos, conserva la primera referencia al descubrir un ancestro anterior y calcula calendario condicional sin reservar ciclos. 137 pruebas específicas Linux PASS (11 nuevas, incluye dos ejecuciones CLI con bases originales temporales intactas). Se incluye en validación release. No hay integración automática residente ni identidad nativa certificada; producción bloqueada, sin cambios de instalación ni partidas. Validar dos ejecuciones Windows offline. Ver `documentacion/IDENTIDAD_LOCAL_OBSERVADA.md`. 22 objetivos y 13/8/1 intactos.

---

# Continuación vigente · ramas residentes (03/12/2026)

Base Windows `b0cb4bf`: cinco pruebas de evidencia PASS, repositorio limpio. Comparador de SHA exactos por caminos con recibos residentes, distingue ramas hermanas y anclas distintas sin unir componentes por población o palabra. Refuerzo de recarga: mismo digest de perfil SAVE/LOAD. 13 pruebas nuevas, 93 específicas y 426 menú Linux PASS (solapadas). Reconstrucción del informe Windows archivado y SQLite temporal; sin nueva prueba nativa ni autorización. Ver `documentacion/RAMAS_RESIDENTES.md`. Próxima comprobación: consulta del SQLite real sin nuevos guardados. 22 objetivos y 13/8/1 intactos.

---

# Continuación vigente · continuidad residente real tras reinicio (03/12/2026)

Windows: 147 pruebas específicas y 426 del menú PASS (conjuntos solapados). Menú actualizado y observación activada. Ensayo WDP_MODO_A.fm → WDP_CAPTURA_TEMPRANA_01.fm: un recibo temprano, 15.941 jugadores, sin SAVE posterior conflictivo; auditor residente confirma LOAD, SAVE, padre observado y recarga tras reinicio (PID 29648 → 4076, SHA y perfil del destino iguales). Resultado RESIDENT_TRANSITION_AND_RESTART_CORROBORATED_ONLY, registro persistente sin replay del ZIP. Evidencias originales en `evidencia/continuidad_real_windows_20261203/`. No equivale a identidad/ascendencia nativa, no verifica bytes del origen en el instante de carga ni autoriza registro de producción o escritura. Siguiente: validar separación de carreras independientes y ramas con evidencias existentes; resolver identidad permanente generalizable antes de cerrar 14/15. No repetir este ensayo. 22 objetivos y 13/8/1 intactos.

---

# Continuación vigente · enlace del SAVE temprano (03/12/2026)

Base Windows `80b593b`: 82/82 específicas y 426/426 menú superadas. Recibo temprano ahora vinculado al hash de la secuencia y heartbeat; auditor combinado de LOAD residente, SAVE temprano, población posterior y recarga independiente. 12 pruebas nuevas, 147 específicas y 426 menú Linux PASS (solapadas). No elige padre, no promueve arista ni autoriza escritura; requiere observaciones archivadas. Pendiente validar captura temprana real tras despliegue autorizado y resolver SAVE posterior ambiguo. Ver `documentacion/ENLACE_SAVE_TEMPRANO.md`. 22 objetivos y 13/8/1 intactos.

---

# Continuación vigente · captura temprana del SAVE (03/12/2026)

La prueba limpia Windows confirma LOAD 2–3, SAVE nombrado 4–6, segundo SAVE sin nombre 7–9 a +15,727 s, captura posterior sin recibo/arista. No es un error de extensión ni caducidad; 15.941 jugadores coincidentes. Leer `documentacion/CAPTURA_SAVE_TEMPRANA.md`, `SEGUIMIENTO.md`, `HOJA_RUTA_1_0.md`. Captura optativa independiente de bytes del SAVE nombrado mientras el cursor permanece vigente; recibos aislados sin promoción; caché LRU acotada de 16 contenidos/200.000 filas. 426 menú y 82 específicas Linux PASS (solapadas, 15 nuevas). Validar código Windows offline; no repetir guardados, no desplegar sin autorización. Pendiente corroboración en vivo y unión con ascendencia, sin producción. 22 objetivos, 13/8/1 intactos.

---

# Continuación vigente · bloqueo SAVE residente (03/12/2026, base Windows 5d4be86)

469 pruebas Windows superadas. LOAD A automático corroborado; primer SAVE con `.fm.fm`, segundo con nombre correcto sigue `DESTINATION_PARENT_NOT_CORROBORATED`. Destino `WDP_CONTINUIDAD_20261203_125032.fm` leído, ausente de SQLite, sin recibo/arista. No repetir guardado. Leer `documentacion/BLOQUEO_GUARDADO_RESIDENTE.md`; corrección del indicador SAVE independiente del padre y nuevo auditor retrospectivo offline de ambos ZIP, eventos y SQLite existente. 103 pruebas específicas Linux PASS (4 nuevas). Pendiente informe real y causa exacta. Sin cambiar TTL, permisos, menú o escritor. 22 objetivos, 13/8/1 intactos.

---

# Continuación vigente · corrección de cierre SQLite Windows (03/12/2026)

Windows: 58/58 raíz, 410/411 menú; `WinError 32` al borrar la BD temporal de `test_integrated_registered_event_history_real_replay`. Parche residente preparado pero no confirmado ni desplegado. Corrección exclusiva de prueba: `ExitStack` + `closing` antes de salir de `TemporaryDirectory`; no se omiten aserciones. Comprobación instrumentada de cierre antes/después y 469/469 pruebas específicas Linux PASS. Aplicar sobre árbol preparado `df14ac63e8e8a0695bdd71e2d152937070180fce`, repetir validación Windows y continuar el mismo ensayo agrupado descrito en `documentacion/CONTINUIDAD_RESIDENTE_PERSISTENTE.md`. Sin cambios de lógica de producción, instalación o partidas. 22 objetivos y 13/8/1 intactos.

---

# Continuación vigente · continuidad residente persistente (03/12/2026, base Windows 282ffb7)

Windows validó acumulados de movilidad; main limpio, sincronizado. Priorizar 14/15. Leer `documentacion/CONTINUIDAD_RESIDENTE_PERSISTENTE.md`, `SEGUIMIENTO.md` y `HOJA_RUTA_1_0.md`. Nuevo recibo persistente de procedencia completa en SQLite observado, deduplicación por origen, auditoría de LOAD–SAVE–reinicio con SHA y perfil exactos, arista y cursores, sin producción. 469 pruebas Linux PASS (13 nuevas). Validar Windows; despliegue reversible solo autorizado y una prueba de Guardar como desechable tras LOAD corroborado; no repetir escritor ni sobrescribir originales. Los 22 objetivos y 13/8/1 se mantienen: identidad/ascendencia nativa no acreditadas.

---

# Continuación vigente · acumulados de movilidad y calendario por perfil (03/12/2026, base Windows 1db52ad)

Windows validó partidos y acumulados; Git limpio y main sincronizada. Leer `documentacion/ACUMULADOS_MOVILIDAD_Y_CALENDARIO.md`, `SEGUIMIENTO.md` y `HOJA_RUTA_1_0.md`. Nuevo diagnóstico por UID/club/equipo/año, con índices del lector separados por checkpoint, y extensión conservadora por perfil de tabla del mismo par de guardados, incluidos grupos sin ID. 456 móviles, 446 con filas, 959 grupos; calendario candidato 356→636, acumulados positivos 16→49 (38 jugadores; 11 multiclub), cero etapas anuales completas acreditadas. 299 pruebas específicas Linux PASS (11 nuevas). No sumar acumulados de distintos clubes sin continuidad verificada ni interpretar ausencias como cero; no repetir escritor ni leer .fm. Validar Windows offline. 22 objetivos y 13/8/1 intactos; siguiente: contrastar continuidad de los 11 casos multiclub y formatos complejos, sin habilitar producción.

---

# Continuación vigente · reproducción deportiva multiplataforma (03/12/2026, base local ae17b16 + parche genérico preparado)

Windows: 60/61 pruebas deportivas superadas; `test_real_divisions_replay` falló en igualdad exacta del informe. La causa exacta de Windows queda pendiente: diferencia decimal sugerida por captura. Se reproduce offline una diferencia de un ULP en exp con decisiones idénticas. La prueba admite exclusivamente residual finito con tolerancia absoluta 1e-12; todos los demás campos y tipos se comparan exactamente, incluido PA/CA, orden, UID y permisos. Dos nuevas pruebas; 63 raíz + 67 menú PASS Linux. No cambia motor, fixtures, ni partidas. Validar ambos grupos Windows antes de confirmar los dos parches juntos; si falla, el test muestra ruta del primer campo discrepante. Mantener 22 objetivos y 13/8/1.

---

# Continuación vigente · previsualización deportiva genérica (03/12/2026, base remota ae17b16)

Windows reconoce el ciclo experimental Girona 2028 por SHA exacto y bloquea repetición condicional; no repetir escritor ni cargar partida. Nueva CLI offline `previsualizar_ciclo_deportivo.py` conecta dos guardados registrados, calendario, historial experimental y motor oficial sin reservar/escribir; admite referencias explícitas o alcance estructural conservador. 128 pruebas específicas Linux PASS (14 nuevas). Leer `documentacion/CICLO_DEPORTIVO_GENERICO.md`; validar batería Windows offline antes de una pareja anual real diferente que cumpla requisitos. No instalar. Sin identidad/ascendencia nativa ni producción, sin regresión completa nueva. 22 objetivos y 13/8/1 intactos.

---

# Continuación vigente · contraste del calendario con ciclo experimental (03/12/2026, base remota b1e1c24)

Calendario candidato Girona Windows confirmado: 2028, fecha debida 20/06/2028, próxima 20/06/2029, permisos falsos. Nueva auditoría offline `auditar_calendario_candidato.py --copy-ledger` consulta el registro experimental existente junto al recibo parcial y registro de carreras, distingue SHA de resultado exacto, otra rama, reserva pendiente y ciclo futuro. Esperado `EXACT_EXPERIMENTAL_RESULT_VERIFIED` para Girona 2028, nunca aplicado de producción. 101 pruebas específicas Linux PASS (8 nuevas). Leer `documentacion/CALENDARIO_IDENTIDAD_CANDIDATA.md`. Validar con SQLite real sin FM ni volver a cargar, sin reservar ni repetir escritor. Pendiente previsualización genérica, identidad/ascendencia nativa y registro aplicado de producción. 22 objetivos y 13/8/1 intactos.

---

# Continuación vigente · calendario anual condicionado (03/12/2026, base remota 523cd50)

Captura parcial residente Girona Windows confirmada: `MENU_MULTIFACTOR_READ_ONLY`, LOAD PID 19364, loads=1, 63.516/64.327, 811 indecodificables, 1 recibo, cero escrituras. No repetir carga ni escritor. Leer `documentacion/CALENDARIO_IDENTIDAD_CANDIDATA.md`. Se reutiliza calendario anual con raíz registrada solo como hipótesis de carrera, no como permiso ni reserva; CLI/menú fuente publican proyección separada, no desplegada. Auditoría offline del recibo parcial existente abre ambas bases en solo lectura. Contexto de disco reduce de 2 a 1 índices y de 3 a 2 SHA por perfil sin quitar comprobaciones. 26/26 raíz, 94/94 menú, 36/38 reconocedor (2 errores dependencia Linux), diez nuevas. Validar Windows sin reinstalar ni guardar. 22 objetivos y estados 13/8/1 conservados.

---

# Continuación vigente · persistencia aislada de identidad parcial (03/12/2026, base remota c4dca6f)

Girona Windows validado: candidato parcial SHA b3a26a86…, 63.516/64.327, 811 indecodificables, 51,4 s, sin errores de contexto. No repetir clasificación ni escritor. Se conserva evidencia LOAD parcial en SQLite separado `wdp_identidad_parcial.sqlite3` con evento/perfil/cobertura revalidados y permisos falsos, sin nodos/aristas ni producción. Menú fuente opt-in actualizado; 116 pruebas menú PASS (5 nuevas), 83/85 raíz (2 errores de dependencia Linux). Leer `documentacion/OBSERVACION_AUTOMATICA_IDENTIDAD.md` y `evidencia/persistencia_identidad_parcial_20261203/`. Validar en Windows y desplegar solo con autorización; probar una captura residente del resultado Girona existente, sin guardar. 22 objetivos y estados 13/8/1 intactos.

---

# Continuación vigente · captura residente A validada (03/12/2026, base remota 5aa64fa)

`MENU_MULTIFACTOR_READ_ONLY`, PID 29160, loads=1, LOAD, una captura automática real tras reiniciar FM; grafo SQLite conservado. No repetir A ni escritor. Nuevo diagnóstico de cobertura parcial para LOAD con evento y contexto corroborados, `partial_file_candidate` separado y `file_candidate=null`, nunca registra aristas ni autoriza escritura. Leer `documentacion/OBSERVACION_AUTOMATICA_IDENTIDAD.md` y `evidencia/identidad_parcial_20261203/`. 111 pruebas menú PASS (7 nuevas), CLI/empaquetado 58 sin error de 60; dos errores por `backports.zstd` ausente en Python 3.13. Validar Windows 3.14 y probar CLI de solo lectura sobre `WDP_SPORTS_GIRONA_2028_RESULT.fm` tras nueva carga, sin guardar, sin `--record-observation`, sin desplegar. 22 objetivos y estados 13/8/1 intactos.

---

# Continuación vigente · persistencia corroborada y despliegue preparado (03/12/2026)

Windows recupera `RECORDED_SAVE_PARENT_CANDIDATE_ONLY` para el SAVE de A, con padre/destino explícitos. No repetir transición ni escritor. Leer `documentacion/OBSERVACION_AUTOMATICA_IDENTIDAD.md`: despliegue autorizado y reversible con FM cerrado, `actualizar_menu_beta.py --observe-save-events` y gestor `gestionar_captura_automatica.py enable` (verificación de fuentes y bandera DLL). Captura residente A pendiente; no usar CLI de captura manual para validarla. 32 pruebas específicas Linux, 6 nuevas. Última regresión general 1.213. No se ha instalado nada. 22 objetivos y estados 13/8/1 intactos.

---

# Continuación vigente · transición real y captura automática fuente (03/12/2026, base remota b8e68a7)

A Windows: dos observaciones, dos nodos, una arista candidata, dos perfiles persistentes, cero escrituras WDP. No repetir LOAD/SAVE ni escritor. Leer `documentacion/OBSERVACION_AUTOMATICA_IDENTIDAD.md`. Auditoría `--persistent-only --local-observations` sobre informes ya existentes (sin FM) comprueba grafo SQLite sin reproyectar ZIP y presenta evidencia de archivo/padre observado separada de la ambigüedad. Captura automática opt-in integrada en el menú fuente, desactivada, sin instalar. 138 pruebas específicas PASS, 11 nuevas; última regresión general 1.213. Próximo: validar auditoría Windows offline y preparar despliegue reversible autorizado de la captura automática. 22 objetivos y estados 13/8/1 conservados.

---

# Continuación vigente · persistencia multifactor observada (03/12/2026, base remota b31d66b)

A Windows: seis SHA compatibles, nombre y población completa correlacionados con un único candidato 302141e5…, 15.941 jugadores, 48,9 s, permisos falsos. Se reutilizan DiagnosticRecorder y registro_observado para captura explícita CLI en `%LOCALAPPDATA%/WDP/identidad_observada`, perfil vinculado a SHA/evento y grafo SQLite persistente sin modificar instalación/producción. 1.213 pruebas Python en 12 grupos PASS, diez nuevas. Leer `documentacion/IDENTIDAD_OBSERVADA_PERSISTENTE.md`. Siguiente: capturar una carga fresca de A con `--record-observation`; solo con autorización expresa, Guardar como un nuevo archivo de prueba y observar SAVE sin recargar; auditar con `--local-observations`. No repetir escritor ni sobrescribir originales. Los 22 objetivos y 13/8/1 se conservan; identidad y ascendencia nativas no demostradas.

---

# Continuación vigente · identificación multifactor (03/12/2026, base remota ba44881)

Auditoría Windows sin fuentes persistentes observadas (0 nodos/aristas); la traza instalada sí contiene eventos LOAD y hash candidato de WDP_MODO_A.fm. Se integra el nombre observado fresco, SHA, población/registro, palabra opaca y perfiles de disco (fecha, club y configuración de ligas). 1.203 pruebas Python de regresión PASS, 15 nuevas. Leer `documentacion/IDENTIFICACION_MULTIFACTOR.md`; probar únicamente A con una carga fresca en Windows, `identificar_carrera_automatica.py --output RUTA_NUEVA.json`. No repetir escritor ni instalar el menú todavía. No se autoriza registro ni escritura ni se inventa padre. Modalidades jugable/visible, configuración viva, persistencia de referencias y ascendencia pendientes. Los 22 objetivos y estados 13/8/1 se conservan.

---

# Continuación vigente · auditoría de ascendencia observada (03/12/2026, base remota d6b4673)

Control A Windows correcto: carrera candidata 9694864, seis SHA compatibles, 15.941 jugadores, un intento, 42,8 s; B desconocida, Girona candidato 7180255. No repetir A/B/Girona ni el escritor deportivo. Leer `documentacion/AUDITORIA_ASCENDENCIA_OBSERVADA.md` y ejecutar `auditar_ascendencia_observada.py` con los informes históricos existentes; usa SQLite instalado en solo lectura y reproyección temporal del observador, no autoriza escrituras. 10 pruebas nuevas, 99 específicas de esta sesión PASS. Pendiente informe real Windows y decidir siguiente prueba de ascendencia. 22 objetivos y estados 13/8/1 intactos.

---

# Continuación vigente · controles de separación A/B (03/12/2026)

B desconocida correctamente (15.938/15.938), A bloqueada por discrepancia de captura aún sin causa demostrada. Girona candidato ya validado. Nuevo diagnóstico de campos discordantes y un único reintento íntegro del CLI si solo difiere la huella poblacional. 43 pruebas específicas/empaquetado/menú PASS en Linux; 8 nuevas; última regresión completa 1.170 antes del ajuste. Ver [evidencia A/B](evidencia/identidad_carrera_automatica_20261203/CONTROLES_A_B_WINDOWS.md). Repetir únicamente A en lectura, sin guardar, sin escribir ni reinstalar. Los 22 objetivos y estados 13/8/1 se conservan.

---

# Continuación vigente · candidato Girona validado en Windows (03/12/2026)

CLI real `CAREER_CANDIDATE_ONLY`, UUID Girona correcto, palabra 7180255, cuatro anclas de Girona, 64.327 jugadores, 50,2 s, cero escrituras. Ver [validación Windows](evidencia/identidad_carrera_automatica_20261203/VALIDACION_WINDOWS_GIRONA.md). Siguiente: controles de separación con los guardados A y B ya existentes, solo carga y lectura, informes distintos. No registrar ni guardar, no reinstalar ni repetir escritor. Identidad nativa y ascendencia pendientes. Estados 13/8/1; sin cambio de código en esta documentación.

---

# Continuación vigente · identificación automática de carreras (03/12/2026)

El ensayo deportivo real Girona 2028 terminó con COPY_VERIFIED, duplicate_blocked, originals_unchanged y result_live_verified verdaderos donde corresponde; 13 PA (+37), cero CA detectados, producción deshabilitada. NO repetir el escritor. Captura Windows transcrita en evidencia/identidad_carrera_automatica_20261203/ENSAYO_DEPORTIVO_WINDOWS.md; informe original no aportado. Nueva etapa general de identificación: leer [IDENTIFICACION_AUTOMATICA_CARRERAS.md](documentacion/IDENTIFICACION_AUTOMATICA_CARRERAS.md). 34 nuevas pruebas y 1.170 Python de regresión PASS en Linux. Reconocedor y diagnóstico del menú candidato (no instalado) separan checkpoint exacto, variante de nombre y carrera candidata por metadatos. Ejecutar únicamente `identificar_carrera_automatica.py` en Windows con la partida actual pausada y WDP abierto; no guardar, no repetir ensayos, no reinstalar. Los 22 objetivos y estados se conservan; identidad nativa, ascendencia y producción pendientes.

---

# Continuación vigente · persistencia viva comprobada, cierre pendiente (03/12/2026)

El diagnóstico Windows posterior a la recarga confirma 64.327 UID, dos lecturas completas estables, 13/13 PA y cero diferencias de CA/PA/nacimiento respecto a la población esperada. Contadores plan 4, vivo 6. Reserva HELD_PENDING_PERSISTENCE; NO repetir escritor. Usar `python -B recuperar_persistencia_deportiva.py --resume-after-reload SHA_AUDITADO --observed-loads 6` solo si el contador sigue en 6; cargar resultado cuando se solicite y confirmar SI. Se exige nueva carga observada y hasta cinco pares de lecturas estables. 78 pruebas específicas Linux; cierre experimental y Windows pendientes. Ver SEGUIMIENTO y BETA_DEPORTIVA_NATIVA.

---

# Continuación vigente · recarga previa a la confirmación (03/12/2026, base GitHub f3e011b)

Windows verificó el resultado en disco: 63.516 jugadores contrastados, 811 sin decodificar, 13 subidas de PA (+37), cero descensos o cambios de CA detectados, dos avisos UnknownBuildWarning. Después se canceló por confirmación incorrecta y el siguiente intento rechazó el contador de cargas. No repetir escritor, guardar ni recargar hasta que se solicite. La recuperación explícita `python -B recuperar_persistencia_deportiva.py --resume-after-reload SHA_AUDITADO` exige exactamente una carga previa adicional respecto al plan, el SHA auditado, reserva y diario intactos, auditoría de disco y población completa estable. Solicita otra recarga del resultado exacto y confirmación `SI`; verifica PID/nonce/contador, población y bloqueo del ciclo. 71 pruebas específicas en Linux; Windows pendiente. Los 22 objetivos mantienen sus estados.

---

# Continuación vigente · persistencia deportiva retenida (03/12/2026)

La escritura real de 13 PA y su lectura en memoria se observaron en Windows; el ensayo se detuvo con WinError 123 al recibir una ruta arrastrada. NO repetir el escritor ni borrar reserva. Mantener FM en la copia retenida y usar `python -B recuperar_persistencia_deportiva.py` únicamente si el resultado ya existe. Audita disco, solicita recarga y verifica el ciclo experimental. Leer el último apartado de BETA_DEPORTIVA_NATIVA y SEGUIMIENTO. 63 pruebas específicas en Linux; Windows y persistencia real pendientes.

---

# Continuación vigente · copia deportiva en games (03/12/2026)

Windows superó 52 Python, 19 Rust y el filtro de disco; al mover la copia a games se detuvo antes de escribir. Nueva variante deportiva crea dos archivos exclusivos en games, conserva evidencia y reserva en AppData. Leer el último apartado de BETA_DEPORTIVA_NATIVA y SEGUIMIENTO. Validar la compilación, archivar el aborto únicamente mediante `--archive-aborted-copy` con el informe auténtico y sin reserva; luego cargar el Girona original y ejecutar el ensayo con confirmaciones explícitas. No mover, sobrescribir ni borrar ningún .fm, no reinstalar el menú. 57 pruebas específicas Python superadas en Linux; nueva compilación Windows y persistencia pendientes. Los 22 objetivos conservan sus estados.

---

# Continuación vigente · lector deportivo acotado (base GitHub f16bd8a)

El ensayo Windows superó la discrepancia de los dos nombres y quedó en el filtro de guardados de solo lectura; `beta_anual_nativa.py` acumuló 821,81 s de CPU. Se reutiliza el lector aislado del menú con traza y límites por operación, sin reducir cobertura ni autorizar escrituras. 52 pruebas específicas, 1.110 Python totales en Linux. Cancelar el proceso anterior solo si sigue en esa fase, sin aceptar confirmaciones posteriores. Validar en Windows y repetir únicamente el ensayo supervisado si no existe reserva/copia; conservar logs de cualquier archivo no verificado. La velocidad real y persistencia de los 13 PA siguen pendientes. Ver SEGUIMIENTO y BETA_DEPORTIVA_NATIVA. Los 22 objetivos conservan sus estados.

---

# Continuación vigente · nombres cortos verificados en el Girona 2028

El diagnóstico Windows comparó el plan histórico auténtico con las 64.327 filas vivas: 64.325 idénticas, dos diferencias exclusivamente en `name` (UID 2002100857 y 2002120123), cero altas/bajas ni diferencias CA/PA. Huella histórica igual al registro. Nueva vía **solo para el ensayo deportivo supervisado**: contrasta los dos nombres con el plan histórico, exige igualdad de todos los otros campos y repite el filtro completo de archivos; conserva los nombres reales en el contrato de escritura. No se toca el registro ni el menú instalado (puede seguir mostrando REGISTRY_CONFLICT); la identidad nativa universal no está demostrada. Ejecutar `VALIDAR_BETA_DEPORTIVA_NATIVA.cmd`; solo con PASS y autorización expresa, `PROBAR_BETA_DEPORTIVA_NATIVA.cmd`. No borrar registros, reinstalar ni repetir los 184 PA. Ver SEGUIMIENTO y BETA_DEPORTIVA_NATIVA.

---

# Continuación vigente · diagnóstico de conflicto poblacional (base GitHub dfc1217)

Validación Windows PASS confirmada por el usuario. El ensayo deportivo se bloqueó antes de crear copia por REGISTRY_CONFLICT. El Girona 2028 tiene 64.327 jugadores, dos lecturas iguales, 184/184 objetivos históricos y 13/13 deportivos compatibles; la huella completa no coincide. Ejecutar únicamente `python -B diagnosticar_poblacion_historica.py` con FM pausado y WDP abierto: compara el plan histórico auténtico de AppData (o staging SQLite de solo lectura) con la lectura actual y enumera diferencias por campo. No reinstalar, modificar registro ni ejecutar escritor. Ver SEGUIMIENTO y BETA_DEPORTIVA_NATIVA.

---

# Continuación vigente · corrección del preflight deportivo (base GitHub a48ba97)

Windows ejecutó 35 pruebas: 34 correctas y `test_wrong_checkpoint` con `TypeError` antes de la compilación Rust. Se adelanta el rechazo por checkpoint, fecha y ciclo antes del cálculo deportivo, conservando el contraste posterior. 37 pruebas específicas y 1.095 de regresión pasan en Linux. Repetir únicamente `VALIDAR_BETA_DEPORTIVA_NATIVA.cmd` y enviar el resultado (incluida la versión de Python); todavía no ejecutar `PROBAR_BETA_DEPORTIVA_NATIVA.cmd`. No hubo escrituras ni cambios de estados en los 22 objetivos. Ver el último apartado de [SEGUIMIENTO.md](documentacion/SEGUIMIENTO.md) y [BETA_DEPORTIVA_NATIVA.md](documentacion/BETA_DEPORTIVA_NATIVA.md).

---

# Continuación vigente · integración deportiva nativa supervisada

Base ZIP `70acf34`. Leer [BETA_DEPORTIVA_NATIVA.md](documentacion/BETA_DEPORTIVA_NATIVA.md), el último apartado de [SEGUIMIENTO.md](documentacion/SEGUIMIENTO.md) y [HOJA_RUTA_1_0.md](documentacion/HOJA_RUTA_1_0.md). Las 13 propuestas deportivas se conectan al escritor existente con registro experimental separado, sin alterar los 22 objetivos. No repetir el ensayo de 184 PA ni reinstalar. Primero `VALIDAR_BETA_DEPORTIVA_NATIVA.cmd`; solo con PASS y autorización explícita, `PROBAR_BETA_DEPORTIVA_NATIVA.cmd`. No hay prueba real de esta integración aún. Producción deshabilitada.

---

# Inicio actual · beta deportiva supervisada

Ejecuta **PROBAR_BETA_DEPORTIVA.cmd** para recalcular la muestra del Girona. Para usar dos copias anuales, consulta [la guía de la beta deportiva](documentacion/BETA_DEPORTIVA_SUPERVISADA.md). Las instrucciones inferiores documentan hitos anteriores.

# Continuación vigente: registro de checkpoints exactos

Base 3398b3d, 981 pruebas Python. Leer `documentacion/REGISTRO_CHECKPOINT_EXACTO_1_0.md` y `documentacion/HOJA_RUTA_1_0.md`. Alta explícita de descendientes de población idéntica; consulta candidata por evento, sin autorizar evaluación ambigua o escritura. No instalar este paquete ni repetir pruebas de identificación. Priorizar alcance de divisiones y estadísticas y agrupar futuras pruebas Windows. Los 22 objetivos y estados acordados se mantienen.

---

# Continuación vigente: reinicio real y estadísticas archivadas

Leer `documentacion/REINICIO_REAL_ESTADISTICAS_1_0.md` y `documentacion/HOJA_RUTA_1_0.md`. Prueba A2 -> A3 y A2 -> A4 superada 9/9; replay real con snapshot reconstruido 9/9. No repetir ni instalar; falta contrastar log existente y pantallas Girona 2028. No autorizar escrituras.

---

# Continuación vigente: fases y prueba controlada de reinicio

Leer `documentacion/FASES_PERIODOS_Y_REINICIO.md` y `documentacion/HOJA_RUTA_1_0.md` antes de continuar. 864 pruebas Python; pendiente recibir dos guardados nuevos de la prueba A2 -> A3 y A2 -> A4. No instalar este ZIP, repetir escrituras anteriores ni promover la palabra opaca a identificador verificado.

---

# Continuación actual: ancla de continuidad correlacionada

Leer el último apartado de `documentacion/OBSERVADOR_GUARDADOS_1_0.md`. Base eceeca7 verificada; 813 pruebas Python (11 nuevas). No se instala ni se habilita el escritor. Los objetivos 14 y 15 siguen parciales.

---

# Continuación actual: correlación del cursor con la sesión (código offline)

Leer el último apartado de `documentacion/OBSERVADOR_GUARDADOS_1_0.md` y `evidencia/correlacion_sesion_20261202/ENTORNO_PRUEBAS.md`. Base 796df1d verificada; 802 pruebas unitarias Python (7 nuevas), 17 Rust anteriores. C# sin compilar, no desplegado. No repetir A/A2/B, Girona, ni instalar por ahora. Cursor correlacionado no prueba identidad o ascendencia nativa. Escritor de producción deshabilitado.

---

# Continuación actual: observación de nombres validada

Leer el último apartado de `documentacion/OBSERVADOR_GUARDADOS_1_0.md`. Secuencia real A/A2/B y B no registrada comprobadas. 795 pruebas Python; diagnóstico de candidato de nombre integrado en Python, aún no desplegado. No repetir prueba ni instalar por ahora. Identidad y ascendencia nativas no verificadas; escritor de producción deshabilitado.

---

# Continuación actual: observador diagnóstico de guardados

Leer `documentacion/OBSERVADOR_GUARDADOS_1_0.md`. 759 pruebas Python, 17 Rust previas. Metadatos de siete DLL analizados sin ejecutarlas. Solo una nueva prueba opt-in de eventos en Windows; no ejecutar escritor, no avanzar fecha ni sobrescribir guardados. Las DLL de FM no se distribuyen.

---

# Continuación actual: evidencia de identidad API de Windows

Leer `documentacion/IDENTIDAD_API_WINDOWS.md`. Actualizador eaece85 validado en Austria; informe API y auditoría de siete guardados conservados. No reinstalar ni repetir pruebas. Siguiente paso: inspección estática de bibliotecas interop generadas, sin ejecutar sus métodos. No hay identidad nativa verificada ni autorización de escritura.

---

# Continuación actual: alcance robusto y diagnóstico de identidad API

Leer `documentacion/ALCANCE_ROBUSTO_IDENTIDAD_API.md`. 750 Python, 17 Rust previas. Actualización reversible acumulada pendiente de Windows: `ACTUALIZAR_MENU_BETA.cmd`, no reinstalar; confirmar solo lectura y obtener `wdp_identidad_api.json` de FM. No ejecutar escritor ni repetir Girona.

---

# Continuación actual: vínculo de copia y actualizador reversible

Leer `documentacion/VINCULO_COPIA_ACTUALIZADOR_1_0.md`. 725 pruebas Python. Registro de resultado experimental ligado a la carrera; actualizador de solo lectura preparado y no desplegado. No repetir Girona/Austria inicial ni instalar por ahora. No habilitar escrituras automáticas.

---

# Continuación actual: continuidad observada y alcance inicial

Leer `documentacion/CONTINUIDAD_ALCANCE_INICIAL.md`. 698 pruebas Python; catálogo offline A/B/C. La sugerencia de padre no es alta automática; perfiles explícitos, escrituras desautorizadas. No reinstalar ni repetir Girona.

---

# Continuación actual: automatización de preflight y control de ciclos

Leer `documentacion/AUTOMATIZACION_PREFLIGHT_1_0.md`. Menú 15032df instalado y reconocido en Austria. 674 pruebas Python; nueva conexión nativa no desplegada. No ejecutar otro instalador ni prueba de escritura.

---

# Continuación actual: identificación y menú candidato 1.0

Leer `documentacion/MENU_CANDIDATA_1_0.md`. Austria registrada y reconocida; no repetir alta ni Girona. Corrección offline de A/B/C, calendario y fuente de interfaz. 642 pruebas Python y 17 Rust previas (sin cambios Rust). PREPARAR_MENU_BETA.cmd solo prepara, no instala. No habilitar escrituras automáticas.

---

# Continuación actual: candidata universal supervisada

Leer primero `documentacion/BETA_UNIVERSAL_SUPERVISADA.md`. El ensayo fijo de Girona 5f64d6f ya se verificó con archivos reales: no repetirlo. La nueva vía de copia aún requiere compilación Windows y prueba con otra carrera; no es instalador ni versión automática.

---

# Última continuación: candidata técnica WDP 1.0 en copia

Leer `documentacion/CANDIDATA_BETA_COPIA.md`. Ejecutar exclusivamente `PROBAR_CANDIDATA_BETA.cmd` para la prueba nueva en Windows. No es una beta para jugar ni un instalador. No realizar escrituras en carreras reales.

# WDP — traspaso a ChatGPT Work
Fecha de traspaso: 1 de diciembre de 2026. Punto de partida: v0.9.82.
Este paquete es un espacio de desarrollo y archivo, NO una nueva versión del mod ni un instalador que haya que ejecutar. No reinstalar el mod por abrir este paquete.

## Decisión actual de alcance
Incluir ligas masculinas seleccionadas, jugables y solo visualizables. Ver `documentacion/ALCANCE_SELECCIONADO.md` y el último apartado de `documentacion/SEGUIMIENTO.md`. El paquete sigue siendo código de desarrollo, no instalador.

## Inicio
1. Extraer todo el ZIP a una única carpeta local, por ejemplo `C:\WDP_Desarrollo`. No extraer encima de Steam ni de la carpeta de ensayos existente.
2. En la app de escritorio de ChatGPT, elegir ChatGPT > Work; abrir la carpeta local del paquete o iniciar Work dentro del proyecto Aitor y proporcionar esa carpeta, si la opción está disponible. Conceder únicamente los permisos necesarios. Work web puede recibir el ZIP, pero no accede directamente al FM de Windows.
3. Enviar el texto de `PROMPT_WORK.txt`. Leer primero `documentacion/TRASPASO_TECNICO.md` y `documentacion/ARCHIVOS_LOCALES.md`.
4. Mantener la carpeta de desarrollo como única fuente de cambios. Iniciar Git local después de comprobar el inventario; no publicar repositorios ni subir guardados a terceros. Las entregas, evidencias originales y ZIP históricos son referencias inmutables.
5. Primera tarea: reproducir y corregir el fallo real de v0.9.82, no volver a probar las escrituras de 184 futbolistas. El diagnóstico 0982 está preparado pero todavía no se ha recibido su informe.

## Mapa de carpetas
- `codigo/menu_0982/`: instantánea extraída del menú Python más reciente, con pruebas; su puente coincide byte a byte con la entrega 0982. Es el punto de partida para depurar el menú.
- `codigo/menu_0978_referencia/`: referencia del menú previo para comparar y ejecutar regresiones.
- `codigo/base_0949/`: fuentes C# y Python, proyecto del menú estable, pruebas y wheel del lector.
- `codigo/motor_y_escritores/`: instantánea acumulada de motor y código de experimentos 0969–0981 (incluye Rust y variantes). Es un árbol de regresión, no una carpeta de instalación. El punto de entrada antiguo del lote se encuentra bloqueado deliberadamente en 0981.
- `codigo/diagnostico_actual/`: herramienta de diagnóstico 0982 (solo lectura).
- `entregas/v0982/`: distribución 0982 exacta expandida, instalador y manifiesto, logs históricos. No cambiar las huellas para saltarse validaciones.
- `historico_zip/`: ZIP disponibles, sin modificar, desde los antecedentes hasta 0982 y diagnóstico.
- `evidencia/`: informes JSON y logs originales, y logs de las nuevas regresiones realizadas durante el traspaso. Los informes pueden contener rutas locales, nombres de archivos y datos del juego. No compartir públicamente.
- `dependencias/`: wheel fmsave 0.14.10 original y su extracción para regresiones; no sustituir automáticamente la biblioteca de Windows.
- `documentacion/`: estado, decisiones, activos locales y procedimiento de pruebas.
- `INVENTARIO_SHA256.json`: huellas del contenido del paquete (excluye el propio inventario).

El paquete no contiene FM27, guardados .fm, bases SQLite reales ni EXE compilados por el usuario. Esos activos siguen en el PC del usuario. No se garantiza que Work tenga acceso a todos ellos; solicitar permisos puntuales. Los ZIP históricos no se ejecutan indiscriminadamente.

## Decisiones posteriores
Usar el HEAD del repositorio y las últimas entradas de SEGUIMIENTO.md. Alcance: ligas masculinas seleccionadas, jugables y visualizables. Fecha común por defecto: 20 de junio del calendario FM, sin exigir cierre oficial. Ver documentacion/ALCANCE_SELECCIONADO.md y documentacion/FECHA_ANUAL.md. No instalar directamente este árbol de desarrollo.

## Última continuación
El contrato anual de escritura y antiduplicados de laboratorio está en `documentacion/TRANSACCION_ANUAL.md`. No es una integración real del escritor ni una distribución instalable. Usar el HEAD y no repetir los ensayos históricos.

## Menú candidato reversible
Ver `documentacion/INSTALACION_MENU_BETA.md`. `INSTALAR_MENU_BETA.cmd` compila y, solo con autorización expresa, instala exclusivamente el menú candidato de solo lectura. `RESTAURAR_MENU_BETA.cmd` revierte la DLL sin sustituir el registro. No habilita el escritor ni convierte el proyecto en beta de producción.

## Diagnóstico de recuperación anual
Ver `documentacion/RECUPERACION_ANUAL_1_0.md`. No instalar ni ejecutar el escritor; la herramienta nueva solo compara evidencias de una reserva de copia. Hoja de ruta oficial: `documentacion/HOJA_RUTA_1_0.md`.

### Última evidencia: contraste de interfaz y nombres nuevos
Continuar desde `documentacion/CONTRASTE_UI_Y_NOMBRE_NUEVO_1_0.md`, no repetir A3/A4 ni el contraste de los tres jugadores. 903 pruebas Python; se requiere validación Windows de la evidencia estructural separada y desglose brasileño si disponible. No habilitar escritura ni instalar en silencio. Hoja de ruta original de 22 objetivos en `documentacion/HOJA_RUTA_1_0.md`.

### Última continuación vigente: diagnóstico automático
Leer `documentacion/DIAGNOSTICO_AUTOMATICO_1_0.md` y usar HEAD. 943 pruebas Python, recopilación integrada offline. Cancelada la prueba aislada A5. No instalar todavía; agrupar cambios y futuras validaciones en una única intervención con `WDP_DIAGNOSTICO.zip`. Mantener la hoja de ruta original y el bloqueo de escrituras.

### Última continuación vigente: filtro por nombre y ruta
Leer `documentacion/FILTRO_NOMBRE_RUTA_1_0.md` y `documentacion/HOJA_RUTA_1_0.md`. 973 pruebas Python. Nombre prioriza el análisis; ruta y SHA distinguen versiones, UUID candidato mantiene carrera. Guardado normal diagnosticado con dos observaciones. No instalar ni repetir pruebas aisladas. Seguir por bloques, con escritura bloqueada.

### Última continuación vigente: alcance y ventana anual
Usar HEAD y leer `documentacion/ALCANCE_VENTANA_ANUAL_1_0.md`. 998 pruebas Python; corregida cobertura mínima por niveles candidatos y diagnóstico de tres rutas estadísticas con guardados reales. Posponer bloque 14/15/18 hasta casi el final; avanzar 16/17 y luego 19/20. Mantener escrituras bloqueadas y agrupar pruebas Windows; no instalar este árbol.

### Última continuación vigente: rendimiento oficial global
Usar HEAD, `documentacion/RENDIMIENTO_OFICIAL_1_0.md` y hoja de ruta. 1025 pruebas Python. Las divisiones seleccionan población; evaluar todas las competiciones oficiales de clubes, excluyendo amistosos y duplicidades. No aplicar el límite de jornadas de liga al rendimiento global. Siguiente: adaptar contrato de entrada del motor, cobertura y ventana anual; mantener escritura bloqueada e identidad definitiva pospuesta. No instalar este árbol ni repetir pruebas manuales aisladas.

Avance actual: motor de rendimiento oficial, `documentacion/MOTOR_RENDIMIENTO_OFICIAL_1_0.md`. Previsualización PA-only aislada, 230 jugadores evaluados offline; no instalar esta ruta ni activar escrituras. Conserva los 22 objetivos y la prioridad de alcance/estadísticas y automatización antes de cerrar identidad.

### Última continuación vigente: continuidad deportiva oficial
Usar HEAD y `documentacion/CONTINUIDAD_OFICIAL_1_0.md`. 1.072 pruebas Python. El usuario acuerda sumar estadísticas oficiales de todos los clubes dentro de la ventana anual y reducir PA por falta real de continuidad; conservar CA. Agregador y previsualización aislados, umbrales provisionales, sin atribución real de etapas ni disponibilidad aún. Priorizar extracción real y conexión de estadísticas/automatización; no instalar ni habilitar escrituras. Mantener los 22 objetivos originales y 14/15/18 pospuestos.

Regresión de esta actualización: 1.115/1.115 pruebas Python superadas en Linux; Rust no ejecutado. Ver `evidencia/copia_deportiva_en_games/`.

### Última continuación: alcance estructural y escalado estadístico (base remota 291ac84)
Leer `documentacion/ALCANCE_ESTRUCTURAL_Y_ESCALADO.md`, `SEGUIMIENTO.md` y `HOJA_RUTA_1_0.md`. Windows validó la previa genérica. Se añaden controles de integridad de calendario, cobertura de países/profundidad y optimización de índices estadísticos; 185 pruebas específicas Linux PASS (9 nuevas). Girona archivado: 4 referencias estructurales, 13 países, 17 niveles candidatos; no alcance universal. Priorizar mapeo de divisiones y cobertura estadística, incluyendo formatos partidos y traspasos; no repetir ciclo Girona 2028, no instalar ni escribir en partidas. 22 objetivos y estados 13/8/1 sin cambios.

### Última continuación: niveles declarados y fases de división (base remota 81cf629)
Leer `documentacion/NIVELES_Y_FASES_DIVISION.md`, `SEGUIMIENTO.md` y `HOJA_RUTA_1_0.md`. Windows validó alcance estructural. Nueva delimitación supervisada de fase regular multietapa con contraste de fixtures, y auditoría exacta histórica de 17 referencias/12 niveles declarados/8 países (8 referencias sin ID). La selección automática genérica continúa conservadora; 207 pruebas específicas Linux PASS (11 nuevas). No cambiar fórmulas ni permisos; continuar niveles/grupos y estadísticas de traspasos. 22 objetivos y 13/8/1 intactos. No repetir Girona 2028.

### Última continuación: referencias de grupos sin ID y movilidad (base Windows b1000da)
Leer `documentacion/GRUPOS_SIN_ID_Y_MOVILIDAD.md`, `SEGUIMIENTO.md` y `HOJA_RUTA_1_0.md`. Validación Windows de niveles/fases correcta. Ocho referencias declaradas sin ID reconocidas por perfiles de clubes/calendario en el catálogo histórico, no prueba universal. Nueva comparación entre catálogos de solo lectura y secuencias fechadas parciales de actividad por club; 456 cambios de equipo, 367 con actividad en varios clubes en históricos, 11 con minutos fechados, cero etapas anuales completas acreditadas. 264 pruebas específicas Linux PASS, 17 nuevas. Continuar extracción/cobertura efectiva, no repetir ciclo deportivo Girona 2028, no instalar ni escribir. Los 22 objetivos y 13/8/1 intactos.

### Última continuación: partidos fechados y cobertura (base Windows 4b6aa68)
Leer `documentacion/PARTIDOS_FECHADOS_Y_COBERTURA.md`, `SEGUIMIENTO.md` y `HOJA_RUTA_1_0.md`. Windows validó grupos y movilidad. Nuevo diagnóstico `auditar_partidos_fechados.py` reconstruye filas retenidas por fecha, rival y referencia de competición/fase, con separación de categorías no clasificadas; usa la muestra archivada de identidades y 20 pares referencia-temporada declarados (19 referencias, incluyendo Austria y Brasil). 279 pruebas específicas Linux PASS (15 nuevas). Validar Windows y leer únicamente el Girona 2028 original por SHA exacto, sin abrir FM, sin escribir ni crear guardados. Enviar informe JSON, no la partida. No sumar acumulados ni presumir cobertura completa. 22 objetivos y estados 13/8/1 intactos.

### Última continuación: contraste real de partidos y acumulados (03/12/2026)
Leer `documentacion/CONTRASTE_PARTIDOS_Y_ACUMULADOS.md`, `SEGUIMIENTO.md` y `HOJA_RUTA_1_0.md`. Informe Windows Girona original recibido y archivado comprimido con SHA exacto. 1.052 apariciones/114 UID; 969 en enero–junio 2028. 57 jugadores comunes con acumulados: 3 igualdades de contadores de liga, 54 parciales, 26.890/84.727 minutos; cero excesos. 178 filas sin clasificar (94 ambos slots principales, 84 otros); 3 móviles con varios clubes. Nuevo contraste offline separa fuentes y categorías, nunca autoriza PA; 288 pruebas específicas Linux PASS (9 nuevas). Validar Windows sin volver a leer partida. Siguiente: clasificación por evidencia y etapas mediante acumulados disjuntos, no repetir escritor ni instalar. 22 objetivos y 13/8/1 intactos.


## Componentes residentes sin ancla de producción (03/12/2026)

Tras la comparación real de ramas, A→descendiente devuelve RESIDENT_ANCESTOR_PATH_CORROBORATED_ONLY. A/B pasa de MISSING_OBSERVED_CONTENT a UNANCHORED_COMPONENT_ONLY tras cargar B; auditor de carga B devuelve SOURCE_NOT_ANCHORED_OR_CONFLICT. El contenido existe en el grafo, pero no queda demostrado su recibo de LOAD ni una carrera nativa independiente. Cuatro informes originales archivados comprimidos. Nuevo auditor `auditar_componentes_residentes.py`: valida recibos automáticos, raíz única y aristas corroboradas sin exigir ancla registrada, calcula espacio de identidad provisional a partir del SHA de raíz observada, no une por población o palabra. Puede cambiar si se descubre un ancestro anterior; no es UUID nativo ni permanente. 106 pruebas específicas Linux PASS (13 nuevas, incluye SQLite temporal intacto). Pendiente comprobación del registro real de B, sin repetir carga o guardado. No cambia producción, instalación ni escritor. Ver `documentacion/COMPONENTES_RESIDENTES_SIN_ANCLA.md`. 22 objetivos y 13/8/1 intactos.


## Caminos observados con aristas antiguas pendientes (03/12/2026)

Informe real `WDP_COMPONENTES_AB_20261203_144838.json`: B tiene LOAD automático persistente (componente unitario, sin ancla registrada); A queda bloqueada por la arista antigua `302141e5… → 66d2d477…`, distinta del descendiente con recarga corroborada `1d44d96e…`. Resultado global COMPONENT_EVIDENCE_INCOMPLETE. El auditor mantiene la política estricta del componente completo y añade `requested_root_path` y `path_comparison`, que comprueban solo el camino solicitado después de validar topología y recibos. Las aristas sin recibo permanecen enumeradas; una arista pendiente en el camino solicitado, conflictos de recibo, ciclos o padres múltiples bloquean la comparación. Dos raíces observadas distintas no prueban independencia nativa; no se asigna padre, checkpoint ni identidad permanente ni se autoriza producción. 111 pruebas específicas Linux PASS (5 nuevas). Pendiente comparar A/B y A/descendiente en SQLite Windows sin nuevas cargas. No se ha recibido el segundo informe COMPONENTES_CONTINUIDAD anterior. 22 objetivos y 13/8/1 intactos.

## Cola anual comprobada y conexión con el motor deportivo (03/12/2026)

Windows: informe original `WDP_COLA_ANUAL_LOCAL_20261203_154947.json`, SHA256 `5c5d383dab253c2395ae36c25f1d1ec71fe27ce05b1bde63bbc88ec918a5e3e4`, archivado sin modificación en `evidencia/cola_anual_local_windows_20261203/cola_anual_local.json.gz`. Las tres referencias conservan UUID (A y descendiente iguales, B distinto), `LOCAL_ANNUAL_NOT_DUE`, fecha 13/07/2026 y próxima evaluación 20/06/2027. Se valida la migración de la copia SQLite antes de la fecha; no se demuestra ejecución anual real ni duplicados tras alcanzar fecha. La base instalada sigue en la versión anterior hasta despliegue agrupado autorizado.

Se amplía **la herramienta existente** `previsualizar_ciclo_deportivo.py`, no se añade otro auditor. Nuevo modo local: lee el grafo persistente y SQLite local v2, verifica UUID y camino exacto, candidato anual más reciente, fechas y hashes, localiza opcionalmente un ancestro anual disponible por las rutas observadas en la misma carpeta, e invoca el motor oficial sin exigir alta de producción. Revalida el registro y las huellas después del cálculo. 12 pruebas nuevas, 192 específicas Linux PASS (incluye reproducción de las capturas archivadas Girona: 230 evaluados, 13 subidas, 0 bajadas; grafo y cola de esa reproducción sintéticos, no nueva prueba nativa). No cambia el modo registrado, fórmula PA, política 20 de junio, menú instalado ni escritor. Solo previsualización, no acredita que el año esté sin aplicar, no genera plan nativo ni autoriza escritura.

Limitación funcional: A/B empiezan 13/07/2026; 20/06/2027 queda a 342 días. El motor actual exige 365–366 días y datos completos de ventana. El nuevo modo devuelve `BLOCKED_ANNUAL_WINDOW` explícitamente, no cambia fecha ni simula datos. Prioridad: resolver disponibilidad de ventana inicial y alcance estadístico, integrar la previa en el coordinador anual y probar una copia autorizada una sola vez. No repetir pruebas de A/B anteriores a fecha. Se mantienen los 22 objetivos y la contabilización documentada: 13/22 (59,1%), 8 parciales, 1 pendiente. El 68,2% sería 15/22; la hoja de ruta de la base disponible ya marca 13 hechos, no se acredita un cierre histórico de 14/15. No sustituir objetivos por indicadores de pruebas.

## Primera temporada corta y conversión deportiva compartida (03/12/2026)

Base Windows `0592501` (192 pruebas PASS, sincronizado). El ciclo local admite una primera ventana corta solo cuando puede analizar una temporada completa estrictamente interior y no hay actividad inicial/archivada relevante; resto de casos retenidos. Se comparte la conversión de objetivos PA con el ensayo nativo sin generar un plan autorizado. 255 pruebas específicas Linux PASS (nueve nuevas); 13 subidas (+37) en reproducción archivada Girona, CA intacto. Regresión general: 1.400/1.402; dos errores por dependencia `backports.zstd` ausente, Rust no ejecutado. No se modifica la instalación ni los guardados y producción sigue bloqueada. Próximo: integración con coordinador anual y prueba agrupada sobre copia autorizada. 22 objetivos y 13/8/1 intactos (59,1%). Ver `documentacion/PRIMERA_TEMPORADA_Y_PROPUESTAS_PA.md` y `evidencia/primera_temporada_20261203/`.

## Integración del coordinador deportivo con el contrato nativo (03/12/2026)

Windows `abad5f3`: 255 pruebas PASS y main sincronizada según captura. El coordinador existente admite el motor oficial con perfil confirmado en el flujo registrado de copia supervisada (`--official`) y un recorrido local observado de preflight de solo lectura (`--observed`), sin admitir UUID local en producción. 335 pruebas específicas Linux PASS, 6 nuevas; reproducción Girona conserva 13 propuestas (+37 PA, CA intacto), con recibos, sesión y persistencia simulados. Sin nueva escritura real, ejecución Rust, regresión general ni instalación. Ver `documentacion/COORDINADOR_DEPORTIVO_NATIVO.md`. Siguiente hito funcional: un ciclo completo en copia autorizada y conexión residente, sin repetir ensayos A/B. 13/22 (59,1%), 8 parciales y 1 pendiente; no se acreditan cierres adicionales.

### Prioridad actual: Beta Personal 0.1

Leer `documentacion/BETA_PERSONAL_0_1.md`. Validar en Windows y configurar una
carrera real con sus ligas jugables. Control único `WDP_BETA_PERSONAL.cmd`.
No repetir ensayos Girona/A/B ni escribir en originales. La beta personal es
supervisada; no confundir con WDP 1.0 universal.

## Beta Personal Zaragoza — alcance inicial (03/12/2026)

Guardado inicial real recibido y leído sin modificarlo: 150.984 registros,
12 países masculinos jugables según capturas, 21 niveles, 26 grupos candidatos,
482 clubes, 8.820 partidos programados. Seis ligas femeninas Solo ver excluidas.
El perfil personal explícito permite cotejar los ocho grupos sin ID por
composición y calendario de la primera temporada corta, incluido Zaragoza
(ref 6027); no convierte referencias locales en IDs nativos ni concede escritura.
199 pruebas Python específicas PASS, 15 nuevas; final sintético, Rust y ciclo
real pendientes. Ver `documentacion/BETA_PERSONAL_ZARAGOZA.md`. Próximo paso:
alta y configuración del archivo exacto en Windows tras compilar; jugar solo
tras confirmar alcance, conservar origen. 22 objetivos y 13/8/1 intactos.
