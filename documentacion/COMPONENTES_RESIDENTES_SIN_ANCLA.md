# Componentes residentes sin ancla


## Componentes residentes sin ancla de producción (03/12/2026)

Tras la comparación real de ramas, A→descendiente devuelve RESIDENT_ANCESTOR_PATH_CORROBORATED_ONLY. A/B pasa de MISSING_OBSERVED_CONTENT a UNANCHORED_COMPONENT_ONLY tras cargar B; auditor de carga B devuelve SOURCE_NOT_ANCHORED_OR_CONFLICT. El contenido existe en el grafo, pero no queda demostrado su recibo de LOAD ni una carrera nativa independiente. Cuatro informes originales archivados comprimidos. Nuevo auditor `auditar_componentes_residentes.py`: valida recibos automáticos, raíz única y aristas corroboradas sin exigir ancla registrada, calcula espacio de identidad provisional a partir del SHA de raíz observada, no une por población o palabra. Puede cambiar si se descubre un ancestro anterior; no es UUID nativo ni permanente. 106 pruebas específicas Linux PASS (13 nuevas, incluye SQLite temporal intacto). Pendiente comprobación del registro real de B, sin repetir carga o guardado. No cambia producción, instalación ni escritor. Ver `documentacion/COMPONENTES_RESIDENTES_SIN_ANCLA.md`. 22 objetivos y 13/8/1 intactos.

## Contrato de salida
- DISTINCT_CORROBORATED_OBSERVED_COMPONENTS_ONLY: dos raíces de contenido distintas y recibos/relaciones válidos; no demuestra que las carreras sean nativamente independientes.
- SAME_CORROBORATED_OBSERVED_COMPONENT_ONLY: raíz observada común.
- COMPONENT_EVIDENCE_INCOMPLETE: inspeccionar left.status y right.status; no completar por similitud.
- RIGHT_AUTOMATIC_LOAD_MISSING: falta un LOAD residente del destino dentro de la ventana solicitada.
- Cualquier conflicto de recibo, raíz o arista bloquea el identificador de componente.
- La referencia de contenido se deriva sin persistir nuevos registros; se reutiliza el SQLite observado en copia temporal. Los auditores de continuidad y ramas ancladas conservan su política.
