# Guardado nuevo real y correlación de pareja LOAD–SAVE
Base 05e1589. Sin instalación, modificaciones de guardados, ni habilitación de escritura.

## Evidencia directa
`evidencia/guardado_nuevo_20261202/poblacion.json`: lectura completa de nuevo guardado, A2, A3 y B con fmsave y adaptador Linux libzstd real. El nuevo SHA es 8ec946c6eae0d511e8dd060972c45cde06fa835beace6dd7f7349d45adce5d75, diferente de A2 y A3; fecha 13/07/2026, palabra candidata 9694864, segunda palabra 3. Los 15.941 jugadores coinciden exactamente con A2 y A3 en UID, nombre, índice, nacimiento, CA y PA. B tiene 3.763 contradicciones y palabra 8212930. Se comprueban hashes antes y después de la lectura. A3 y el nuevo guardado comparten ambas palabras y población pero tienen distinto SHA: no usar el contador como clave de checkpoint ni como prueba de padre. Lector emite UnknownBuildWarning.

## Integración
`eventos_guardado.candidate_hint` añade opcionalmente `observed_save_pair` cuando un LOAD con nombre único inmediatamente precede a un SAVE estructural correlacionado con el cursor activo. Ambos nombres deben resolver a SHA distintos, población completa coincidente y misma palabra candidata válida. Si hay duda, no se emite la pareja; la sugerencia de nombre sigue independiente. No se afirma que el contenido actual del origen sea el contenido leído al cargar. La pareja está anidada en el hint de solo lectura y caduca/revoca con éste; no cambia gates, UUID, altas, permisos, registro o escritor. Replay usa comparaciones de disco reales y log real, pero heartbeat e inventario reconstruidos. 926/926 pruebas Python (11 nuevas); Rust no ejecutado, C# sin cambios.

## Próxima intervención (validación de integración en vivo)
Cerrar FM, extraer fuera de la instalación, ejecutar ACTUALIZAR_OBSERVADOR_GUARDADOS.cmd y confirmar ACTUALIZAR MENU tras validación de la compilación. Cargar A2, sin avanzar, y recoger `menu_estado.json` cuando termine el análisis. Guardar como con nombre inexistente `WDP_PAREJA_A5.fm`, esperar sin cambiar carrera, y recoger `menu_estado.json` nuevo y `wdp_eventos_guardado.jsonl`. El estado puede continuar AMBIGUOUS_SAVED_POPULATION; se espera `event_name_candidate.observed_save_pair`, nunca autorización. Si no aparece, conservar el estado tal cual; no repetir la prueba ni activar escritura. No cargar B de nuevo. El primer estado aporta la observación temporal que faltaba en la prueba anterior. No afirmar prueba nativa de ascendencia hasta demostrar los bytes de origen y registro persistente seguro.

## Hoja de ruta
14/15 avanzan, siguen parciales; 13 hechos, 8 parciales, 1 pendiente. Pendientes las demás condiciones de producción; no declarar beta universal. No se incluyen guardados .fm en el ZIP.
