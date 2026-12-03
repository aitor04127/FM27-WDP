# Observación automática de identidad multifactor

## Evidencia y propósito

La transición real A registrada por el operador (remoto b8e68a7) produjo dos nodos, una arista observada y dos referencias contextuales. Ver `evidencia/observacion_automatica_20261203/TRANSICION_WINDOWS.md`. No se repite LOAD/SAVE ni escritor. La clasificación poblacional conserva seis/siete alternativas.

## Auditoría persistente

`auditar_ascendencia_observada.py --local-observations --persistent-only --identity-report ORIGEN.json --identity-report DESTINO.json --output RUTA_NUEVA.json` exige el SQLite observado; lo abre solo lectura, copia temporal y no abre el ZIP. `observations=0` en esta modalidad significa cero observaciones reproyectadas, no que se haya perdido el grafo. Contrastar nodos/aristas/referencias con la prueba previa. El nuevo campo `recorded_evidence` conserva una corroboración histórica separada: SHA seleccionado por el multifactor, recibo de captura, perfil por digest/fecha/palabra, y para SAVE arista de padre único con run/secuencia del cursor completado. LOAD contrasta recibo y perfil persistido, sin probar de nuevo el evento nativo. No es una selección de padre/checkpoint de producción; los campos `selected_parent` y `selected_checkpoint` siguen nulos. Si falta coincidencia o hay conflictos, no se presenta corroboración. Todos los permisos falsos. No se eliminan fuentes originales.

## Integración fuente del menú (no instalada)

Se reutiliza `capture_multifactor` desde `AutomaticObservationRecorder`, mismo almacén aislado `%LOCALAPPDATA%/WDP/identidad_observada`, lock compartido con CLI y mismos controles de sesión/cursor, nombre, cobertura completa, perfil y frescura. En la rama ambigua se reutiliza el asesor ya calculado; para un checkpoint registrado exacto se pide asesor únicamente si hay evento apto y activación. La proyección del gate registrado al lector de nombres es temporal, solo para diagnóstico; no altera el gate real. Cursor exitoso deduplicado en memoria y persistencia idempotente por el recorder. Sin intervención en planificación anual, registro de producción o escritor. Un fallo de captura local no abre la puerta del menú.

Activación explícita pendiente de despliegue autorizado: marcador `automatic_observation.enabled` con contenido ASCII `WDP_OBSERVED_IDENTITY_V1` en la carpeta aislada. Por defecto desactivada. No crear marcador ni desplegar todavía; preparar actualización reversible y verificar menú con autorización del operador. La rotación del ZIP no elimina el grafo SQLite. No se ha probado aún el servicio residente real ni su latencia/eventos entre reinicios.

138 pruebas específicas PASS en Linux (54 CLI + 84 menú; 11 nuevas), última regresión completa anterior 1.213. Sin Rust/C# nuevos. Estados oficiales 13 completos, 8 parciales, 1 pendiente. Identidad nativa, ascendencia nativa, registro y escritura de producción siguen pendientes.
