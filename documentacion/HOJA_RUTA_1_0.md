# Hoja de ruta WDP 1.0
Estados de seguimiento acordados con el usuario (no certificación de producción).

| Nº | Objetivo | Estado |
|---|---|---|
| 1 | Motor de potencial dinámico | Hecho |
| 2 | Escritor nativo de PA | Hecho |
| 3 | Conservación del CA | Hecho |
| 4 | Persistencia real en copia | Hecho |
| 5 | Registro independiente de carreras | Hecho |
| 6 | Calendario anual | Hecho |
| 7 | Menú integrado | Hecho |
| 8 | Actualizador reversible | Hecho |
| 9 | Detección real de carga y guardado | Hecho |
| 10 | Control de notificaciones duplicadas | Hecho |
| 11 | Comparación de guardados derivados | Hecho |
| 12 | Reconocimiento de nombres mediante eventos | Hecho |
| 13 | Separación de carreras A y B | Hecho |
| 14 | Identificador interno permanente | Parcial |
| 15 | Ascendencia automática de guardados | Parcial |
| 16 | Detección universal de divisiones | Parcial |
| 17 | Generalización estadística | Parcial |
| 18 | Registro definitivo de producción | Parcial |
| 19 | Guardado y recuperación automáticos | Parcial |
| 20 | Escritor completamente automático | Parcial |
| 21 | Instalador definitivo | Parcial |
| 22 | WDP 1.0 Beta universal jugable | Pendiente |

Avance actual: diagnóstico de continuidad correlacionado (14/15). No sustituye una identidad nativa ni habilita escrituras. No requiere instalar el paquete.

Avance posterior: diagnóstico de recuperación anual de una reserva de copia (19), sin guardado automático, restauración ni reintento. Los 13 objetivos hechos, 8 parciales y 1 pendiente no cambian. Ver `RECUPERACION_ANUAL_1_0.md`.

Avance de evidencia real (14–16): 10 archivos, 9 contenidos SHA distintos, 4 palabras candidatas de carrera. Girona mantiene la palabra a lo largo de 366 días; las dos capturas de eventos A/A2 tienen la misma segunda palabra pero distinta huella. No se acredita ascendencia por esos campos. Ambos Girona contienen 13 configuraciones masculinas y 5 femeninas; Brasil y Austria requieren resolver atribución temporal y tablas. Ver `GUARDADOS_REALES_1_0.md`. Estados sin cambio.

Avance de fases y períodos (16/17): 294 grupos candidatos en dos capturas; fase regular y dos mitades de Austria separadas de tres encuentros adicionales; 367 encuentros de Brasil estrictamente dentro de la ventana 2027–2028. No acreditar estadísticas individuales ni selección exacta. Comprobador controlado de reinicio (14/15) listo; pendiente nueva evidencia manual, sin instalación. Ver `FASES_PERIODOS_Y_REINICIO.md`. 864 pruebas Python; estados sin cambio.

Avance reinicio real (14/15) y estadísticas (17): 9/9 criterios controlados; A2/A3/A4 conservan candidato y 15.941 jugadores; replay 9/9 con registro temporal. Identidad candidata integrada como evidencia de solo lectura y en alta explícita, no padre ni permiso. Sondeo histórico real: 44 filas comunes idénticas, 17 coincidencias actual/archivo, cinco filas brasileñas exceden 38 apariciones. Próximas evidencias de interfaz y log existente, sin instalación. Ver `REINICIO_REAL_ESTADISTICAS_1_0.md`. Estados sin cambio.

Regresión de este avance: 881 pruebas Python superadas.

