# Identificación automática de carreras · etapa de candidatos de solo lectura

## Objetivo y alcance

Avance de los objetivos 14 y 15 sin cambiar sus criterios de cierre. Diferenciar el estado poblacional, el contenido exacto del archivo (SHA), el posible identificador de carrera y el padre inmediato. No introducir alta automática, planificación por sugerencias ni autorización de PA. Se conserva el registro y las huellas estrictas anteriores. No se modifican los 22 objetivos.

## Diseño

- `codigo/menu_0982/identidad_carrera.py` reutiliza la puerta existente `match_registry`: dos lecturas completas estables, inventario SHA de todos los archivos, cobertura mínima del 95% y coincidencia de UID/nacimiento/CA/PA decodificados. Los archivos inciertos bloquean; no se usa el nombre, club, entrenador, fecha sola o configuración de ligas como identificador de carrera.
- `EXACT_REGISTERED_POPULATION_CANDIDATE`: solo el checkpoint exacto que ya admite la puerta estricta, sin afirmar identidad nativa.
- `NAME_VARIANT_REGISTERED_POPULATION_CANDIDATE`: una referencia de población que previamente coincidió con el registro estricto, y ahora coincide íntegramente salvo `name`. Huella versionada `WDP_NAME_ONLY_V1` incluye fecha/build/recuento y todos los campos de los jugadores salvo el nombre corto; ninguna excepción por UID. No se elimina ni modifica el hash antiguo. Se exige archivo candidato único y coincidencia de referencia registrada. `fullName`, CA, PA, UID, nacimiento y todos los demás campos son estrictos. No se usa para autorizar el escritor.
- `CAREER_CANDIDATE_ONLY`: todos los candidatos de disco compatibles comparten una palabra opaca válida de `game_info` (layout fijado al build 27.1.1+2511875); las anclas SHA registradas y disponibles asocian esa palabra a una única carrera sin conflicto con el registro poblacional. El resultado solo contiene una sugerencia de carrera y anclas, no selecciona checkpoint o padre. Un registro poblacional discrepante sigue siendo un conflicto en la puerta original. Las anclas ausentes se declaran; las anclas presentes no verificables impiden inferencias por palabra. Una misma palabra asociada a varias carreras o múltiples palabras dentro de la misma carrera impiden esa inferencia. Las coincidencias de poblaciones registradas en otras carreras se tienen en cuenta incluso si falta su archivo.
- `UNKNOWN_CAREER_CANDIDATE`, `AMBIGUOUS_CAREER_CANDIDATE`, `AMBIGUOUS_OR_UNSUPPORTED_DISK_WORD` o `BLOCKED_*`: no se elige carrera inequívoca. No asumir que una carrera desconocida sea nueva raíz.
- La palabra de disco es solo una observación empírica de 32 bits; no es un ID nativo probado ni se usa su segunda palabra como contador de ascendencia. La posibilidad de colisiones no observadas y la ausencia de otras anclas siguen siendo limitaciones.

## Integración y coste

`CareerAdvisor` es compartido por el CLI y el menú candidato. Reutiliza el inventario y los candidatos existentes; para las anclas registradas lee cabecera y `game_info`, no otra decodificación completa de jugadores. Reutiliza el lector aislado con presupuesto y caché de metadatos por SHA (máximo 128 entradas, memoria de proceso). Comprueba de nuevo la población, la sesión, el inventario y los checkpoints; no reutiliza un estado vivo antiguo. El menú aprende una referencia volátil de un checkpoint solamente tras la puerta estricta y su revalidación; no persiste un nuevo registro ni cambia bases existentes. El CLI puede contrastar planes previos de cualquier carrera con `--reference-plan RUTA` (contrato validado y baseline que coincide con la huella registrada); no crea planes ni reejecuta escritores. No hay migración masiva automática de registros antiguos sin referencias.

En `menu_bridge.integrated_tick`, la sugerencia `career_identity_candidate` se añade exclusivamente al diagnóstico de `REGISTRY_CONFLICT`, `UNREGISTERED_POPULATION_CANDIDATE` o `AMBIGUOUS_SAVED_POPULATION`. Se liga a PID, nonce, contador de cargas, cursor de eventos y vigencia. Se descarta ante cambio o caducidad. La decisión original de la puerta, el historial activo, la extracción, el planificador y la reserva anual permanecen intactos. Se incluye el módulo en `preparar_menu_beta.py`, sin instalar ni modificar C# o Rust. La UI visible puede seguir indicando `REGISTRY_CONFLICT`.

## Verificación en Windows, sin escribir

Con cualquier partida ya guardada y pausada, WDP > Temporada abierto, autoguardado desactivado; no recargar ni avanzar solo para probar si ya está disponible. Desde la raíz:

