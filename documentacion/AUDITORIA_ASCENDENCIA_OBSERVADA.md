# Auditoría de ascendencia observada (03/12/2026)

## Reutilización y alcance

El control A Windows final identifica la carrera candidata 9694864, pero seis contenidos coinciden con la población. No elegir por fecha, nombre, SHA ordenada o palabra opaca. Se conserva el registro persistente ya implementado (`registro_observado.py` y `diagnostico_sesion.py`), no se duplica su arquitectura.

`auditar_ascendencia_observada.py` reúne los informes históricos de identidad con el registro SQLite observado `wdp_linaje_observado.sqlite3`, el ZIP rotativo `WDP_DIAGNOSTICO.zip` y los checkpoints de `carreras.sqlite3`. Abre las bases instaladas con `mode=ro` y `query_only=ON`, toma una transacción de lectura del registro y copia la base observada mediante backup SQLite a una carpeta temporal; vuelve a proyectar las observaciones archivadas con la lógica existente únicamente sobre esa copia temporal. El JSON de salida se crea sin sobrescribir. No requiere FM abierto, no toca instalación ni `.fm`, no llama al escritor ni registra carreras. Las fuentes pueden faltar; una base de producción ausente o un ZIP inválido producen error, no alta. Los datos son históricos, no una captura fresca ni una prueba de qué bytes se cargaron. El informe de identidad y el ZIP son evidencias locales, no firmas autenticadas; no se usan como permisos.

Cada SHA recibe, por separado, su checkpoint registrado (si existe), componente observado, padres candidatos y conflictos. Las palabras y fechas se comparan con los metadatos del nodo cuando existe. No se crean enlaces por palabra, fechas o parecido poblacional. Una coincidencia de carrera y una arista observada única pueden dar `OBSERVED_PARENT_CANDIDATE_ONLY`, pero `selected_parent` y `selected_checkpoint` son siempre nulos; si hay más de un SHA, `AMBIGUOUS_FILE_NO_PARENT_SELECTED` o bloqueo por conflicto. Las referencias a padres ya inscritos son informativas, no altas. No se promueve ninguna sugerencia a identidad nativa, registro ni escritura. Los informes antiguos pueden contener una palabra desconocida nula. Cualquier diferencia entre los anclajes de registro y los candidatos se muestra como conflicto.

## Validación

10 pruebas nuevas (replay del ZIP de ejemplo offline existente con registro sintético, persistencia al desaparecer el ZIP, ambigüedad, conflicto de palabra/carrera, desconocido, checkpoint exacto, rechazo de permisos, informe bloqueado, ausencia de fuentes, igualdad de bytes en las bases/ZIP originales). 49 pruebas del grupo CLI/reconocedor/empaquetado y 50 del menú/registro/continuidad PASS, 99 en total en esta sesión. Python 3.13.5 Linux; shim local de importación backports.zstd para grupos que no descomprimen guardados, no distribuido. No se repite regresión completa, Rust ni C#. Las observaciones del ZIP de ejemplo son replay archivado, no una nueva prueba real.

## Siguiente paso

Ejecutar la auditoría con los tres JSON Windows ya generados, sin volver a cargar ninguna carrera. Adjuntar el JSON de auditoría o, si no hay evidencias locales, conservar ese diagnóstico; solo después decidir si hace falta desplegar el observador actualizado y obtener una transición controlada de guardado. No instalar nada en este paso. Los objetivos 14/15/18 permanecen parciales, 13/8/1 sin cambios. La persistencia deportiva del Girona ya se demostró y no se repite.


## Resultado Windows

Commit remoto ba44881; no se encontraron las dos fuentes persistentes, 0 observaciones/nodos/aristas; A conserva seis candidatos, Girona y B sin evidencia. La captura posterior del log muestra eventos LOAD, por lo que la ausencia de ZIP/SQLite no prueba que falte el observador. Se prioriza la integración multifactor (`IDENTIFICACION_MULTIFACTOR.md`) antes de solicitar una nueva transición de guardado.