Avance de contraste UI y nombres nuevos (14–17): 18 configuraciones y 4 filas de 3 jugadores contrastadas; 17 niveles masculinos. 49 eventos/7 ejecuciones, 16 operaciones completas, 10 espejos, A2 reconocido en 4 reinicios y nuevos destinos sin nombre. Se añade evidencia estructural aislada (C# sin compilar) y cálculo de acumulados candidatos para 12 filas brasileñas, sin atribución de competición ni autorización. 903 pruebas Python. Estados sin cambio. Ver `CONTRASTE_UI_Y_NOMBRE_NUEVO_1_0.md`.

Avance de nombre nuevo real (12/14/15): observador estructural validado en Windows; 61 eventos en 8 ejecuciones, último LOAD A2 → SAVE nombre nuevo → LOAD B, tres nombres cotejados, B con 15.938 jugadores y SHA/cursor coincidentes. Se integra la evidencia estructural en la sugerencia de solo lectura bajo cursor y estructura estrictos, 915 pruebas Python. Pendiente cotejar el archivo nuevo; no alta automática ni escritura. Estados sin cambio. Ver `NOMBRE_NUEVO_REAL_1_0.md`.

Avance de pareja de guardado real (14/15): nuevo archivo leído íntegramente, 15.941 jugadores coinciden con A2 y A3; SHA distinto y dos palabras iguales a A3. B excluida por 3.763 contradicciones. Correlación diagnóstica LOAD–SAVE con nombres, cursor, población completa, misma palabra y distintos SHA incluso en población ambigua. Replay con datos de disco reales y heartbeat/inventario reconstruidos. 926 pruebas Python. Estados sin cambio. Ver `GUARDADO_NUEVO_Y_PAREJA_1_0.md`.

Avance de diagnóstico automático (14/15/18): recopilador integrado en el menú, ZIP persistente con hasta 24 observaciones, transiciones candidatas contrastadas con inventarios antes/después y secuencia de eventos; no registro de producción ni escritura. 943 pruebas Python. Se cancela la prueba aislada A5 y se agrupan futuras intervenciones. Estados sin cambio. Ver `DIAGNOSTICO_AUTOMATICO_1_0.md`.

Avance de registro observado y perfil contextual (14/15/18): grafo SQLite persistente separado de producción, anclaje candidato por SHA registrada y detección de conflictos. Se incorpora la propuesta de filtros del usuario como comparador offline de perfil: 13 guardados, 78 pares, 65 diferentes, 10 indistinguibles, 2 incompletos y 1 idéntico. Modalidad jugable/visible aún no decodificada universalmente; la coincidencia no autoriza escrituras. Ver `PERFIL_Y_REGISTRO_OBSERVADO_1_0.md`. Estados sin cambio.

Avance de filtro nombre/ruta (14/15/18): prioridad de búsqueda por nombre de evento correlacionado, índice persistente de rutas absolutas con versiones SHA y candidatos UUID, detección de reutilización de ruta y diagnóstico de guardado normal con dos observaciones coherentes. 973 pruebas Python (9 nuevas). No se reduce cobertura ni se autoriza producción. Ver `FILTRO_NOMBRE_RUTA_1_0.md`. Estados sin cambio.

Avance de registro de checkpoint exacto (14/15/18): alta explícita de descendientes con idéntica población y fecha, cobertura completa, palabra del padre compatible y SHA propia; selección por evento correlacionado y consulta candidata del historial de rama. La planificación sigue bloqueada en estados ambiguos. 981 pruebas Python (8 nuevas), replay real con sesión reconstruida, sin alta automática ni validación Windows. Ver `REGISTRO_CHECKPOINT_EXACTO_1_0.md`. Estados sin cambio. No repetir pruebas de identificación aisladas; priorizar alcance/estadísticas y agrupar la futura validación.

Avance de alcance/ventana anual (16/17): cobertura mínima por profundidad candidata en alta/reutilización de perfil y previsualización genérica; 58 acumulados candidatos de 95 claves de tres clubes reales, tres rutas estadísticas según calendario. 998 pruebas Python (17 nuevas). No acredita niveles exactos, cronología individual ni exclusividad de competición. No integrado en propuestas PA, sin escrituras. Identidad/ascendencia/registro definitivo se posponen hasta casi el final por decisión del usuario. Ver `ALCANCE_VENTANA_ANUAL_1_0.md`. Estados sin cambio.

Avance de rendimiento oficial (16/17): el usuario aclara que cuentan todas las competiciones oficiales de clubes. Se incorpora suma liga/copa/continental con total de club como control, excluyendo amistosos, selecciones y acumulados solapados; 58 candidatos de 97 claves de muestra real. El límite de partidos de una liga no es válido como límite de rendimiento global. 1.025 pruebas Python (27 nuevas respecto a 998). No se acredita ventana exacta ni se integra en PA; adaptar contrato del motor antes de producción. Ver `RENDIMIENTO_OFICIAL_1_0.md`. Estados sin cambio; sin intervención manual.

Avance de motor oficial (16/17): contrato estadístico separado y previsualización con fórmulas congeladas, sin límite de jornadas de liga; 48 clubes candidatos, 502 acumulados, 500 vinculados, 395 elegibles, 230 evaluados (13 subidas, 217 sin cambios, CA intacta). 105 evaluados superan 38 partidos oficiales. No conectar al escritor; reducciones retenidas en diagnóstico por evidencia insuficiente. Ver `MOTOR_RENDIMIENTO_OFICIAL_1_0.md`. Estados sin cambio.

Regresión del motor oficial: 1.050 pruebas Python superadas.

Avance de continuidad oficial (17): acumular todas las etapas de clubes de un jugador durante la ventana anual y penalizar la escasa participación real según aclaración del usuario. Agregador y previsualización aislados, 22 pruebas nuevas; auditoría de 421 cambios de equipo con ambos identificadores presentes y 100 casos de pocos minutos retenidos. 1.072 pruebas Python. Umbrales de penalización provisionales; no acreditadas aún extracción de etapas exactas, disponibilidad e historial. Ver `CONTINUIDAD_OFICIAL_1_0.md`. Estados sin cambio, sin prueba manual.

Beta deportiva supervisada (16/17): lectura anual reproducible de dos copias con divisiones declaradas, contraste de minutos parciales por partidos fechados y motivos de retención por jugador vinculado. Ver BETA_DEPORTIVA_SUPERVISADA.md. La validación no certifica el escritor, la ascendencia automática ni la beta universal jugable.

Integración de los objetivos 18 y 20: las 13 propuestas del Girona pasan por la transacción anual simulada y se bloquean al intentar repetir el ciclo tras reabrir el registro. Ambos objetivos siguen parciales. La persistencia nativa en copia del objetivo 4 ya cuenta con evidencia independiente. Ver el último apartado de SEGUIMIENTO.md.


Integración deportiva nativa supervisada (18/19/20, base 70acf34): plan de 13 PA enlazado al escritor nativo existente, preflight, reserva y diario de copia separados, auditoría y recarga previstas, bloqueo de repetición probado en simulación. La población completa se ancla a la evidencia previa sin repetir el ensayo de 184 PA. No hay compilación nueva ni ejecución real en Windows; los 22 objetivos y sus estados no cambian. Ver `BETA_DEPORTIVA_NATIVA.md`.


Corrección del preflight deportivo (base a48ba97): rechazo temprano del checkpoint, fecha y ciclo, con verificación posterior conservada. 37 pruebas específicas y 1.095 Python en Linux; la prueba Windows anterior se detuvo con 34/35 antes de Cargo. Validación Windows pendiente, ninguna escritura real nueva. Los 22 objetivos y estados permanecen intactos.


Diagnóstico poblacional (14/15/20, base dfc1217): PASS Windows comunicado por el usuario; REGISTRY_CONFLICT antes del ensayo deportivo. Se mantienen los 22 objetivos y estados. Se prepara contraste de campos con plan histórico autenticado; no se modifica la política de identificación ni se habilita el escritor.


Corrección acotada de identidad para el ensayo deportivo (14/15/18/20): el contraste real autenticado demuestra que 64.325/64.327 jugadores coinciden exactamente y solo difiere `name` en los UID 2002100857/2002120123. Se valida una proyección temporal con los nombres históricos de esos dos UID, manteniendo igualdad de todos los demás campos y la identificación única de disco; contrato de escritura de la copia usa filas reales. Se mantiene la política estricta general y no se modifica SQLite ni menú instalado. 47 pruebas específicas Python; Windows/Rust y ensayo real pendientes. Los 22 objetivos y sus estados no cambian.

Regresión de esta corrección: 1.105/1.105 pruebas Python, incluidas las específicas y el diagnóstico anterior que ahora forma parte de `validar_release.py`. Ver `evidencia/correccion_nombres_girona_2028/`.


Lectura deportiva acotada (14/15/20, base f16bd8a): reutilización del lector aislado existente, progreso y traza por archivo, tiempos de cabecera/decodificación acotados, sin omitir candidatos ni permitir escrituras ante incertidumbre. 52 pruebas específicas; 1.110 Python totales. Rendimiento real, caché persistente, identificación universal y ensayo real pendientes. No se añaden ni cierran objetivos: se conservan los 22 y sus estados.

Adaptación de rutas deportivas (18/19/20): Windows completó el filtro de guardados y creó la copia, pero el operador tuvo que moverla para cargarla; bloqueo previo a escritura por ruta ausente. Copia y resultado exclusivos ahora directamente en games, pruebas/diario/reserva permanecen en AppData. Recuperación explícita y limitada del aborto sin escritura. 57 pruebas específicas Python; nueva validación Rust Windows y persistencia pendientes. Se conservan los 22 objetivos y sus estados.

Regresión de esta actualización: 1.115/1.115 pruebas Python superadas en Linux; Rust no ejecutado. Ver `evidencia/copia_deportiva_en_games/`.


**Evidencia 03/12/2026:** escritura real de las 13 propuestas y verificación viva observadas; `HELD_PENDING_PERSISTENCE` por sintaxis de ruta. Recuperación específica sin repetir escritor, pendiente de auditoría en Windows. Sin cambio de los 22 estados.


Evidencia Windows 03/12/2026: 13 PA persistidos en disco (+37, cero CA detectados; 811 jugadores sin decodificar). Recuperación de recarga previa explícita preparada (71 pruebas específicas Python), pendiente de verificar población viva y cierre experimental en Windows. Los 22 objetivos y estados se conservan; identidad nativa y producción no autorizadas.


Evidencia Windows 03/12/2026: diagnóstico tras recarga (plan 4, vivo 6) acredita los 64.327 UID, 13 PA persistidos (+37), cero discrepancias de CA/PA/nacimiento esperados y estabilidad entre lecturas. El ciclo experimental sigue retenido, pendiente de recibo y bloqueo definitivo; se prepara recuperación con contador explícito y estabilidad acotada (78 pruebas específicas). No se cierran ni añaden objetivos; identidad universal y producción no demostradas.

Evidencia Windows 03/12/2026: copia deportiva Girona 2028 verificada tras recarga, 13 PA (+37), cero cambios CA detectados, originales y copia base intactos, ciclo experimental duplicado bloqueado. `native_save_identity_verified=false`, `production_eligible=false`, `applied=false`; no equivale a cerrar 18/19/20 de producción. Nueva etapa 14/15: identificador general de candidatos, referencias que toleran únicamente el nombre corto y asociación por palabra de disco anclada a SHA registrados; integración diagnóstica en menú fuente. 34 pruebas nuevas y 1.170 Python de regresión. No se modifica la puerta original ni se elige padre; Windows, persistencia de referencias y prueba nativa de identidad/ascendencia pendientes. Ver `IDENTIFICACION_AUTOMATICA_CARRERAS.md`. Se mantienen los 22 objetivos y los 13 hechos, 8 parciales y 1 pendiente.

Avance Windows (14/15): CLI real devuelve la carrera candidata Girona para el resultado deportivo no registrado, cuatro anclas compatibles, cero conflictos de metadatos y cero escrituras. Validación de solo lectura, no identidad nativa ni padre demostrado. Control siguiente A/B con guardados existentes. Estados sin cambio. Ver `IDENTIFICACION_AUTOMATICA_CARRERAS.md`.


Avance 14/15: control B en Windows separado de carreras registradas; A inconcluso por discrepancia de captura. Diagnóstico explícito de campos y reintento acotado sin relajar puerta. 43 pruebas específicas/empaquetado/menú, 8 nuevas. Última regresión completa 1.170. Estados 13/8/1 intactos; identidad permanente, ascendencia y producción pendientes.


**Avance 14/15/18 (03/12/2026):** A reconocida como candidata distinta de Girona; seis SHA compatibles impiden identificar padre por población. Se añade auditoría de ascendencia observada con el registro persistente y los informes existentes, solo lectura y sin selección/autorización. 99 pruebas específicas PASS. Falta contraste real del grafo y prueba de identidad/ascendencia nativa; estados 13/8/1 intactos. Ver `AUDITORIA_ASCENDENCIA_OBSERVADA.md`.


Avance 12/14/15/16/18 (03/12/2026): motor multifactor de solo lectura conectado a CLI y menú fuente, nombre observado y cursor, SHA, puerta poblacional, palabra candidata, fecha, club, configuración contextual y anclas. 1.203 Python PASS (15 nuevas), sin selección de padre ni alta/escritura; modalidad viva y persistencia de referencias pendientes. Los 22 objetivos y 13/8/1 se conservan. Ver `IDENTIFICACION_MULTIFACTOR.md`.


Avance 12/14/15/18 (03/12/2026): A multifactor validada en Windows, seis candidatos poblacionales → una sugerencia de archivo; 48,9 s. Captura CLI optativa al registro observado existente con perfiles por SHA y SQLite separado; auditoría de copia temporal, diez pruebas nuevas, 1.213 Python PASS. Pendiente transición real, despliegue, identidad/ascendencia nativa, registro de producción. No cambia ninguno de los 22 objetivos ni los estados 13/8/1. Ver `IDENTIDAD_OBSERVADA_PERSISTENTE.md`.


Avance 12/14/15/18 (03/12/2026): transición Windows observada A con dos nodos, una arista candidata y dos perfiles persistentes. Auditoría sin replay ZIP y corroboración de evento/perfil; captura automática opt-in integrada en fuente de menú, no desplegada. 138 pruebas específicas (11 nuevas) PASS; 1.213 última regresión general. Pendientes validación SQLite en Windows, despliegue autorizado y prueba de captura residente, identidad/ascendencia nativa y producción. Los 22 objetivos y estados 13/8/1 no cambian. Ver `OBSERVACION_AUTOMATICA_IDENTIDAD.md`.

Avance 12/14/15/18/21 (03/12/2026): auditoría Windows recupera padre observado candidato del SAVE de A; se prepara despliegue reversible reutilizando actualizador y nuevo gestor de activación comprobada/desactivación de captura residente. 32 pruebas específicas Linux, 6 nuevas. Pendientes autorización del operador, compilación Windows y captura residente; no identidad ni ascendencia nativa, registro de producción ni escritura automática. 22 objetivos y estados 13/8/1 intactos.

Avance 12/14/15/18/21 (03/12/2026): carga A capturada por menú real tras reinicio, PID 29160, loads=1, un LOAD automático y grafo anterior conservado. Nuevo candidato diagnóstico de cobertura parcial sin alta ni aristas, 111 pruebas menú PASS (7 nuevas), 2 errores de dependencia en 60 pruebas CLI Linux. Pendiente Windows, captura residente SAVE y cobertura parcial persistente, identificación/ascendencia nativa y producción. Los 22 objetivos y estados 13/8/1 se conservan.


Avance 12/14/15/18/21 (03/12/2026): Girona Windows c4dca6f valida identificación multifactor parcial (63.516/64.327, 51,4 s, sin permisos). Se incorpora persistencia de recibos LOAD parciales en SQLite aislado, sin grafo ni producción; captura residente fuente pendiente de despliegue autorizado. 116 pruebas menú PASS, 5 nuevas, 83/85 raíz (2 errores dependencia Linux). No repetir escritor. Pendientes captura parcial residente, SAVE completo automático, optimización, identidad/ascendencia nativa y producción. Los 22 objetivos y 13/8/1 se mantienen. Ver `OBSERVACION_AUTOMATICA_IDENTIDAD.md`.


Avance 14/15/18 (03/12/2026, base 523cd50): captura LOAD parcial residente validada en Girona; se conecta identidad candidata con calendario anual condicionado, sin seleccionar padre, reservar ni habilitar escritura. Auditoría offline del recibo existente y optimización de lectura contextual (un índice, dos SHA). Diez pruebas nuevas; validación Windows y latencia real pendientes. Estados 13/8/1 sin cambio. Ver `CALENDARIO_IDENTIDAD_CANDIDATA.md`.

Avance (6/18/19/20): calendario candidato Girona validado Windows `b1e1c24`; auditoría offline del ciclo experimental cruza SHA exacto y recibo `COPY_VERIFIED`, distingue ramas y reservas pendientes, sin importar aplicaciones a producción. 101 pruebas específicas PASS (8 nuevas). Pendiente comprobación del registro experimental real y previsualización anual genérica sin escrituras. No repetir Girona 2028. 22 objetivos, 13 hechos/8 parciales/1 pendiente sin cambio.

Avance 6/16/17/18/20 (03/12/2026, base ae17b16): recibo exacto Girona 2028 reconocido Windows, duplicado experimental bloqueado. Previsualización deportiva genérica offline de pareja registrada, fecha anual e historial previo, reutilizando motor oficial y filtros; selección automática estructural conservadora y supervisada alternativa. 128 pruebas específicas PASS (14 nuevas); pendientes validación Windows y pareja real diferente, cobertura estadística universal, identidad/ascendencia nativa y producción. No cambia ninguno de los 22 objetivos ni los estados 13/8/1. Ver `CICLO_DEPORTIVO_GENERICO.md`.

Avance 16/17/20: prueba de regresión histórica Windows fallida (60/61); ajuste exclusivo de la comparación del residual diagnóstico finito, tolerancia absoluta 1e-12, no modifica decisiones ni el motor. 130 pruebas específicas Linux PASS (2 nuevas). Validación Windows pendiente. Estados 13/8/1 intactos.

Avance 16/17 (03/12/2026, base remota 291ac84): validación deportiva genérica Windows superada. Alcance estructural reforzado y cobertura por país/profundidad; 4 referencias candidatas para 13 países y 17 niveles mínimos en datos archivados Girona, sin acreditar nivel/modalidad. Indexación de acumulados por club y año con mismos resultados históricos. 185 pruebas específicas PASS Linux (9 nuevas); pendiente Windows, mapeo exacto de niveles y formatos complejos, cobertura individual y producción. Los 22 objetivos y estados 13/8/1 permanecen. Ver `ALCANCE_ESTRUCTURAL_Y_ESCALADO.md`.

Avance 16/17 (03/12/2026, base 81cf629): validación Windows de alcance y estadísticas superada; se delimita la fase regular en selección explícita multietapa y se cruza el alcance declarado histórico (17 referencias, 12 niveles, 8 países, 8 refs sin ID). No selección automática universal ni cobertura individual nueva acreditada. 207 pruebas específicas Linux PASS (11 nuevas); pendiente Windows y generalización entre guardados. Los 22 objetivos y estados 13/8/1 permanecen. Ver `NIVELES_Y_FASES_DIVISION.md`.

Avance 16/17 (03/12/2026, base Windows b1000da): niveles/fases validados en Windows. Perfiles de 8 grupos históricos declarados sin ID, reconocidos en catálogo mediante club UID, contexto y tabla; comparación entre catálogos candidata, sin selección universal. Auditoría de 456 cambios de equipo (367 con actividad multiclub en filas archivadas, 11 con minutos fechados, cero etapas anuales verificadas) y secuencias parciales de club. 264 pruebas específicas Linux PASS, 17 nuevas. Pendientes extracción/cronología/cobertura real de movilidad y ligas; no nueva regresión general, Windows ni producción. No cambia ninguno de los 22 objetivos ni los estados 13/8/1. Ver `GRUPOS_SIN_ID_Y_MOVILIDAD.md`.

Avance (16/17) tras validación Windows de grupos/movilidad: extracción fechada candidata con resolución por referencia de fase/competición, fecha y rival, contadores y motivos de retención, actividad por club de la muestra histórica. 279 pruebas específicas Linux PASS (15 nuevas); pendiente lectura real Windows, clasificación de copas/continental y cobertura anual efectiva. No se generan propuestas desde estas filas ni se altera la evaluación existente. Ver `PARTIDOS_FECHADOS_Y_COBERTURA.md`. 22 objetivos y estados 13/8/1 conservados.

Avance de contraste real de partidos y acumulados (17): informe Girona Windows archivado, 1.052 apariciones/114 UID, 969 en enero–junio 2028; 57 jugadores cotejados con acumulados previos, 3 igualdades de contadores de liga y 54 parciales, 26.890/84.727 minutos. 178 filas sin clasificar, 3 móviles multiclub. Contraste auxiliar separado de acumulados y sin escrituras. 288 pruebas específicas Linux PASS (9 nuevas). No acredita cobertura universal, categorías oficiales ni etapas anuales completas; priorizar fuentes disjuntas por club/temporada y clasificación corroborada. Ver `CONTRASTE_PARTIDOS_Y_ACUMULADOS.md`. Estados sin cambio: 13/8/1.


Avance de movilidad y calendario por perfil (16/17): Windows validó contraste real (`1db52ad`). Diagnóstico de 959 grupos UID/club/equipo, 456 cambios de equipo, 280 calendarios candidatos adicionales por perfiles del mismo par (233 sin ID); 49 acumulados positivos, 38 jugadores y 11 multiclub, sin totales anuales completos. 299 pruebas específicas Linux PASS (11 nuevas). Ver `ACUMULADOS_MOVILIDAD_Y_CALENDARIO.md`. No se modifica la selección universal ni se habilita el escritor. Pendientes: continuidad de etapas y cobertura, formatos complejos, categorías oficiales y producción. Los 22 objetivos y 13/8/1 permanecen.


Avance 14/15 (03/12/2026, base Windows 282ffb7): acumulados validados. Recibos de procedencia completa persistentes en SQLite observado y auditor de continuidad residente LOAD/SAVE/recarga en otro proceso; CLI no cuenta como captura residente, parcial aislada, sin promoción de producción. 469 pruebas Linux PASS, 13 nuevas. Pendiente ensayo agrupado Windows tras despliegue autorizado; no prueba identidad/ascendencia nativa universal. Ver `CONTINUIDAD_RESIDENTE_PERSISTENTE.md`. Los 22 objetivos y 13/8/1 no cambian.


Corrección de validación 14/15 (03/12/2026): Windows 58/58 raíz, 410/411 menú por cierre tardío de SQLite temporal de una prueba; cierre explícito anterior a borrado, sin relajar pruebas. 469/469 específicas Linux tras corrección. Ensayo residente real sigue pendiente; 22 objetivos y 13/8/1 intactos.


Avance 14/15: 469 pruebas Windows superadas. LOAD A automático corroborado; primer SAVE con `.fm.fm`, segundo con nombre correcto sigue `DESTINATION_PARENT_NOT_CORROBORATED`. Destino `WDP_CONTINUIDAD_20261203_125032.fm` leído, ausente de SQLite, sin recibo/arista. No repetir guardado. Leer `documentacion/BLOQUEO_GUARDADO_RESIDENTE.md`; corrección del indicador SAVE independiente del padre y nuevo auditor retrospectivo offline de ambos ZIP, eventos y SQLite existente. 103 pruebas específicas Linux PASS (4 nuevas). Pendiente informe real y causa exacta. Sin cambiar TTL, permisos, menú o escritor. 22 objetivos, 13/8/1 intactos.


Avance 14/15: prueba limpia real reproduce dos SAVE, el segundo sin nombre. Se separa captura temprana de bytes por evento del análisis de población y se amplía caché acotada. Evidencia aislada, no equivale a identidad ni arista verificada; 426 menú y 82 específicas Linux PASS (15 nuevas, solapadas). Validación real Windows y unión con ascendencia pendientes. Ver `CAPTURA_SAVE_TEMPRANA.md`. 22 objetivos y estados 13/8/1 intactos.


## Enlace de evidencia SAVE temprana (03/12/2026)

Base Windows `80b593b`: 82/82 específicas y 426/426 menú superadas. Recibo temprano ahora vinculado al hash de la secuencia y heartbeat; auditor combinado de LOAD residente, SAVE temprano, población posterior y recarga independiente. 12 pruebas nuevas, 147 específicas y 426 menú Linux PASS (solapadas). No elige padre, no promueve arista ni autoriza escritura; requiere observaciones archivadas. Pendiente validar captura temprana real tras despliegue autorizado y resolver SAVE posterior ambiguo. Ver `documentacion/ENLACE_SAVE_TEMPRANO.md`. 22 objetivos y 13/8/1 intactos.


## Continuidad residente real tras reinicio (03/12/2026, Windows d4f11f3)

Windows: 147 pruebas específicas y 426 del menú PASS (conjuntos solapados). Menú actualizado y observación activada. Ensayo WDP_MODO_A.fm → WDP_CAPTURA_TEMPRANA_01.fm: un recibo temprano, 15.941 jugadores, sin SAVE posterior conflictivo; auditor residente confirma LOAD, SAVE, padre observado y recarga tras reinicio (PID 29648 → 4076, SHA y perfil del destino iguales). Resultado RESIDENT_TRANSITION_AND_RESTART_CORROBORATED_ONLY, registro persistente sin replay del ZIP. Evidencias originales en `evidencia/continuidad_real_windows_20261203/`. No equivale a identidad/ascendencia nativa, no verifica bytes del origen en el instante de carga ni autoriza registro de producción o escritura. Siguiente: validar separación de carreras independientes y ramas con evidencias existentes; resolver identidad permanente generalizable antes de cerrar 14/15. No repetir este ensayo. 22 objetivos y 13/8/1 intactos.


## Comparación de ramas residentes (03/12/2026)

Base Windows `b0cb4bf`: cinco pruebas de evidencia PASS, repositorio limpio. Comparador de SHA exactos por caminos con recibos residentes, distingue ramas hermanas y anclas distintas sin unir componentes por población o palabra. Refuerzo de recarga: mismo digest de perfil SAVE/LOAD. 13 pruebas nuevas, 93 específicas y 426 menú Linux PASS (solapadas). Reconstrucción del informe Windows archivado y SQLite temporal; sin nueva prueba nativa ni autorización. Ver `documentacion/RAMAS_RESIDENTES.md`. Próxima comprobación: consulta del SQLite real sin nuevos guardados. 22 objetivos y 13/8/1 intactos.


## Componentes residentes sin ancla de producción (03/12/2026)

Tras la comparación real de ramas, A→descendiente devuelve RESIDENT_ANCESTOR_PATH_CORROBORATED_ONLY. A/B pasa de MISSING_OBSERVED_CONTENT a UNANCHORED_COMPONENT_ONLY tras cargar B; auditor de carga B devuelve SOURCE_NOT_ANCHORED_OR_CONFLICT. El contenido existe en el grafo, pero no queda demostrado su recibo de LOAD ni una carrera nativa independiente. Cuatro informes originales archivados comprimidos. Nuevo auditor `auditar_componentes_residentes.py`: valida recibos automáticos, raíz única y aristas corroboradas sin exigir ancla registrada, calcula espacio de identidad provisional a partir del SHA de raíz observada, no une por población o palabra. Puede cambiar si se descubre un ancestro anterior; no es UUID nativo ni permanente. 106 pruebas específicas Linux PASS (13 nuevas, incluye SQLite temporal intacto). Pendiente comprobación del registro real de B, sin repetir carga o guardado. No cambia producción, instalación ni escritor. Ver `documentacion/COMPONENTES_RESIDENTES_SIN_ANCLA.md`. 22 objetivos y 13/8/1 intactos.


## Caminos observados con aristas antiguas pendientes (03/12/2026)

Informe real `WDP_COMPONENTES_AB_20261203_144838.json`: B tiene LOAD automático persistente (componente unitario, sin ancla registrada); A queda bloqueada por la arista antigua `302141e5… → 66d2d477…`, distinta del descendiente con recarga corroborada `1d44d96e…`. Resultado global COMPONENT_EVIDENCE_INCOMPLETE. El auditor mantiene la política estricta del componente completo y añade `requested_root_path` y `path_comparison`, que comprueban solo el camino solicitado después de validar topología y recibos. Las aristas sin recibo permanecen enumeradas; una arista pendiente en el camino solicitado, conflictos de recibo, ciclos o padres múltiples bloquean la comparación. Dos raíces observadas distintas no prueban independencia nativa; no se asigna padre, checkpoint ni identidad permanente ni se autoriza producción. 111 pruebas específicas Linux PASS (5 nuevas). Pendiente comparar A/B y A/descendiente en SQLite Windows sin nuevas cargas. No se ha recibido el segundo informe COMPONENTES_CONTINUIDAD anterior. 22 objetivos y 13/8/1 intactos.


## Identidad local observada y calendario condicional (03/12/2026)

Windows confirma DISTINCT_CORROBORATED_OBSERVED_ROOT_PATHS_ONLY para A/B y SAME_CORROBORATED_OBSERVED_ROOT_PATHS_ONLY para A/descendiente; ambos mantienen COMPONENT_EVIDENCE_INCOMPLETE por la arista antigua sin corroborar. Los dos informes y COMPONENTES_CONTINUIDAD se archivan. Nueva CLI `auditar_identidad_local.py --persist-local` asigna UUID estable a caminos corroborados en SQLite independiente, bloquea fusiones y conflictos, conserva la primera referencia al descubrir un ancestro anterior y calcula calendario condicional sin reservar ciclos. 137 pruebas específicas Linux PASS (11 nuevas, incluye dos ejecuciones CLI con bases originales temporales intactas). Se incluye en validación release. No hay integración automática residente ni identidad nativa certificada; producción bloqueada, sin cambios de instalación ni partidas. Validar dos ejecuciones Windows offline. Ver `documentacion/IDENTIDAD_LOCAL_OBSERVADA.md`. 22 objetivos y 13/8/1 intactos.


## UUID local en observador residente (03/12/2026)

Windows confirma dos UUID locales distintos y estables en dos ejecuciones: A y su descendiente be02f952-df12-4d8a-81fd-25d8ab2137fa; B 72d429a3-1fef-4dfb-9aec-2f2a97e15dee. Fecha de referencia 13/07/2026, primera evaluación prevista 20/06/2027, aún no alcanzada. Ambos JSON originales archivados con SHA256. El nuevo callback del observador residente, condicionado al marcador de observación automática ya existente, reutiliza `observe_resident` tras una captura completa, comprueba recibo exacto SHA/operación/cursor/sesión, y actualiza exclusivamente el SQLite local con UUID y calendario condicional. Si el destino SAVE no tiene LOAD corroborado, se mantiene pendiente hasta recarga; no se altera el criterio. Fallos locales aislados en el log, sin cambiar el gate ni autorizar producción. El paquete del menú incorpora los cuatro módulos compartidos desde la raíz, sin duplicar implementación. 175 pruebas específicas y 426 menú Linux PASS (solapadas; 6 nuevas). Falta desplegar con autorización y validar un LOAD real con `automatic_local_identity` sin nuevos guardados. Identidad nativa, ramas múltiples y registro aplicado de producción pendientes; 22 objetivos y 13/8/1 intactos. Ver `UUID_RESIDENTE_AUTOMATICO.md`.


## Cola anual local (03/12/2026)

Windows `c8cd656`: captura de PowerShell confirma menú actualizado, observación automática y evento `automatic_local_identity` para B (PID 16420, utc 1796308878, SHA f2bf5da6…, UUID 72d429a3-1fef-4dfb-9aec-2f2a97e15dee reutilizado, fecha 13/07/2026, siguiente ciclo 20/06/2027 no alcanzado). Repositorio limpio/sincronizado. Evidencia visual, no se dispone del log original de esta sesión. Nuevo registro de candidatos anuales pendientes en el SQLite de UUID: migración transaccional v1→v2, una fila por UUID/año, actualización solo por descendiente corroborado, revisión de otras ramas, años anteriores y cambios de fecha anual. Se usa el observador existente y se registra `annual_candidate`; comprobación de sesión antes de commit. No es registro aplicado ni reserva de producción, no ejecuta motor ni escritor. 8 pruebas nuevas, 183 específicas y 426 menú Linux PASS (solapadas). Validar en Windows sobre copia SQLite de identidad, sin migrar la base activa ni reinstalar todavía. Las fechas alcanzadas son sintéticas; A/B reales aún no llegan al ciclo. 22 objetivos y 13/8/1 intactos. Ver `documentacion/COLA_ANUAL_LOCAL.md`.

## Cola anual comprobada y conexión con el motor deportivo (03/12/2026)

Windows: informe original `WDP_COLA_ANUAL_LOCAL_20261203_154947.json`, SHA256 `5c5d383dab253c2395ae36c25f1d1ec71fe27ce05b1bde63bbc88ec918a5e3e4`, archivado sin modificación en `evidencia/cola_anual_local_windows_20261203/cola_anual_local.json.gz`. Las tres referencias conservan UUID (A y descendiente iguales, B distinto), `LOCAL_ANNUAL_NOT_DUE`, fecha 13/07/2026 y próxima evaluación 20/06/2027. Se valida la migración de la copia SQLite antes de la fecha; no se demuestra ejecución anual real ni duplicados tras alcanzar fecha. La base instalada sigue en la versión anterior hasta despliegue agrupado autorizado.

Se amplía **la herramienta existente** `previsualizar_ciclo_deportivo.py`, no se añade otro auditor. Nuevo modo local: lee el grafo persistente y SQLite local v2, verifica UUID y camino exacto, candidato anual más reciente, fechas y hashes, localiza opcionalmente un ancestro anual disponible por las rutas observadas en la misma carpeta, e invoca el motor oficial sin exigir alta de producción. Revalida el registro y las huellas después del cálculo. 12 pruebas nuevas, 192 específicas Linux PASS (incluye reproducción de las capturas archivadas Girona: 230 evaluados, 13 subidas, 0 bajadas; grafo y cola de esa reproducción sintéticos, no nueva prueba nativa). No cambia el modo registrado, fórmula PA, política 20 de junio, menú instalado ni escritor. Solo previsualización, no acredita que el año esté sin aplicar, no genera plan nativo ni autoriza escritura.

Limitación funcional: A/B empiezan 13/07/2026; 20/06/2027 queda a 342 días. El motor actual exige 365–366 días y datos completos de ventana. El nuevo modo devuelve `BLOCKED_ANNUAL_WINDOW` explícitamente, no cambia fecha ni simula datos. Prioridad: resolver disponibilidad de ventana inicial y alcance estadístico, integrar la previa en el coordinador anual y probar una copia autorizada una sola vez. No repetir pruebas de A/B anteriores a fecha. Se mantienen los 22 objetivos y la contabilización documentada: 13/22 (59,1%), 8 parciales, 1 pendiente. El 68,2% sería 15/22; la hoja de ruta de la base disponible ya marca 13 hechos, no se acredita un cierre histórico de 14/15. No sustituir objetivos por indicadores de pruebas.

## Primera temporada corta y conversión deportiva compartida (03/12/2026)

Windows `0592501`: 192 pruebas específicas PASS según captura, commit sincronizado. Se amplía la previsualización anual local con contrato inicial de temporada completa dentro de una ventana corta, sin actividad oficial inicial o archivada relevante, y se comparte el conversor de propuestas PA con el ensayo del escritor nativo. No se altera el contrato anual posterior ni las fórmulas o umbrales. Reproducción Girona conserva 13 subidas (+37), CA intacto. 255 específicas Linux PASS; regresión general 1.400/1.402 con dos errores por ausencia de `backports.zstd`, Rust no ejecutado. No se acredita ejecución residente, escritura de producción ni cobertura universal. El caso real A/B de 342 días sigue pendiente de alcanzar fecha; la prueba inicial es sintética. Ver `documentacion/PRIMERA_TEMPORADA_Y_PROPUESTAS_PA.md`. Objetivos 17/18/20 avanzan; 22 objetivos y estados 13/8/1 intactos. Siguiente prioridad: integración funcional en el coordinador anual y una prueba de copia autorizada, sin repetir cargas A/B.

## Integración del coordinador deportivo con el contrato nativo (03/12/2026)

Windows `abad5f3`: 255 pruebas PASS y main sincronizada según captura. El coordinador existente admite el motor oficial con perfil confirmado en el flujo registrado de copia supervisada (`--official`) y un recorrido local observado de preflight de solo lectura (`--observed`), sin admitir UUID local en producción. 335 pruebas específicas Linux PASS, 6 nuevas; reproducción Girona conserva 13 propuestas (+37 PA, CA intacto), con recibos, sesión y persistencia simulados. Sin nueva escritura real, ejecución Rust, regresión general ni instalación. Ver `documentacion/COORDINADOR_DEPORTIVO_NATIVO.md`. Siguiente hito funcional: un ciclo completo en copia autorizada y conexión residente, sin repetir ensayos A/B. 13/22 (59,1%), 8 parciales y 1 pendiente; no se acreditan cierres adicionales.

Hito separado solicitado por el usuario (03/12/2026): **Beta Personal 0.1**,
una carrera y divisiones jugables confirmadas, flujo anual oficial supervisado
con copia en games. No se elimina ningún objetivo de la versión universal.
Ver `BETA_PERSONAL_0_1.md`. Candidata preparada; Windows y ciclo real pendientes.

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
