# Identificación multifactor adaptativa · primera integración

## Objetivo

Aprovechar los componentes existentes (objetivos 12, 14, 15, 16 y 18) en vez de buscar un único ID opaco como condición suficiente. Diferenciar carrera, archivo/checkpoint candidato y padre. No añadir ni cerrar objetivos: 13 hechos, 8 parciales y 1 pendiente. El ensayo deportivo real del Girona ya fue verificado y no debe repetirse.

## Señales y orden

1. El evento LOAD/SAVE observado permite priorizar el nombre del archivo (hash del basename, no el nombre declarado por el usuario). Requiere evento completo, cursor correlacionado, PID/nonce/contador coincidentes y antigüedad máxima de 180 segundos. Si no está disponible, se continúa sin esa señal. Se mantiene la revisión de TODOS los archivos: no se excluye por nombre.
2. La puerta previa de disco conserva SHA256, fecha, UID, nacimiento, CA/PA, cobertura y estabilidad; todas las contradicciones y archivos inciertos siguen bloqueando. Los alias de contenido idéntico no son distintos SHA.
3. `CareerAdvisor` conserva la resolución previa por población/registro y palabra opaca, sin mezclar carreras ni seleccionar padre. Un conflicto de carrera nunca puede ser eliminado por una coincidencia de nombre.
4. `identidad_multifactor.py` reúne candidatos, nombre observado, cobertura, palabra, fecha, configuración (país, sexo, etiqueta de división, valores brutos) y club dirigido. Reutiliza el parser de resumen existente: los datos contextuales proceden del disco, no de una nueva lectura nativa. Se ligan a SHA/build/fecha/palabra y se contrastan con anclas disponibles de la carrera. Las diferencias de club/configuración no eliminan automáticamente una carrera; pueden evolucionar. Un campo ausente no equivale a igualdad. `playable_modes_verified=false` mientras no haya evidencia de la semántica jugable/visible.
5. En una carrera candidata o desconocida no conflictiva, un nombre fresco correlacionado, único en inventario, con cobertura completa y contexto válido puede sugerir un SHA (`MULTIFACTOR_FILE_CANDIDATE_ONLY`). Los otros SHA se conservan. Con cobertura parcial o sin contexto válido, no se promueve esa sugerencia. Si varios archivos siguen compatibles se devuelve `MULTIFACTOR_AMBIGUOUS_FILE`; con uno sin nombre corroborado, `MULTIFACTOR_CONTEXT_ONLY`. Los bloqueos de la puerta/carrera se respetan. `selected_parent` y `selected_checkpoint` son nulos, todos los permisos falsos.

El lector aislado existente incluye operación `context`, limitada por 30 s por lectura y presupuesto del lector, hasta 16 perfiles por inspección; caché en memoria de 128 entradas por SHA. Se comprueba de nuevo inventario, registro y población antes del resultado. En el menú fuente también se comprueba la caducidad de la evidencia anidada. No se promete una mejora temporal medida; se prioriza el nombre pero no se elimina ninguna comprobación.

## Validación

1.203 pruebas Python de regresión PASS en Linux (15 nuevas respecto a la base inmediata). 19 pruebas del menú y 57 del grupo CLI y empaquetado con evidencia histórica. Ver `evidencia/identidad_multifactor_20261203/ENTORNO_Y_EVIDENCIA.md`. Sin nuevo Rust, C# ni FM en Linux. Menú fuente listo para preparar paquete candidato, no instalado.

## Prueba Windows focalizada

Usar el commit con el parche de esta etapa y `python -B identificar_carrera_automatica.py --output RUTA_NUEVA.json`. Una única carga de WDP_MODO_A.fm, sin guardar ni avanzar y con autoguardado desactivado; abrir WDP > Temporada e iniciar el diagnóstico inmediatamente para capturar un evento fresco. Comprobar `multifactor.status`, `file_candidate`, `name_observation`, `population_compatible_count`, `context_errors`, y que todos los permisos sigan falsos. Si el cursor no está disponible o ha caducado, se mantiene la ambigüedad; no forzar nombre, padre o registro. Adjuntar el JSON completo. No repetir pruebas deportivas, B o Girona.

## Siguiente etapa

Persistir perfiles contrastados y sus referencias en el registro observado ya existente, reutilizar `diagnostico_sesion.py`/`registro_observado.py` para correlacionar carga y guardado, validar continuidad con una transición autorizada de copia (no original). Comprobar por qué faltan ZIP y SQLite de observaciones en la instalación y desplegar el menú actualizado solo con autorización. Falta comparar configuración viva, interpretar modalidades, establecer identidad/ascendencia nativa o un contrato equivalente seguro, y validar tasas de falsos positivos sobre más carreras. No usar puntuación arbitraria ni afirmar fiabilidad porcentual no medida.


## Validación Windows y continuación

La carrera A devolvió exactamente la sugerencia prevista: 6→1, 15.941 jugadores, 48,9 s, contexto sin errores y escritura false. La evidencia de la captura se conserva; informe íntegro no recibido. Siguiente fase en `IDENTIDAD_OBSERVADA_PERSISTENTE.md`: captura explícita del diagnóstico al registro observado separado y auditoría de una transición real autorizada, sin desplegar el menú ni usar el escritor.