```powershell
$env:PYTHONPATH = "$PWD\dependencias\fmsave_01410"
python -B -m unittest -v test_identidad_carrera
Push-Location codigo\menu_0982
try { python -B -m unittest -v test_identidad_carrera_menu } finally { Pop-Location }
python -B identificar_carrera_automatica.py --output "$env:USERPROFILE\Desktop\WDP_identidad_carrera.json"
```

La salida debe ser un JSON nuevo. Para validar primero el caso real ya disponible, reutilizar `WDP_SPORTS_GIRONA_2028_RESULT.fm` si sigue cargado, sin repetir sus 13 PA ni reabrir su reserva. El resultado no registrado podría ser candidato de la carrera Girona por las anclas originales, o quedar retenido si hay contradicciones. No se exige que el resultado sea positivo: interesa conocer la evidencia. Para la variante de nombres se puede utilizar el `plan.json` histórico autenticado al comprobar el original (sin escritura), si está disponible. Más adelante, probar con guardados ya existentes de otras carreras y una rama/renombrado, sin crear nuevas carreras por defecto. No instalar hasta verificar el CLI y revisar las nuevas evidencias. No habilitar producción.

## Evidencia y pendientes

30 pruebas del identificador + 4 de menú; 1.170 Python de regresión PASS en Linux. Reproducción de metadatos de nueve contenidos reales previos (Girona, A, B y C), pruebas sintéticas con nombre corto variable, CA/PA/nacimiento/campos de identidad, múltiples archivos, colisión de palabra, anclas ausentes, cobertura parcial y sesión cambiada; integración con el menú conserva bloqueo y no genera otra reserva. Ver `evidencia/identidad_carrera_automatica_20261203/`. El informe Windows de persistencia del Girona se ha transcrito por separado a partir de la captura del operador: `COPY_VERIFIED`, `duplicate_blocked`, `originals_unchanged`, `result_live_verified` verdaderos donde corresponde. No repetir ese ensayo. El JSON original no se ha recibido.

Pendiente: validar lectura real de los metadatos y resolución en Windows, persistencia de anclas/referencias verificadas a través de reinicios, comprobar colisiones y semántica del identificador interno con evidencia de otras carreras, padre inequívoco a partir de eventos de guardado y registro; desplegar el diagnóstico de menú candidato cuando se autorice. Los objetivos 14/15 permanecen parciales y el objetivo 18 sigue siendo de producción, no el registro experimental ya cerrado.

## Primera validación real Windows (03/12/2026)

El resultado deportivo del Girona devuelve `CAREER_CANDIDATE_ONLY`, UUID esperado, palabra 7180255, cuatro anclas de Girona de cinco disponibles, 64.327 jugadores, cobertura de 63.516 y 811 sin decodificar, tiempo 50,2 s. Sin errores de metadatos ni conflictos de carrera; todos los permisos falsos. Transcripción de captura en `evidencia/identidad_carrera_automatica_20261203/VALIDACION_WINDOWS_GIRONA.md`. Queda validar la separación real con guardados A y B existentes y contrastar la ascendencia con eventos históricos; no repetir ensayos de escritura. Sin cambio ejecutable ni nueva regresión para esta documentación.


## Controles A/B y estabilidad

B devuelve UNKNOWN_CAREER_CANDIDATE con cobertura completa de 15.938 jugadores. A devuelve BLOCKED_SNAPSHOT_CHANGED: causa exacta no demostrada. El CLI incluye `snapshot_mismatch` y `attempts`, y reintenta una sola vez la puerta íntegra ante discrepancia exclusiva de huella poblacional, manteniendo guard de sesión y comparando registro/inventario entre intentos. Los bloqueos de la puerta conservan `differences`. Un candidato desconocido publica ahora la palabra opaca sin asignar carrera. Ver `evidencia/identidad_carrera_automatica_20261203/CONTROLES_A_B_WINDOWS.md`. 43 pruebas específicas/empaquetado/menú PASS; 8 nuevas; no se ha repetido la regresión general ni instalado el menú. Repetir solo A.


## Control A final y continuidad

A devuelve CAREER_CANDIDATE_ONLY, palabra 9694864, seis SHA compatibles y cobertura completa, sin discrepancia en el primer intento (42,8 s). La causa anterior de inestabilidad sigue sin probarse. No repetir A/B/Girona. La siguiente herramienta `auditar_ascendencia_observada.py` cruza informes archivados con el registro observado existente; no elige padre cuando hay ambigüedad. Ver AUDITORIA_ASCENDENCIA_OBSERVADA.md.


## Integración multifactor

Ver `IDENTIFICACION_MULTIFACTOR.md`: se añade contexto de disco y correlación de nombre observado sin sustituir el clasificador ni la puerta completa. La auditoría Windows no encontró fuentes persistentes, aunque se observaron eventos de carga; pendiente desplegar e integrar el registro observado.
