# Observación automática de identidad multifactor

## Evidencia y propósito

La transición real A registrada por el operador (remoto b8e68a7) produjo dos nodos, una arista observada y dos referencias contextuales. Ver `evidencia/observacion_automatica_20261203/TRANSICION_WINDOWS.md`. No se repite LOAD/SAVE ni escritor. La clasificación poblacional conserva seis/siete alternativas.

## Auditoría persistente

`auditar_ascendencia_observada.py --local-observations --persistent-only --identity-report ORIGEN.json --identity-report DESTINO.json --output RUTA_NUEVA.json` exige el SQLite observado; lo abre solo lectura, copia temporal y no abre el ZIP. `observations=0` en esta modalidad significa cero observaciones reproyectadas, no que se haya perdido el grafo. Contrastar nodos/aristas/referencias con la prueba previa. El nuevo campo `recorded_evidence` conserva una corroboración histórica separada: SHA seleccionado por el multifactor, recibo de captura, perfil por digest/fecha/palabra, y para SAVE arista de padre único con run/secuencia del cursor completado. LOAD contrasta recibo y perfil persistido, sin probar de nuevo el evento nativo. No es una selección de padre/checkpoint de producción; los campos `selected_parent` y `selected_checkpoint` siguen nulos. Si falta coincidencia o hay conflictos, no se presenta corroboración. Todos los permisos falsos. No se eliminan fuentes originales.

## Integración fuente del menú (no instalada)

Se reutiliza `capture_multifactor` desde `AutomaticObservationRecorder`, mismo almacén aislado `%LOCALAPPDATA%/WDP/identidad_observada`, lock compartido con CLI y mismos controles de sesión/cursor, nombre, cobertura completa, perfil y frescura. En la rama ambigua se reutiliza el asesor ya calculado; para un checkpoint registrado exacto se pide asesor únicamente si hay evento apto y activación. La proyección del gate registrado al lector de nombres es temporal, solo para diagnóstico; no altera el gate real. Cursor exitoso deduplicado en memoria y persistencia idempotente por el recorder. Sin intervención en planificación anual, registro de producción o escritor. Un fallo de captura local no abre la puerta del menú.

Activación explícita pendiente de despliegue autorizado: marcador `automatic_observation.enabled` con contenido ASCII `WDP_OBSERVED_IDENTITY_V1` en la carpeta aislada. Por defecto desactivada. No crear marcador ni desplegar todavía; preparar actualización reversible y verificar menú con autorización del operador. La rotación del ZIP no elimina el grafo SQLite. No se ha probado aún el servicio residente real ni su latencia/eventos entre reinicios.

138 pruebas específicas PASS en Linux (54 CLI + 84 menú; 11 nuevas), última regresión completa anterior 1.213. Sin Rust/C# nuevos. Estados oficiales 13 completos, 8 parciales, 1 pendiente. Identidad nativa, ascendencia nativa, registro y escritura de producción siguen pendientes.

## Despliegue reversible preparado (03/12/2026)

La auditoría Windows muestra `RECORDED_SAVE_PARENT_CANDIDATE_ONLY` para el SAVE 42, padre y destino corroborados, permisos falsos. Ver `evidencia/despliegue_observacion_20261203/PERSISTENCIA_WINDOWS.md`. No repetir transición manual.

Con FM totalmente cerrado, después de autorización del operador, ejecutar `python -B actualizar_menu_beta.py --observe-save-events`; confirmar `ACTUALIZAR MENU` y exigir `MENU_UPGRADE_INSTALLED_READ_ONLY`. Reutiliza backup/recibo, validación de build, compilación del menú y preflight exclusivamente de lectura; no modifica los .fm. Si falla/cancela, no activar. El observador de eventos queda vinculado a la DLL actual. Después `python -B gestionar_captura_automatica.py enable`, confirmar `ACTIVAR OBSERVACION`. El nuevo comando verifica el árbol instalado mediante recibo, las huellas de todas las fuentes del candidato actual, preflight de solo lectura y marcador de eventos para la DLL actual; crea solamente el marcador opt-in aislado, no toca bases ni guardados. Debe devolver `AUTOMATIC_OBSERVATION_ENABLED`. La captura actual requiere cobertura completa para registrar automáticamente; Girona con 811 sin decodificar no es una prueba positiva adecuada.

Para validar sin repetir el SAVE anterior: abrir FM, cargar `WDP_MODO_A.fm` (no guardar ni avanzar), abrir WDP > Temporada. Buscar en `wdp_0978_etapas.log` una nueva entrada `automatic_observation` con `OBSERVATION_RECORDED` o `OBSERVATION_ALREADY_RECORDED`. Ejecutar auditoría persistente offline sin `--record-observation` para no confundir captura residente con CLI. El recuento de nodos/aristas puede no crecer al cargar un SHA ya observado. Si falta la traza, diagnosticar sin registrar manualmente. Cerrar FM y volver a cargar una vez más solo si se requiere comprobar otro proceso/reinicio. No habilitar producción.

