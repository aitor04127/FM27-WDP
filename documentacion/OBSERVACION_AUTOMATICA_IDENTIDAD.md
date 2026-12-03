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
