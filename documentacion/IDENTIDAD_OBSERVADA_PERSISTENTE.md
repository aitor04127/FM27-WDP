# Persistencia de identidad multifactor observada

## Contrato de esta etapa

La sugerencia multifactor está validada en A (6→1). No repetir la identificación de A/B/Girona por sí sola. Se reutilizan `DiagnosticRecorder` (ZIP de observaciones, máximo 24) y `registro_observado` (grafo SQLite persistente). `identificar_carrera_automatica.py --record-observation --output RUTA_NUEVA.json` activa explícitamente el almacenamiento en `%LOCALAPPDATA%/WDP/identidad_observada`; sin la opción conserva su comportamiento de solo lectura. El menú instalado y `carreras.sqlite3` no se modifican. El registro experimental observado no es el registro anual ni el de producción.

La captura solo se admite si el multifactor devuelve `MULTIFACTOR_FILE_CANDIDATE_ONLY`, los permisos son falsos, el nombre se corrobora con cobertura completa y el perfil de disco está ligado a SHA, fecha y palabra candidata. El evento reconstruido debe coincidir con la sesión/cursor, nombre y operación del resultado multifactor, y tener antigüedad ≤180 s. Se conserva el gate e inventario, la traza, el estado diagnóstico de origen CLI y el perfil contextual; no se finge que procedan del menú instalado. Un lock del SO impide dos proyecciones CLI simultáneas. La tabla `observed_context` conserva perfiles por SHA y huella de su contenido incluso tras rotar el ZIP; son referencias históricas, no permisos ni datos vivos. No se fusionan carreras por palabras, nombres o perfiles. Las aristas se generan únicamente por la lógica ya existente: observaciones coherentes LOAD→SAVE sin eventos intermedios, inventarios y sesión, SHA distintos, palabra y fecha compatibles, y conflicto de ramas bloqueado. La producción y el escritor no intervienen. Si falta evento fresco, no se registra observación. La opción no es un servicio automático residente.

## Validación Windows agrupada

1. Cargar `WDP_MODO_A.fm` (no Guardar como), desactivar autoguardado, abrir WDP > Temporada, ejecutar diagnóstico con `--record-observation` inmediatamente tras la carga. Comprobar `observation_recording.status=OBSERVATION_RECORDED` (o ALREADY_RECORDED), operación LOAD y SHA 302141e5… . No es repetir clasificación: ahora se captura y persiste el origen de la transición.
2. Solo si el operador autoriza una nueva copia desechable y el paso 1 es correcto: sin recargar, sin avanzar, usar Guardar como con un nombre exclusivo nuevo dentro de games. No sobrescribir original ni otro archivo. Volver a WDP > Temporada e iniciar inmediatamente otro diagnóstico con `--record-observation`. Exigir operación SAVE y SHA distinto del origen. Si no se correlaciona el evento, no inventar una relación.
3. `python -B auditar_ascendencia_observada.py --local-observations --identity-report ORIGEN.json --identity-report RESULTADO.json --output RUTA_NUEVA.json`. Lee producción y el registro observado en solo lectura y reproyecta en una copia temporal. Buscar 2 nodos, una arista candidata y 2 referencias de contexto en una primera prueba limpia, o el incremento correspondiente si ya existen observaciones. Mantener todos los permisos falsos. Una arista observada no acredita identidad nativa ni el padre real en memoria.

No borrar evidencias, no repetir ensayos de PA. La regresión offline 1.213/1.213 incluye 10 pruebas nuevas, con perfiles archivados y una transición histórica reproducida. Falta prueba real Windows, interpretación de ligas vivas/jugable-visible, persistencia de referencias estrictas de identidad, automatización del recopilador en el menú, despliegue autorizado y registro de producción. Los 22 objetivos se mantienen 13/8/1.


## Resultado real y continuación

La transición A real ha devuelto 2 observaciones, 2 nodos, 1 arista y 2 referencias de contexto, sin permisos de producción. No repetir. Siguiente etapa: `OBSERVACION_AUTOMATICA_IDENTIDAD.md`, auditoría usando exclusivamente SQLite y captura automática opt-in en código fuente del menú, aún no desplegada.