Para desactivar: cerrar FM, `python -B gestionar_captura_automatica.py disable`, confirmar `DESACTIVAR OBSERVACION`; conserva SQLite y ZIP. Para restaurar menú: desactivar primero, luego `python -B actualizar_menu_beta.py --restore`, confirmar `RESTAURAR ACTUALIZACION`. El marcador de eventos del actualizador está ligado a la DLL; si la DLL restaurada es distinta, su marcador no será válido (no forzar). Mantener recibos y evidencias.

32 pruebas específicas en Linux (6 nuevas), sin compilación/deploy Windows ni nueva regresión completa. Estados oficiales 13/8/1 intactos.

## Captura residente validada y candidato de cobertura parcial (03/12/2026)

La captura del operador confirma `MENU_MULTIFACTOR_READ_ONLY`, PID 29160, loads=1, LOAD de A, una captura automática; se conserva el grafo de dos nodos y una arista desde SQLite. Ver `evidencia/identidad_parcial_20261203/CAPTURA_RESIDENTE_WINDOWS.md`. No repetir A ni el escritor.

Se incorpora una salida diagnóstica separada `MULTIFACTOR_PARTIAL_FILE_CANDIDATE_ONLY` para un LOAD fresco y correlacionado con nombre único, SHA, contexto de disco validado y puerta poblacional existente (al menos 95% de población contrastada, faltantes exclusivamente indecodificables, sin incertidumbres). Se preserva `file_candidate=null`, sin selección de checkpoint/padre, registro de observaciones o escritura. Se publica `partial_file_candidate` y cobertura explícita; el evento pierde vigencia al cambiar cursor/sesión o caducar. No se admite SAVE parcial ni se altera la captura completa. No convierte los 811 indecodificables del Girona en coincidencias.

111 pruebas del menú PASS (7 nuevas); 60 CLI/empaquetado/activación, 58 sin error y 2 errores de dependencia `backports.zstd` en Linux 3.13. Sin nueva regresión general ni compilación nativa; validar grupos en Windows 3.14. Probar solo CLI de lectura sobre el resultado Girona ya existente con LOAD fresco, sin `--record-observation`, sin guardar o desplegar. La cobertura parcial aún no permite introducir relaciones en SQLite ni producción. Los 22 objetivos y estados 13/8/1 permanecen.

## Persistencia aislada de LOAD parcial (03/12/2026)

Windows `c4dca6f`: Girona resultado deportivo reconoce SHA parcial esperado, 63.516/64.327, 811 indecodificables, 51,4 s, sin errores de contexto y todos los permisos falsos. Evidencia en `evidencia/persistencia_identidad_parcial_20261203/GIRONA_WINDOWS.md`. No repetir clasificación ni escritor.

El recopilador existente `capture_multifactor` conserva ahora los LOAD parciales en `wdp_identidad_parcial.sqlite3`, separado físicamente del grafo `wdp_linaje_observado.sqlite3`, del ZIP y del registro de producción. Revalida el evento de nombre y cobertura, perfil de disco, sesión/cursor/fecha, permisos estrictamente falsos y frescura antes y dentro del lock común; deduplicación por digest del recibo. El menú opt-in reutiliza el mismo recorrido y traza `PARTIAL_OBSERVATION_RECORDED` o `PARTIAL_OBSERVATION_ALREADY_RECORDED`. No cambia la puerta de escritura, no registra SAVE parcial, no crea nodos/aristas, no usa esos recibos como anclas y no interpreta faltantes como coincidencias. La evidencia histórica parcial sigue siendo candidata, no prueba de identidad. Si el perfil o evento no coincide, no registra.

Validar grupos Python en Windows. Con FM cerrado, actualizar menú de forma reversible y confirmar activación (procedimiento anterior), cargar el resultado Girona existente una vez para probar la nueva captura residente, sin guardar ni avanzar. Consultar solo lectura `partial_load` y comprobar el SHA, cobertura, origen `MENU_MULTIFACTOR_READ_ONLY`, evento LOAD de la sesión nueva y permisos falsos. No ejecutar el escritor ni repetir la captura CLI. La captura automática de SAVE completo, la optimización del rendimiento, la identidad permanente y la integración anual de producción siguen pendientes. 116/116 menú (5 nuevas), 83/85 grupo raíz por dos errores de dependencia Linux; sin regresión completa nueva. Los 22 objetivos y 13/8/1 se mantienen.


## Captura parcial residente validada

Windows base 523cd50: una captura `MENU_MULTIFACTOR_READ_ONLY`, SHA resultado Girona, 63.516/64.327, 811 sin decodificar, LOAD PID 19364, cero escrituras. Se da por superada esta prueba sin promover identidad nativa. Ver `evidencia/calendario_candidato_20261203/CAPTURA_PARCIAL_WINDOWS.md`. No repetir carga ni escritor. Se puede consultar el recibo en solo lectura para el calendario condicionado: `CALENDARIO_IDENTIDAD_CANDIDATA.md`.


## Procedencia durable y prueba de continuidad agrupada

Los nuevos recibos completos quedan en `observed_receipt` del mismo almacén observado, con digest de perfil y cursor, diferenciando captura CLI/residente. La auditoría `auditar_continuidad_residente.py` permite verificar una transición residente y recarga entre procesos sin replay ZIP. Ver `CONTINUIDAD_RESIDENTE_PERSISTENTE.md`; no cambia la puerta de producción ni convierte la ascendencia candidata en prueba nativa.
