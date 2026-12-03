# Sesión de desarrollo del 1 de diciembre de 2026

Base local de traspaso 8a361c3. Se comprobaron los 928 SHA-256 antes de la extracción. Código activo del menú en codigo/menu_0982. Los ZIP, referencias históricas, instalación de Steam y partidas se conservaron. Se usó el Python configurado por el menú (3.14.2 de Windows), con fmsave 0.14.10 del site-packages de ese intérprete. El SHA-256 de readers/span.py fue dc2140059f19a5c98bbb4d9305e83455e95da662e8aa1cd1701279ae7ad9e60b y coincidió con el del lector archivado.

## Regresión de Girona

Se verificaron los hashes del par de Girona y el del punto de entrada integrado_0969.py. El primer proceso de la copia de desarrollo terminó en 61,67 s. Una ejecución directa del motor instalado terminó en 61,82 s. Dos ejecuciones sucesivas medidas con execute del diagnóstico 0982 terminaron en 61,88 s y 61,64 s. Cada una de estas dos produjo 3567 evaluados, 163 subidas, 45 bajadas, 3359 neutros, neto +410, cero cambios de CA y autorización de escritura falsa. Resumen en evidencia/lecturas_girona_offline.json. Cada medición inicia un proceso nuevo. La caché del sistema operativo no se vació. Sigue pendiente medir un ciclo del menú con su caché en memoria.

Para repetir la lectura offline, usar el intérprete de menu_config.json con -B, codigo/motor_y_escritores/integrado_0969.py, las dos rutas autorizadas en orden 2027/2028 y una ruta de salida nueva en un directorio temporal. Verificar primero ambas huellas de documentacion/ARCHIVOS_LOCALES.md. Comparar annual.rows, delta_pa, new_ca y ca_before. El resultado temporal contiene las propuestas completas. No anexarlo al historial real.

## Cambios y pruebas

El adaptador incluye el código de salida, la existencia del resultado y el stderr completo del subproceso. El registro de etapas conserva el detalle completo. En el menú la explicación sigue siendo breve. Se mantiene la decisión previa de bloqueo si cambian las lecturas. El registro de etapas ahora diferencia metadatos de sesión, jugadores añadidos o retirados, campos de jugador y archivos afectados. El cambio no atribuye una causa al incidente histórico.

Se corrigió una prueba de empaquetado que dejaba conexiones SQLite abiertas en Windows y bloqueaba el renombrado de su instalación temporal. Los comandos siguientes pasaron desde codigo/menu_0982 con el intérprete configurado. Para el segundo grupo, añadir entregas/v0982 al PYTHONPATH.

- python -B -m unittest test_menu_adapter test_0978 test_stability_0949 test_identificar_guardado (48 pruebas)
- python -B -m unittest discover -s ../../entregas/v0982/pruebas (19 pruebas de la distribución de referencia)

## Pendiente

El fallo intermitente no apareció en el motor offline. El registro histórico contiene un TypeError truncado, otra salida sin stderr visible y un ciclo STATE_OR_FILES_CHANGED. No hay un par de capturas simultáneas a esos eventos para reconstruirlos. Para continuar, comparar lecturas autorizadas de la misma sesión de Girona en pausa con el lector existente, sin instalar la copia de desarrollo. Después contrastar la caché del menú y conservar el traceback si vuelve a fallar. El cierre oficial de competiciones y la identidad de carreras nuevas siguen sin verificar.

## Sesión en pausa de Girona 2028

El menú instalado publicó 3567 evaluados y contrastados con lectura en vivo, 163 subidas, 45 bajadas, 3359 neutros y +410 PA propuesto. Los dos primeros ciclos completos registrados tardaron 96 s y 22 s, incluidos 61 s y 1 s respectivamente dentro del motor. El estado, la sesión y el checkpoint coincidían. Los controles de estabilidad del menú aceptaron sus lecturas consecutivas. Work recibió WinError 5 al consultar directamente el proceso, por lo que la evidencia procede del menú instalado. No se reprodujeron los fallos históricos en esos dos ciclos. Resumen verificable en evidencia/menu_girona_2028_sesion_27316.json.

## Alcance y cierre en Girona

Se ejecutaron extract de extraer_calendario y review de cierre_competiciones sobre el checkpoint Girona 2028 autorizado, verificando SHA-256 antes y después. Se conservaron los estados de los 17 grupos del alcance de referencia para la temporada 2027/28 en evidencia/cierre_girona_2028.json. En diez grupos el calendario regular cuadra con la tabla; ninguno acredita un cierre oficial. En los otros siete hay tres con fases múltiples o desconocidas, dos con tabla ausente o ambigua, uno con formato no admitido y otro dentro del plazo de espera. Para carreras nuevas el motor existente requiere selección manual asociada al par de guardados. Queda pendiente identificar en los datos del juego la configuración de modalidad y la evidencia del cierre de todas las fases de cada competición.

## Configuración de ligas en el resumen nativo

El lector de desarrollo interpreta el prefijo de save_game_summary del build 27.1.1+2511875, esquema 31. Comprueba cabecera, versión, longitudes, cantidad de registros y claves país/sexo únicas. Los dos checkpoints autorizados, verificados por SHA-256 antes y después, contienen la misma secuencia de 13 filas masculinas y 5 femeninas. En la referencia de Girona, Austria y Alemania comparten etiqueta Bundesliga y valores [0, 0] aunque su modalidad difiere. El primer valor coincide con la profundidad observada en algunos países; su significado no está validado. La presencia de filas no demuestra jugabilidad. Se guardó la extracción en evidencia/configuracion_ligas_girona.json.

Cuando falta selección en una carrera nueva, el adaptador añade los datos al estado diagnóstico WAITING_MANUAL_SCOPE. La previa queda bloqueada y no se ejecuta el motor. Una sección ilegible o incompatible también mantiene el bloqueo. Se ejecutaron 13 pruebas del lector y del adaptador, además del contraste con los dos archivos reales. La visualización de estas filas en la interfaz no forma parte del cambio. Para distinguir modalidades hace falta evidencia independiente de FM, por ejemplo una configuración de ensayo donde solo varíe la modalidad de una liga.


## Continuación en Chat — comparación controlada de modalidad

Base recibida: commit 7ec9d1a, repositorio completo. El ZIP de Work incluye los
cambios de los cinco commits. Las cinco diferencias de git status al extraer
en Linux son exclusivamente finales de línea de Windows; se conservaron los
archivos recibidos. No se modificaron las entregas, evidencias originales ni
el manifiesto histórico de la migración.

Se añadió `codigo/menu_0982/comparar_modalidad.py`, una herramienta de
investigación de solo lectura que reutiliza `alcance_resumen.py` y el contenedor
fmsave. Se comparan tres guardados de carreras de prueba recién creadas:
A y B independientes con la misma configuración, C con un único país masculino
cambiado de modalidad. Se exigen fecha/hora/build/base de datos iguales,
mismas filas país/sexo y etiquetas de profundidad. Se contrastan las huellas
de las secciones comprimidas y, para secciones pequeñas, de sus contenidos
descomprimidos. Los offsets de diferencias estables son candidatos, no
campos identificados. Los controles independientes reducen, pero no eliminan,
el ruido de la generación de carreras. Se comprueba SHA-256 de los tres
originales antes/después; solo se crea un JSON nuevo. No se toca el menú
instalado, el motor, el historial ni los escritores.

Prueba local: `python -B -m unittest -v test_comparar_modalidad`, desde
`codigo/menu_0982`: 12/12 pasadas. Incluye la evidencia real
`evidencia/configuracion_ligas_girona.json`, que confirma que las filas
masculinas de Austria (755) y Alemania (771) comparten valores [0,0].
Las pruebas del contenedor son simuladas: en este entorno hay Python 3.13
sin backports-zstd (el intérprete de Work era Python 3.14). No se recibieron
los guardados .fm originales ni un trío controlado. No se ha ejecutado el
comparador sobre guardados reales nuevos. No se ha resuelto la detección
automática de modalidades ni el cierre oficial; siguen bloqueadas todas las
escrituras de producción.

Procedimiento de adquisición y uso: `documentacion/PRUEBA_MODALIDAD.md`.
No repetir las pruebas individuales/colectivas de PA ni simular temporadas.

## Cambio de alcance autorizado en Chat

La modalidad deja de ser criterio de inclusión: ligas masculinas seleccionadas, jugables o Solo ver. Ver ALCANCE_SELECCIONADO.md. Se conserva el contraste A/B/C como evidencia histórica, pero no se seguirá investigando el flag de modalidad. Se añadió el catálogo diagnóstico y se actualizaron los mensajes del flujo manual y la proyección de espera del adaptador. No se cambia el motor deportivo ni se habilita el escritor. Pruebas iniciales de alcance, resumen, adaptador y comparador: 33/33. Se extrajeron cuatro guardados reales con el lector archivado y adaptador zstd local Linux, con SHA-256 estable; dos advertencias UnknownBuildWarning por guardado. No se ejecutó FM27 ni el menú instalado. No existe aún prueba de evaluación completa ampliada: faltan el par temporal exacto y el mapeo de divisiones/temporadas. No es una nueva entrega instalable.
Se añadieron dos pruebas que contrastan los informes de las partidas reales y se repitieron las regresiones: 35/35 del menú y alcance, 325/325 del motor. El documento técnico y el prompt de continuidad sustituyen el requisito anterior de solo jugables. El ZIP de desarrollo no incluye las partidas ni el adaptador Linux temporal. No instalar directamente.

## Fecha anual común autorizada en Chat

El usuario sustituye la detección obligatoria de cierre de cada competición por una fecha anual común, 20 de junio por defecto. Se parte del commit 93ab824; se conserva el informe offline de la investigación de cierre en evidencia/cierre_ampliado_copia_girona_historico.json. No se incorpora la rama de trabajo experimental de cierre al adaptador activo, porque el requisito fue eliminado. Se añade fecha_anual.py al UnifiedWorker (annual_schedule), con pruebas de calendario y estados bloqueados. La política no cambia las propuestas, no escribe PA/CA y no reserva ni marca ciclos aplicados. Ver FECHA_ANUAL.md para el registro anual pendiente, ventana de estadísticas y UI configurable. Se actualizan los criterios de aceptación y el prompt de continuidad. 50 pruebas seleccionadas pasaron; la primera ejecución sin dependencias falló al importar fmsave, resuelta al utilizar el lector archivado y adaptador zstd temporal de Linux. No se instala en Windows ni se tocan guardados.

## Contrato de transacción anual y antiduplicados

Se parte de 899efe6 y se añade `transaccion_anual.py` al árbol de motor/escritores, reutilizando validación de objetivos de 0980, esquema del preflight nativo y política anual del menú. Se ejercita únicamente con un backend de memoria y SQLite de laboratorio: 23 pruebas nuevas y 25 regresiones (48/48), incluyendo el conjunto de 184 objetivos históricos como datos de entrada y el registro/fecha existentes. Bloqueo por carrera/año, pendientes tras fallo y comparación de toda la población simulada. Sin cambios en los guardados, menú, motor ni escritor nativo. Ver `TRANSACCION_ANUAL.md`. No se considera integrado el escritor real: su código Rust sigue restringido al ensayo exacto de Girona; no relajar esa restricción sin un contrato de producción, evidencia de identidad/alcance, recuperación y autorización. No hay aplicación real registrada. No repetir el ensayo de 184 jugadores. El caso sin objetivos y la eficiencia de varios lotes quedan pendientes.

## Contrato nativo general (solo preflight)
Base 4c8302e. Se conserva el escritor 0976 exacto; se extrae validación común Python y se añade plan compacto y crate nativa independiente sin camino de escritura. 58/58 pruebas Python (10 nuevas, 48 regresiones). Se añadieron siete pruebas Rust no ejecutadas; falta Cargo/Windows. Ver CONTRATO_NATIVO_ANUAL.md. No se ha modificado el juego ni los guardados. La aplicación real sigue bloqueada; no confundir el preflight con el escritor universal terminado.

## Puente del registro de carrera al preflight anual
Base 07cc862. `codigo/menu_0982/puente_preflight_anual.py` conecta la base SQLite de carreras existente, el estado del menú, dos snapshots, las huellas de los guardados actual y antecesor, la fecha anual y la previa validada con el contrato compacto nativo. CLI offline con SQLite en modo lectura y salida JSON nueva, sin reservar ni marcar ciclos. No se integra todavía en el menú instalado. No se modifica la lógica deportiva. Se retienen los objetivos de estadísticas archivadas y deltas no admitidos por el escritor actual; se contabilizan los neutros. Cero objetivos no constituye ciclo aplicado. El lector nativo omite `woman` al serializar: candidatos sin sexo exportado requieren confirmación `Some(false)` en el preflight Rust, nunca se consideran masculinos verificados en Python. El plan es diagnóstico, sin prueba de modalidad, división, ventana móvil ni identidad nativa de carrera; un archivo registrado y una población coincidente no demuestran identidad nativa. No usar como autorización. Las pruebas utilizan registros temporales y archivos sintéticos, no partidas. 85/85 pruebas del menú (15 nuevas y 70 regresiones) y 58/58 del contrato/transacción y registros del motor. Las siete pruebas Rust de 07cc862 siguen pendientes de Cargo/Windows y se trasladarán a Work. No se han tocado partidas ni instalación. Ver PUENTE_PREFLIGHT_ANUAL.md.

## Preparación de fase final offline (base 48e57e8)
Ver CIERRE_DESARROLLO_OFFLINE.md. Se incorpora filtro genérico de ligas en curso, perfil por carrera/ID de división previamente confirmado, selección de referencia cercana al aniversario y enlace del UnifiedWorker al preflight diagnóstico. Se preserva el caso Girona exacto. Contraste de metadatos sobre A/B/C, no evaluación genérica anual real. 581 pruebas Python (376 motor, 205 menú); Cargo no disponible. `validar_release.py` y `VALIDAR_CANDIDATA.cmd` centralizan la comprobación offline. No se ha instalado, no hay escrituras, ni versión 1.0 liberable. Pendientes: preflight Rust/Windows, identidad nativa, alcance automático universal y período/estadísticas genéricas, escritor y registro aplicados, UI e instalador final.

## Preflight Windows verificado y núcleo nativo anual de desarrollo
Base 490ecea. Informes originales en evidencia/validacion_490ecea: 588 pruebas (581 Python + 7 Rust), compilación Windows y ANNUAL_LIVE_PREFLIGHT_MATCH sobre Girona (64.327 jugadores, 184 objetivos masculinos comprobados por condición nativa, población estable, cero escrituras). Se incorpora el lanzador de preflight ya usado al repositorio, sin repetirlo. Nuevo módulo Rust de transacción real PA condicional y rollback, sin ruta CLI de escritura, y staging SQLite separado para verificar los diarios de intención y bloquear ciclos no resueltos. No se marca ninguna aplicación real ni se habilita el escritor. 46 pruebas Python seleccionadas pasadas (13 nuevas); regresión completa 594/594 (389 motor y 205 menú), adaptador zstd Linux temporal. Siete nuevas Rust pendientes. Ver ESCRITOR_ANUAL_DESARROLLO.md y VALIDAR_ESCRITOR_ANUAL.cmd. No instalar ni modificar guardados. Persistencia real, identidad/alcance/período y enlace de producción siguen pendientes.

## Candidata de integración en copia (base 025cd1f)
Captura Windows: siete pruebas Rust nuevas y compilación correctas. Se añade `PROBAR_CANDIDATA_BETA.cmd` y `beta_copia_girona.py`, con ruta nativa explícita de ensayo fijo y reserva persistente. No instala ni permite actualizaciones de producción, no altera originales por código y exige confirmación visual de la copia, ya que el nombre cargado no está acreditado nativamente. 12 pruebas Python nuevas y 46 regresiones superadas, tres de flujo simulado. La ruta de escritura solo se compila con la feature `disposable-trial`; el preflight predeterminado sigue siendo de solo lectura. Rust modificado pendiente de compilación Windows. Ver CANDIDATA_BETA_COPIA.md. No borrar la reserva ni repetir tras error. La beta jugable sigue pendiente.

## Generalización supervisada después de 5f64d6f
Ensayo fijo confirmado con archivos reales: ver evidencia/beta_5f64d6f/auditoria_persistencia.json y manifest_originales.json. Plan, preflight, reserva y diario concordantes; 184 PA, 0 CA en los 63.516 registros identificados de disco. Se preserva la base de staging original y no se marca APPLIED. No se repite el ensayo.
Se añaden verificador general de persistencia, ledger por carrera/año de copias verificadas, preflight de carrera registrada y control externo que reutiliza alta de carrera y perfiles existentes. Se parametriza el coordinador de copia con una vía Rust bajo feature separada registered-copy-trial, sin habilitar escrituras automáticas. 633 pruebas Python offline superadas (405 motor, 205 menú, 15 flujo de copia, 8 preflight). Se utilizó lector archivado con adaptador Linux Zstandard temporal; no se incluye el adaptador. No hay Cargo en este entorno; las dos pruebas Rust nuevas y la regresión del crate de 17 pruebas quedan para Windows. No se ha ejecutado ni instalado el código nuevo en FM. La fase nueva es candidata universal SUPERVISADA, no versión automática. Ver BETA_UNIVERSAL_SUPERVISADA.md. No usar la vía de copia hasta validar compilación y revisar el preflight de una carrera distinta.

### Continuación: instalador reversible del menú (solo lectura)
Se incorpora `instalar_menu_beta.py` y los CMD de instalación/restauración. Respaldo duradero y payload aislado antes de reemplazar únicamente la DLL; 11 pruebas nuevas y 653 Python en total con adaptador local. Sin compilación C# ni prueba Windows real todavía. No tocar escritor ni partidas. Ver INSTALACION_MENU_BETA.md.


## Automatización preflight 1.0
Menú 15032df instalado y validado visualmente. Control de ciclos de copia antes del motor y preflight automático de solo lectura en código, no instalado. 674 pruebas Python. Ver AUTOMATIZACION_PREFLIGHT_1_0.md. Mantener separación entre ensayo y producción.

## Continuidad observada y alcance inicial (sobre 67fe0fb)
- `ContinuityObserver` conectado al coordinador de solo lectura: conserva un ancla volátil de un guardado registrado, exige misma sesión, frescura máxima de 180 s, coincidencia de población del candidato y ausencia de rama descendiente registrada; sugiere un padre, no lo registra ni habilita. `CONTROL_BETA_UNIVERSAL.cmd` opción 1 destaca la sugerencia vinculada al hash del archivo, si está disponible. Si cambia la sesión, se pierde el ancla; no prueba identidad o ascendencia nativa.
- `alcance_inicial.py`: catálogo preliminar de calendarios masculinos de países seleccionados; admite pretemporada sin tabla solo como candidato de revisión. Opción 4 del control permite crear un perfil local explícitamente confirmado, ligado a la carrera y al hash registrado. El motor anual conserva todas sus verificaciones de tabla y estadística; no infiere la selección por país ni la modalidad. Si faltan países o hay ambigüedad, no asumir cobertura.
- A/B/C reales: dos candidatos en cada uno (DB 67, 20 equipos/380 partidos, y DB 136543, 12 equipos/132 partidos). Ambos con tabla pendiente y cero partidos jugados. Se leyó cada archivo sin cambiarlo; los informes preservan las huellas. C requirió ejecutar la extracción por separado al agotarse el tiempo combinado.
- 698 pruebas Python (24 nuevas); adaptador local backports.zstd para Linux como en regresiones anteriores. Rust sin cambios, no repetido; 17 previas superadas en Windows. C# sin cambios. No despliegue en FM27 ni nuevo ensayo de escritura. Ver `documentacion/CONTINUIDAD_ALCANCE_INICIAL.md`.


## Vínculo de copia y actualizador (base 771be4e)
Se vincula el resultado verificado a su carrera/año mediante el alta explícita por huella y dos lecturas; `verified_copy_link` y checkpoint atómicos; el coordinador y la reserva posterior exigen ese vínculo. No se marca APPLIED ni se toca el historial de producción. Nuevo actualizador reversible del menú existente, con preflight compilado sin features de ensayo, respaldo, comprobación de archivos y restauración. 725 pruebas Python, 27 nuevas; adaptador local libzstd, Rust/C# sin validación nueva en Windows. Sin escrituras en FM ni cambios en la instalación. Ver `documentacion/VINCULO_COPIA_ACTUALIZADOR_1_0.md`.


## Alcance robusto y diagnóstico de API de identidad (base 956da4d)

750 pruebas Python (25 nuevas), perfiles y calendarios contrastados; lectura A/B/C sin alterar las partidas. Actualización reversible acumulada lista para compilar en Windows y obtener metadatos de API, sin escritor. Ver `ALCANCE_ROBUSTO_IDENTIDAD_API.md`. No se acredita identidad nativa, alcance automático ni producción.


## Observación de eventos de guardado
Ver `OBSERVADOR_GUARDADOS_1_0.md`. 759 pruebas Python; se conserva el bloqueo de producción. Pendiente prueba única en Windows de carga A, guardar como copia nueva y carga B.

### 2/12 — Evidencia de copia A y extensión de los eventos
Ver último apartado de OBSERVADOR_GUARDADOS_1_0.md. Copia A: 15.941 coincidencias exactas, B/C presentan contradicciones; dos palabras opacas de game_info muestran comportamiento compatible con identificador y contador sin semántica demostrada. La huella común del evento es la extensión `.fm`; se corrige el diagnóstico y se admite coincidencia candidata de nombre sin extensión. 782 pruebas Python pasan; C# pendiente de Windows. Sin registro, escrituras, simulación ni autorización automática. Próximo paso: una prueba combinada de carga A, guardar nueva copia A2 y cargar B; capturar estado final no CHECKING. No repetir pruebas de potencial de Girona.


### 2/12 — Correlación de cursor (base 796df1d)
Se vincula el cursor de eventos al heartbeat del menú de solo lectura y se descartan sugerencias ante cambios del cursor en el ciclo o antes de publicar. Candidato correlacionado no equivale a identidad nativa. 802 pruebas Python offline (7 nuevas), adaptador de importación temporal documentado; 17 Rust previas, C# sin compilar. Sin escrituras, despliegue ni cambios en el escritor. Ver OBSERVADOR_GUARDADOS_1_0.md y evidencia/correlacion_sesion_20261202.


## Continuidad correlacionada (2 diciembre 2026)

Ancla y guardado contrastados por cursor; 813 Python, 17 Rust anteriores. Identidad y ascendencia nativas no verificadas; no se autoriza producción. Ver OBSERVADOR_GUARDADOS_1_0.md.

## Diagnóstico de recuperación anual (2 diciembre 2026)
Base afd5fd3. 20 nuevas pruebas, 833 Python superadas con shim de importación temporal; diagnóstico de reserva/diario/población exclusivamente de lectura, sin restauración ni permiso. Punto 19 avanza, todos los estados de hoja de ruta se mantienen. No se abre FM ni se modifican guardados. Ver RECUPERACION_ANUAL_1_0.md para el siguiente contraste mínimo de guardados existentes.

## Diagnóstico automático (base b6f1feb)
943 pruebas Python. Recopilador persistente, un ZIP local en lugar de estados manuales, correlación de evidencias observadas y análisis al completar eventos. No certificado de identidad nativa, registro de producción ni permiso de escritura. No instalar ahora, se cancela A5; próximas pruebas agrupadas. Ver DIAGNOSTICO_AUTOMATICO_1_0.md.

Registro observado persistente y perfil contextual: 964 pruebas Python superadas; 13 guardados comparados. No instalación ni escritura. Ver PERFIL_Y_REGISTRO_OBSERVADO_1_0.md.

- Alcance/ventana anual: ver `ALCANCE_VENTANA_ANUAL_1_0.md`; 998 pruebas Python, muestra de tres clubes extraída en solo lectura, alcance por profundidad candidato y acumulados sin permiso de escritura. Sin nueva intervención manual. Identidad final pospuesta.

2026-12-02 — Rendimiento oficial global: criterio del usuario incorporado al diagnóstico, dos guardados reales releídos, 58/97 acumulados candidatos; total de club contrastado y no duplicado. 1025 pruebas Python. Ver RENDIMIENTO_OFICIAL_1_0.md. Sin escritura, sin integración PA y sin instalación; identidad pospuesta.

Motor oficial offline: `MOTOR_RENDIMIENTO_OFICIAL_1_0.md`, extracción de 48 clubes y replay real, CA intacta en las 230 propuestas. Pendiente cronología exacta, cobertura y producción; no requiere intervención manual aislada.

## Integración anual de la evaluación deportiva

- Base Git: `12b1895`. El informe de Windows coincidió con la demostración del Girona: 230 evaluados, 13 subidas propuestas y 0 escrituras.
- `ensayar_beta_anual.rehearse_beta` conecta esta evaluación con la transacción anual existente en memoria. Comprueba huella, fecha y ciclo antes de preparar los objetivos. El contrato existente comprueba UID, nacimiento, CA y PA contra la sesión simulada y conserva CA.
- Regresión con los datos deportivos del Girona: se ensayan las 13 propuestas, se rechaza una huella ajena y el mismo ciclo queda bloqueado tras cerrar y reabrir el registro de ensayo. Prueba: `python -B -m unittest test_beta_deportiva.AnnualBridge`.
- Estado: se conserva la persistencia nativa demostrada anteriormente sobre una copia. Este nuevo enlace se verificó con sesión, recarga y registro simulados. Falta integrar el enlace con la sesión nativa y comprobar su comportamiento en una copia autorizada en Windows. El registro de ensayo no debe usarse como historial aplicado.
- En cada avance, actualizar este seguimiento y anotar en el commit qué cambió, qué pruebas se ejecutaron y qué sigue pendiente. Mantener los 22 objetivos y sus identificadores en la hoja de ruta.


## 2/12 — Integración deportiva con escritor nativo (base 70acf34)

- Se reutiliza el puente de evaluación anual: `beta_changes` compartido entre simulación y plan nativo. Girona mantiene 13 subidas (+37 PA), 217 sin cambio, 0 bajadas y CA intacta. Huella exacta de objetivos comprobada en Python y preparada para Rust.
- `beta_anual_nativa.py` comprueba dos lecturas, registro de solo lectura, calendario, huellas y población completa mediante la proyección en datos del diario anterior de 184 PA, sin ejecutar ese ensayo. Se reutilizan el coordinador de copias y `CopyCycleLedger`, con nueva feature Rust restringida, espacio de ensayo y registro independientes. No se habilita producción ni se marca APPLIED.
- 35 pruebas específicas Python superadas; tres nuevas pruebas Rust preparadas, sin ejecutar por ausencia de Cargo. La prueba de integración real está pendiente de Windows. Ver `BETA_DEPORTIVA_NATIVA.md` y `evidencia/beta_deportiva_nativa_70acf34/`. No repetir la persistencia histórica ni instalar nada. En Windows, validar primero y después, solo bajo autorización explícita, probar una copia nueva con los 13 objetivos. No borrar la reserva ni repetir si hay fallo.
- Se mantienen los estados de los 22 objetivos (13 hechos, 8 parciales, 1 pendiente). Avanzan los objetivos 18/19/20 mediante conexión del plan al escritor existente y persistencia experimental por ciclo, aún no confirmada en ejecución real.
- Regresión general: 1.093 pruebas Python superadas, 11 nuevas respecto a las 1.082 de la base (1.081 del hito de beta deportiva más el puente anual). Logs conservados; adaptador de importación temporal sin descompresión real, no distribuido. Rust/C# sin ejecutar.


## 2/12 — Corrección del rechazo temprano de checkpoint (base GitHub a48ba97)

- Evidencia Windows del usuario: 35 pruebas ejecutadas, 34 correctas y error en `test_wrong_checkpoint`: `TypeError: 'int' object is not an iterator` dentro de `diagnosticar_oficiales.report`, durante el cálculo deportivo de una sesión deliberadamente ajena. El CMD se detuvo antes de Cargo. No se ejecutó el ensayo de escritura. La causa interna del TypeError en Windows no está demostrada; no se reprodujo en el entorno Linux anterior.
- `ensayar_beta_anual.check_window` ahora valida el checkpoint, fecha y año del ciclo sobre los metadatos de la captura estadística final antes de `build_report`; mantiene las mismas comprobaciones sobre el resultado calculado. El informe conserva su contraste completo entre capturas. No se cambia el motor, escritor, registro, huellas ni objetivos deportivos.
- Se refuerza `test_wrong_checkpoint` para comprobar que no se llama al cálculo y se añaden dos pruebas (fecha/ciclo incorrectos y verificación del informe calculado). 37 pruebas específicas y 1.095 pruebas Python totales superadas en Linux; regresión con shim de importación temporal documentado. Ver `evidencia/correccion_checkpoint_a48ba97/`. No se ha certificado aún Windows ni Rust.
- Próximo paso: aplicar el parche sobre a48ba97, ejecutar `python --version` y `VALIDAR_BETA_DEPORTIVA_NATIVA.cmd` en Windows. Si cualquier prueba falla, conservar la salida; no ejecutar el ensayo real. Se mantienen los 22 objetivos y sus estados (13 hechos, 8 parciales y 1 pendiente).


## 2/12 — Diagnóstico de conflicto poblacional (base GitHub dfc1217)

- El usuario confirma PASS de la validación Windows posterior a la corrección. La rama remota y local se mostraron limpias en dfc1217. Al iniciar el ensayo, el menú dio REGISTRY_CONFLICT antes de preparar la copia. No consta ejecución del escritor.
- Evidencia real de pantalla: fecha 20280621, 64.327 jugadores, lecturas estables incluso tras reinicio, 184 objetivos históricos y 13 deportivos compatibles, 63.516 registros contrastados con disco y 811 no decodificados, 1 candidato de 20 SHA distintos y 19 excluidos. Huella registrada `f4a3ef0ea086d4f1fd185ba7c7b3aa51888245638a46e1c535f8da7966c96892`; huella viva `5948980c3428baa17d26c705df8ab62a62c365f9d9a246d645c699412ebc24ce`. La proyección histórica tampoco coincide. No se conoce aún el campo responsable.
- Se añade `diagnosticar_poblacion_historica.py`: valida el plan completo de la prueba de 184 PA conservado en AppData contra el SHA del diario histórico, con alternativa SQLite de solo lectura si no existe el JSON. Compara los campos por UID y calcula las huellas históricas/actuales con el mismo código de registro. No transmite filas completas ni nombres; solo recuentos y hasta cinco UID por campo. No autoriza ni ejecuta escrituras de juego o registro.
- 5 pruebas unitarias nuevas superadas en Linux (comparación exacta, campos ausentes, altas/bajas, diferencias PA, límite de ejemplos y bloqueo por plan ausente/ajeno). Sin regresión global ni lectura Windows de este diagnóstico todavía. Mantener bloqueo hasta identificar la causa. 22 objetivos y estados intactos.


## 2/12 — Resolución acotada de la discrepancia de nombres cortos

- Evidencia Windows del usuario (`READ_ONLY_COMPARISON`, 02/12/2026): plan `7b5b0aba758e3ba156f75488f8945a0753f8d95d557fa5a0d5efb0cc6589b7aa`, `historic_matches_registry=true`, `live_matches_registry=false`, referencia/lectura/comunes=64.327; cero UID añadidos o ausentes, 2 filas distintas y únicamente `name` en UID 2002100857 y 2002120123. Cero diferencias de nacimiento, CA, PA, nombre completo y restantes campos. `write_authorized=false`, `game_writes=0`. No se conocen los valores concretos de los nombres ni el mecanismo que provoca su variación.
- `beta_anual_nativa` recupera el plan histórico autenticado y construye una proyección temporal solo con los nombres históricos de esos dos UID; exige coincidencia completa con las filas históricas y su SHA posterior de 184 PA (proyección de datos, no escritura). Comprueba la huella contra SQLite de solo lectura, identificación única, carrera habilitada, calendario y ascendencia; reutiliza el filtro de todos los guardados con dos lecturas reales estables. El estado local del ensayo procede de esa comprobación; no modifica el estado ni los permisos del menú. Si aparece cualquier otra diferencia, candidato adicional o archivo incierto, bloquea. No es una autorización de producción ni una identificación universal.
- El contrato del escritor usa todas las filas reales, sin nombres sustituidos. Al cargar la copia (exactamente una carga nueva), se admite que varíen únicamente esos dos nombres observados; se recalculan huellas con las filas reales y se conservan los 13 objetivos exactos. El preflight, reserva, controles de población antes/después, CA intacta, auditoría de disco y bloqueo de repetición siguen vigentes. En Rust, únicamente la feature de ensayo deportivo proyecta dos nombres del archivo `historical_names.json` y exige la huella histórica fija completa antes de abrir acceso de escritura. Los otros ensayos y el registro general conservan sus reglas.
- 47 pruebas Python específicas correctas (5 nuevas respecto a las 42 anteriores incluyendo diagnóstico); 1 prueba Rust adicional preparada, compilación Windows pendiente. La prueba integral con nombres distintos en la copia utiliza sesión y escritor simulados. No se han ejecutado nuevas escrituras reales. La solución es acotada a los dos UID demostrados, no un permiso general para ignorar nombres. Se mantienen los 22 objetivos y estados (13 hechos, 8 parciales, 1 pendiente).
- Siguiente paso: validar compilación en Windows, comprobar que el ensayo llega a la confirmación `PREPARAR COPIA DEPORTIVA`, y solo tras autorización del usuario seguir el protocolo de copia. Si se detiene, conservar informe y logs; no borrar reserva ni repetir sin revisión. No es necesario reinstalar el menú ni reiniciar FM para aplicar este parche.

Regresión de esta corrección: 1.105/1.105 pruebas Python, incluidas las específicas y el diagnóstico anterior que ahora forma parte de `validar_release.py`. Ver `evidencia/correccion_nombres_girona_2028/`.


## 3/12 — Lector acotado y progreso del ensayo deportivo (base GitHub f16bd8a)

- La captura de Windows acredita `Poblacion historica contrastada` y la entrada al filtro de archivos de solo lectura, no su conclusión. El proceso 25996 (`beta_anual_nativa.py`) acumuló 821,81 s de CPU y 796,5 MB de RAM; avanzó 9,91 s de CPU en una muestra de 10 s. El menú instalado era otro proceso. No consta preparación de copia ni escritura. Se desconoce la operación/archivo exacto responsable y si el trabajo era útil.
- `match_sports_disk` conecta el filtro existente con `BoundedDisk` del menú: llamadas de cabecera y decodificación aisladas, límites de 30/120 s y presupuesto de 240 s para esas llamadas. Se muestran fase, archivo, contador de contenidos distintos y tiempo transcurrido; el informe registra traza, resultado e incertidumbres. El inventario y lectura viva mantienen sus controles propios (no hay límite absoluto de 240 s para todo el filtro). El filtro sigue contabilizando todos los archivos y releyendo inventario/población; un timeout no equivale a exclusión y bloquea la copia. No se altera el menú instalado, escritor, Rust ni registro.
- 52/52 pruebas Python específicas (5 nuevas) y 1.110/1.110 de regresión en Linux, con shim externo de importación Zstandard para la regresión. Ver `evidencia/lector_deportivo_f16bd8a/`. No se ha medido velocidad real ni ejecutado Rust/Windows en este avance. La caché persistente y la optimización del parser se mantienen pendientes de diagnóstico; no se han rebajado comprobaciones para acelerar.
- Próximo paso: cancelar el proceso anterior solo si sigue en la lectura sin confirmaciones posteriores, validar en Windows, comprobar que no existe reserva/copia antes de repetir y conservar el primer archivo/operación con timeout si ocurre. No reinstalar el menú, borrar reservas ni modificar originales. 22 objetivos y estados intactos (13 hechos, 8 parciales, 1 pendiente).

## 03/12/2026 — rutas de copia accesibles en FM

Base: lector acotado ya publicado (commit GitHub visible en captura del operador). Windows 52/52 Python, 19/19 Rust y compilación PASS. El ensayo avanzó hasta preparar copia; se movió a games para cargarla y el preflight se detuvo `BLOCKED_BEFORE_WRITE` con WinError 2. SHA original y copia movida iguales; el SQLite experimental consultado no existe. Se adapta exclusivamente el ensayo deportivo para crear copia y resultado de nombre fijo nuevo en games, manteniendo las evidencias en AppData. Rust valida la separación de rutas sin cambiar la política de población ni reserva. Recuperación explícita con informe y comprobación de ausencia de reserva/escritura; conserva el intento abortado y los archivos .fm. 57 pruebas específicas superadas en Linux (simuladas); nueva compilación Windows y escritura/persistencia real pendientes. No se cierran objetivos.

Regresión de esta actualización: 1.115/1.115 pruebas Python superadas en Linux; Rust no ejecutado. Ver `evidencia/copia_deportiva_en_games/`.


## Recuperación de persistencia tras WinError 123 (03/12/2026)

La captura Windows muestra filtro de 20 contenidos distintos en 34,8 s (`REGISTERED_POPULATION_CANDIDATE`), creación y carga de la copia en games, confirmación de los 13 PA y `PA VERIFICADO EN MEMORIA`. Tras Guardar como, VS Code introdujo la ruta con sintaxis PowerShell `& 'ruta'`; el lector la trató como nombre literal y falló con WinError 123. Estado `HELD_PENDING_PERSISTENCE`; **no repetir el escritor ni eliminar la reserva**. La existencia y contenido del resultado, la recarga y el cierre del ciclo todavía no están demostrados.

La nueva herramienta `python -B recuperar_persistencia_deportiva.py` se limita al informe exacto de este fallo, al plan, preflight y diario ya existentes, y a la reserva SQLite experimental pendiente. No crea una reserva ni ejecuta el escritor. Exige original y copia intactos, nombre de resultado fijo en games, SHA distinto del original, lectura viva estable en el mismo contador de cargas del plan y auditoría de disco mediante el decodificador de persistencia existente (hijos de hasta 180 s por archivo). Si pasa, solicita cargar el resultado exacto, abrir WDP y confirmar `RESULTADO RECARGADO`; contrasta nueva carga, dos lecturas completas de nacimiento/CA/PA y las huellas, verifica la reserva mediante `verify_copy` y comprueba el bloqueo por ciclo. Solo entonces actualiza el SQLite experimental, no el registro instalado ni los guardados. Conserva el informe abortado y emite otro informe; si falla, conservar todo sin repetir el escritor. Requiere que FM permanezca en el estado retenido, sin reinicio, avance ni recarga previa. Se admite ahora la sintaxis de ruta arrastrada sin ejecutarla, manteniendo las restricciones de ruta y alias.

63/63 pruebas específicas Python en Linux, incluidas 6 nuevas (recuperación simulada, disco incorrecto, recarga incorrecta, resultado ausente, informe incompatible y ruta arrastrada). No se ha ejecutado regresión completa ni Windows para esta actualización; Rust no cambia. Los 22 objetivos conservan sus estados hasta verificar la persistencia real.


## Recuperación después de una recarga previa (03/12/2026, base GitHub f3e011b)

Evidencia Windows por captura del operador: `DISK_VERIFIED_ONLY`, SHA `b3a26a86ecbef5c2ec9a47342885d8da42f61e5c39476fed41088a4f93fe1a63`, 63.516 contrastados de 64.327, 811 no decodificados, 13 cambios de PA (13 subidas, 0 descensos, +37), 0 cambios de CA detectados y dos `UnknownBuildWarning`. Se introdujo `RESULTADO CARGADO` en vez de `RESULTADO RECARGADO`; el programa canceló. El intento posterior bloqueó por contador de carga distinto al plan; el valor exacto todavía no se ha consultado. El resultado en disco está auditado, la persistencia tras recarga y el cierre anual aún no se han certificado.

Se añade modo explícito `--resume-after-reload SHA_AUDITADO` solo para una recarga previa adicional exacta. No modifica el plan ni el escritor: exige SHA idéntico al auditado, informe, preflight, diario y reserva originales, ascendencia, integridad de archivos, sesión vigente y población completa (UID, nacimiento, CA, PA) estable e igual a la esperada. Repite la auditoría de disco y solicita una nueva carga del resultado fijo; confirma con `SI` solo después de cargar y abrir WDP. Comprueba mismo PID, nuevo nonce y contador +1 respecto a la sesión observada, población posterior y bloqueo por ciclo. El recibo registra ambos contadores y modo de recuperación. El nombre cargado sigue siendo declaración del operador, no identidad nativa demostrada. Si el contador inicial no es plan+1 o falla otra comprobación, conservar evidencias; no forzar el registro. El modo normal mantiene sus requisitos previos.

71/71 pruebas específicas Python en Linux (8 nuevas); simulación de recarga previa y bloqueos ante modo ausente, contador incorrecto, SHA distinto, falta de nueva carga y población inicial/final distinta. No se ha ejecutado regresión global ni Windows en este avance. Rust no cambia. Sin nueva escritura de PA, sin tocar instalación u originales. No se cierran objetivos.


## 03/12/2026 — verificación viva de persistencia y recuperación con contador observado

Evidencia Windows por captura del operador: la auditoría de disco volvió a acreditar SHA `b3a26a86ecbef5c2ec9a47342885d8da42f61e5c39476fed41088a4f93fe1a63`, 13 subidas de PA (+37), cero CA detectados, 63.516 contrastados y 811 no decodificados (2 UnknownBuildWarning). La recuperación desde contador 5 observó una nueva carga pero bloqueó por población distinta. El diagnóstico posterior de solo lectura (contador del plan 4, contador observado 6) confirmó reserva `HELD_PENDING_PERSISTENCE`, dos lecturas completas estables, 64.327 UID comunes, cero añadidos/ausentes, cero diferencias de nacimiento/CA/PA respecto al resultado esperado y 13/13 objetivos correctos; cero escrituras durante el diagnóstico. La causa exacta de la discrepancia transitoria no está demostrada. La persistencia deportiva está respaldada por disco y lectura viva, pero aún no hay recibo de cierre ni bloqueo verificado del ciclo experimental; identidad nativa de guardado y producción siguen sin verificar.

Se añade `--observed-loads N` exclusivamente con `--resume-after-reload SHA_AUDITADO`: exige contador exacto de un diagnóstico, posterior al plan, SHA, diario/reserva originales y todas las comprobaciones anteriores. Sigue exigiendo una nueva carga observada del resultado exacto (PID/nonce/contador +1); tras ella se permiten hasta cinco pares de lecturas, con pausa de dos segundos entre pares fallidos y timeout individual existente del lector, solo en la misma sesión. Informa diferencias, exige dos lecturas completas iguales y todos los UID/nacimiento/CA/PA esperados; una discrepancia persistente o cambio de sesión bloquea. No altera el escritor, plan, registro instalado, guardados ni política de `verify_copy`. Solo puede cerrar la reserva experimental existente tras las comprobaciones. No repetir escritor ni cargar hasta que la herramienta lo solicite.

78/78 pruebas específicas Python en Linux (7 nuevas: contador explícito posterior, contador distinto, sin SHA, contador no posterior, estabilización de recarga, inestabilidad persistente y PA incorrecto persistente). No se ha ejecutado regresión global ni Windows para este parche; Rust no cambia. Los 22 objetivos y sus estados se conservan (13 completos, 8 parciales, 1 pendiente) hasta cierre y revisión formal de evidencias.

## 03/12/2026 · ciclo deportivo verificado e identificación general

- Evidencia Windows: el operador muestra el recibo final COPY_VERIFIED, 13 subidas de PA (+37), cero cambios de CA en el disco decodificado, `duplicate_blocked`, `originals_unchanged`, `copy_unchanged` y `result_live_verified` verdaderos. 63.516/64.327 jugadores en la auditoría de disco, 811 sin decodificar, dos avisos de build; el diagnóstico vivo previo verificó 64.327. No repetir escritor ni borrar reserva/diario. Se conserva una transcripción de la captura, no el informe original (aún no recibido).
- Base reconstruida del ZIP y parches hasta recarga estable: 1.593 SHA coincidentes. Reconocedor genérico `identidad_carrera.py`, CLI `identificar_carrera_automatica.py`, integración diagnóstica en el menú candidato (no instalada). Se separa SHA/checkpoint exacto, nombre corto variable y posible carrera por anclas de disco verificadas. No se confunde una carrera candidata con un padre, ni se abre la puerta de planificación/escritura.
- 34 pruebas nuevas (30 CLI/núcleo, 4 integración de menú), 1.170 Python de regresión PASS. Replay de metadatos históricos de 9 SHA distintos con etiquetas independientes Girona/A/B/C; sin nuevo acceso a FM, Rust o C#. Inventario actualizado. Ver IDENTIFICACION_AUTOMATICA_CARRERAS.md y evidencia/identidad_carrera_automatica_20261203/.
- Siguiente: validar el CLI de solo lectura sobre el resultado Girona ya existente y después sobre otras carreras disponibles. No hay que repetir las 13 escrituras. Generalizar anclas persistentes, demostrar identidad/ascendencia inequívocas y desplegar candidato solo tras revisión. Los 22 objetivos y sus estados se conservan (13/8/1).

## 03/12/2026 · candidato Girona validado en Windows

CLI real sobre el resultado deportivo: CAREER_CANDIDATE_ONLY, palabra 7180255, UUID Girona, cuatro anclas de esa carrera, 64.327 jugadores, 63.516 contrastados, 811 sin decodificar, 50,2 s. Sin errores de metadatos ni conflictos de palabra; cero escrituras, todos los permisos falsos. Evidencia transcrita en `evidencia/identidad_carrera_automatica_20261203/VALIDACION_WINDOWS_GIRONA.md`. Siguiente: controles de separación A/B sobre archivos existentes; no crear partidas, no registrar y no repetir escritor. Sin cambios ejecutables ni nueva regresión; estados 13/8/1.


## Controles de separación A/B y diagnóstico de estabilidad (03/12/2026)

Ver `evidencia/identidad_carrera_automatica_20261203/CONTROLES_A_B_WINDOWS.md`. B desconocida correctamente, A inconclusa; nueva salida de discrepancias y único reintento íntegro del CLI ante diferencia exclusiva de huella, nunca ante cambio de sesión, inventario o registro. 43 pruebas específicas/empaquetado/menú PASS en Linux, 8 nuevas; sin regresión completa nueva. Sin escrituras. Repetir solo A en Windows.


## 03/12/2026 · control A final y auditoría de ascendencia observada

- A: CAREER_CANDIDATE_ONLY, palabra 9694864, seis SHA compatibles, 15.941/15.941, 42,8 s, primer intento; sin permisos ni escrituras. Evidencia transcrita en CONTROL_A_FINAL_WINDOWS.md. A/B/Girona no se repiten.
- Nueva auditoría offline reutiliza registro observado persistente y ZIP, proyecta en una copia temporal y contrasta SHA por SHA con informes de identidad. Sin seleccionar padre/checkpoint ni modificar producción. 10 nuevas, 49 CLI/empaquetado y 50 menú/continuidad PASS; sin regresión completa nueva. Ver AUDITORIA_ASCENDENCIA_OBSERVADA.md. Pendiente ejecutar auditoría de las evidencias del operador; sin despliegue.


## Identificación multifactor adaptativa (03/12/2026, base ba44881)

La auditoría Windows no encontró ZIP/SQLite observado; la captura posterior sí contiene eventos LOAD y hash de WDP_MODO_A.fm, sin prueba nativa de bytes cargados. Se reutilizan observador, puerta completa, reconocedor, parser de resumen y lector aislado; se añade integración de nombre fresco/cursor con perfiles SHA-bound de fecha, configuración y club. No se altera la clasificación base ni se elige padre; sugerencia de archivo solo con nombre único, contexto válido y cobertura 100%. Los otros candidatos se conservan, modalidades UNKNOWN, caché en memoria y límites de lectura. 15 nuevas pruebas, 1.203 Python en regresión PASS; 57 específicas repetidas tras reforzar el caso CLI. Ver `IDENTIFICACION_MULTIFACTOR.md` y evidencia. Windows y despliegue pendientes. No modificar instalación ni guardar/avanzar; prueba focalizada A.


## 03/12/2026 · persistencia de identidad multifactor observada (base b31d66b)

- A validada en Windows: `MULTIFACTOR_FILE_CANDIDATE_ONLY`, SHA 302141e5…, seis compatibles, 15.941 jugadores, 48,9 s, contexto sin errores y permisos falsos. Evidencia transcrita en `evidencia/identidad_observada_persistente_20261203/MULTIFACTOR_WINDOWS.md`.
- `--record-observation` captura únicamente el gate multifactor resuelto, con evento fresco, sesión y cursor estables y perfil SHA/fecha/palabra comprobado. Guarda ZIP y grafo SQLite en AppData separado, incorpora perfiles persistentes y no modifica producción. `--local-observations` audita esa carpeta en copia temporal. Reproduce LOAD→SAVE histórico con perfiles reales archivados, dos nodos y una arista, sin padre nativo. 10 pruebas nuevas, 1.213 Python PASS en los 12 grupos; ver logs.
- Falta una transición real observada, no inferirla de los informes anteriores. Cargar A solo para captar el origen y, con autorización, Guardar como copia nueva exclusiva. No escribir PA, guardar encima del original, registrar ni desplegar todavía. Estados 13/8/1.


## 03/12/2026 · transición observada real y captura automática fuente (base b8e68a7)

- Windows: observaciones 2, nodos 2, aristas 1, referencias contextuales 2, ambas fuentes presentes; origen 6 y destino 7 candidatos poblacionales. Todos los permisos falsos, cero escrituras WDP. Evidencia transcrita, no informe original. No repetir la transición.
- Auditoría `--persistent-only` desde copia SQLite sin abrir ZIP, corroboración histórica del SHA/perfil y arista SAVE por run/cursor, separada del resultado poblacional. Ningún padre de producción seleccionado. Menú fuente: adaptador automático opt-in al mismo registro aislado, correlación de nombre para checkpoint registrado exacto sin cambiar gate, guardas de sesión y deduplicación. No desplegado, marcador no creado.
- 138 pruebas específicas PASS (11 nuevas), última regresión general 1.213. Ver `OBSERVACION_AUTOMATICA_IDENTIDAD.md` y evidencia. Próximo: auditoría Windows sin FM, después preparar despliegue reversible autorizado. 22 objetivos y estados 13/8/1 conservados.

## 03/12/2026 · ascendencia persistente corroborada y despliegue preparado

- Windows: `RECORDED_SAVE_PARENT_CANDIDATE_ONLY` para SAVE 42, padre y destino SHA explícitos, carrera común, cero escrituras WDP, permisos falsos. Captura parcial; cabecera de auditoría no visible. No repetir prueba anterior. Ver `evidencia/despliegue_observacion_20261203/PERSISTENCIA_WINDOWS.md`.
- Reutilizar actualizador reversible `actualizar_menu_beta.py --observe-save-events`. Nuevo gestor de opt-in verifica menú activo, recibo/huellas de fuentes, marcador de eventos ligado a DLL y aislamiento respecto a FM/games. Desactivación conserva observaciones. 32 pruebas Linux (6 nuevas), no regresión general ni compilación real. Pendiente autorización de actualización, activación y captura residente de solo lectura sobre A después de reiniciar FM. No habilitar producción. Ver `OBSERVACION_AUTOMATICA_IDENTIDAD.md`. Los 22 objetivos y estados 13/8/1 se conservan.

## Captura residente validada y candidato de cobertura parcial (03/12/2026)

La captura del operador confirma `MENU_MULTIFACTOR_READ_ONLY`, PID 29160, loads=1, LOAD de A, una captura automática; se conserva el grafo de dos nodos y una arista desde SQLite. Ver `evidencia/identidad_parcial_20261203/CAPTURA_RESIDENTE_WINDOWS.md`. No repetir A ni el escritor.

Se incorpora una salida diagnóstica separada `MULTIFACTOR_PARTIAL_FILE_CANDIDATE_ONLY` para un LOAD fresco y correlacionado con nombre único, SHA, contexto de disco validado y puerta poblacional existente (al menos 95% de población contrastada, faltantes exclusivamente indecodificables, sin incertidumbres). Se preserva `file_candidate=null`, sin selección de checkpoint/padre, registro de observaciones o escritura. Se publica `partial_file_candidate` y cobertura explícita; el evento pierde vigencia al cambiar cursor/sesión o caducar. No se admite SAVE parcial ni se altera la captura completa. No convierte los 811 indecodificables del Girona en coincidencias.

111 pruebas del menú PASS (7 nuevas); 60 CLI/empaquetado/activación, 58 sin error y 2 errores de dependencia `backports.zstd` en Linux 3.13. Sin nueva regresión general ni compilación nativa; validar grupos en Windows 3.14. Probar solo CLI de lectura sobre el resultado Girona ya existente con LOAD fresco, sin `--record-observation`, sin guardar o desplegar. La cobertura parcial aún no permite introducir relaciones en SQLite ni producción. Los 22 objetivos y estados 13/8/1 permanecen.


Avance 12/14/15/18/21 (03/12/2026): Girona Windows c4dca6f valida identificación multifactor parcial (63.516/64.327, 51,4 s, sin permisos). Se incorpora persistencia de recibos LOAD parciales en SQLite aislado, sin grafo ni producción; captura residente fuente pendiente de despliegue autorizado. 116 pruebas menú PASS, 5 nuevas, 83/85 raíz (2 errores dependencia Linux). No repetir escritor. Pendientes captura parcial residente, SAVE completo automático, optimización, identidad/ascendencia nativa y producción. Los 22 objetivos y 13/8/1 se mantienen. Ver `OBSERVACION_AUTOMATICA_IDENTIDAD.md`.


## 03/12/2026 · captura parcial residente y calendario anual condicionado (base 523cd50)

- Captura Windows confirma 1 LOAD automático parcial Girona, 63.516/64.327, PID 19364, SHA resultado deportivo, cero escrituras. Evidencia transcrita, no SQLite original. No repetir carga ni escritor.
- Se añade proyección de calendario condicional desde la raíz de la carrera candidata, separada del planificador, registro aplicado y escritor. Auditoría offline del recibo existente con SQLite ro; no verifica estado vivo. Se optimiza lectura contextual manteniendo SHA antes/después, un índice en lugar de dos.
- 10 pruebas nuevas, 26 raíz y 94 menú PASS; 36/38 reconocedor por dos errores dependencia Linux. Sin nueva regresión completa ni despliegue. Ver `CALENDARIO_IDENTIDAD_CANDIDATA.md`. Estados 13/8/1 intactos.

## 03/12/2026 · calendario Windows validado y consulta de ciclo experimental (base b1e1c24)

- Captura Windows confirma ciclo candidato Girona 2028, 20/06/2028 y próxima fecha 20/06/2029, cero escrituras.
- Auditoría offline cruza recibo parcial y registro experimental existente: SHA exacto frente a otras ramas, reserva sin resolver, ciclo futuro sin linaje probado. Reutiliza el lector de ciclos; no toca el escritor, bases de datos ni menú instalado. No equivale a historial aplicado de producción.
- 8 pruebas nuevas, 34 CLI y 67 menú/pipeline PASS en Linux. Pendiente comprobar resultado real SQLite Windows sin carga ni escritura. Sin nueva regresión general. Ver `CALENDARIO_IDENTIDAD_CANDIDATA.md`. 13/8/1 conservados.

## Previsualización deportiva anual genérica (03/12/2026, base remota ae17b16)

Windows confirma `EXACT_EXPERIMENTAL_RESULT_VERIFIED`, 2028, SHA de resultado y plan coincidentes, repetición experimental bloqueada si misma carrera, sin permisos. Se integra CLI offline de pareja anual registrada con el motor oficial existente, calendario e historial experimental. No se selecciona padre ni se reserva/escribe: bloquea ciclo repetido, reserva pendiente, historial ausente, pareja incompatible y futuro sin vínculo; comprueba el inicio posterior al resultado vinculado, hashes y estado antes/después. Alcance automático estructural conservador, no verifica profundidad ni modalidad; conserva selección supervisada para formatos complejos. 14 pruebas nuevas, 128 específicas PASS en Linux (61 raíz y 67 menú); no nueva regresión general/Rust ni prueba de otra pareja real. Ver `CICLO_DEPORTIVO_GENERICO.md` y evidencia correspondiente. Validar offline Windows; no repetir Girona 2028, no reinstalar. Los 22 objetivos y 13/8/1 se mantienen.

## Reproducción deportiva multiplataforma (03/12/2026)

Windows: 60/61 pruebas deportivas superadas; `test_real_divisions_replay` falló en igualdad exacta del informe. La causa exacta de Windows queda pendiente: diferencia decimal sugerida por captura. Se reproduce offline una diferencia de un ULP en exp con decisiones idénticas. La prueba admite exclusivamente residual finito con tolerancia absoluta 1e-12; todos los demás campos y tipos se comparan exactamente, incluido PA/CA, orden, UID y permisos. Dos nuevas pruebas; 63 raíz + 67 menú PASS Linux. No cambia motor, fixtures, ni partidas. Validar ambos grupos Windows antes de confirmar los dos parches juntos; si falla, el test muestra ruta del primer campo discrepante. Mantener 22 objetivos y 13/8/1.

## Alcance estructural y escalado estadístico (03/12/2026, base remota 291ac84)

Windows confirma la validación deportiva genérica y sincronización. Se refuerza el recuento exacto de parejas de equipos en la selección automática, solapamientos simultáneos e IDs candidatos duplicados; la cobertura de países y profundidad se publica sin afirmar nivel/modalidad. Los metadatos Girona archivados muestran solo 4 referencias estructurales, 4/13 países y 17 niveles mínimos candidatos (déficit mínimo 13). Austria sigue retenida: 132+60 encuentros y 3 adicionales. Se indexan estadísticas por club/año en vez de recorrerlas por club; se conservan resultados históricos, fórmulas, PA/CA y permisos. 185 pruebas específicas PASS Linux (9 nuevas), no regresión general/Rust ni nueva lectura FM. Ver `ALCANCE_ESTRUCTURAL_Y_ESCALADO.md`. Estados 13/8/1 sin cambio; siguiente mapeo de divisiones y cobertura de transferencias/ventanas, sin repetir ensayos de escritura.

## 03/12/2026 · niveles y fases (base remota 81cf629)
- Windows supera validación de alcance y estadísticas; captura acredita commit, push y 16 pruebas de perfil. Árbol local de referencia verificado (1.700 huellas).
- Selector explícito: fase regular máxima única con revalidación de filas, excluye rivales de fases extra del conjunto de clubes, no de sus estadísticas oficiales; mantiene selección automática anterior y expone candidatos multietapa retenidos. Auditoría exacta del alcance declarado histórico: 17 referencias, 12 niveles, 8 países, 8 sin ID de base de datos. No extrapolar a otras carreras. 207 pruebas específicas PASS Linux, 11 nuevas; pendiente Windows y pruebas reales de nuevos formatos. Ver `NIVELES_Y_FASES_DIVISION.md`. Sin cambios de instalación, partidas ni permisos; 22 objetivos 13/8/1.

## 03/12/2026 · referencias de grupos sin ID y movilidad (base Windows b1000da)
Windows acredita validación de niveles/fases, 16 pruebas de perfil visibles, main limpio. `perfil_grupos_sin_id.py`: 8/8 perfiles históricos sin ID recuperados por composición de UID de clubes, país, temporada, fechas, fixtures y tabla; 11 perfiles de catálogo elegibles, 325 retenidos. Comparación entre catálogos candidata, sin extrapolar etiquetas ni permitir selección automática. `auditar_movilidad_oficial.py`: 456 cambios de equipo, 367 con actividad multiclub archivada, 304 con ambos equipos extremos, 11 con minutos fechados, cero etapas anuales verificadas. Se incorporan secuencias parciales de actividad por club y retención de días ambiguos entre competiciones; no sumar temporadas ni generar PA por movilidad sin cobertura. 264 pruebas específicas PASS (17 nuevas), evidencias y documentación; Windows y regresión general pendientes. No modificar instalación/partidas/escritor. Ver `GRUPOS_SIN_ID_Y_MOVILIDAD.md`. 22 objetivos y estados 13/8/1 intactos.

## 03/12/2026 · Partidos fechados y cobertura (base Windows 4b6aa68)

Validación de grupos y movilidad Windows confirmada por captura: 56 pruebas de motor, main sincronizado y árbol limpio. 1.720 huellas de la base local equivalente verificadas. Nuevo lector diagnóstico offline de partidos retenidos en el Girona histórico, índice por referencia de fase/competición, fecha y rival, identidad y contadores comprobados; rechaza colisiones y días duplicados. Separa 20 pares referencia-temporada declarados de categorías desconocidas; no mezcla amistosos/filiales con oficiales ni suma acumulados. 279 pruebas específicas Linux PASS (15 nuevas); la lectura real del .fm y clasificación de copas/continental pendientes. Ver `PARTIDOS_FECHADOS_Y_COBERTURA.md`. Mantener 22 objetivos, 13/8/1; sin instalar, escribir ni repetir ciclo deportivo.

## Contraste de partidos y acumulados reales (03/12/2026, base árbol f813c803)

- Informe Windows recibido, conservado exactamente comprimido (SHA JSON f770060d…); 10.465 filas, 1.174 dentro del período vinculadas, 1.052 aceptadas, 114 jugadores y 483 claves de encuentro. 874 filas de liga candidata, 178 sin clasificar; 107 retenidas sin fixture válido único y 15 con contadores inválidos. 969 apariciones enero–junio 2028. 34 móviles, tres con varios clubes. 2 avisos de build no reconocido; no se presume cobertura anual.
- Nuevo `contrastar_partidos_acumulados.py` coteja el informe real con candidatos previos del mismo par; 57 comunes, 3 igualdades y 54 parciales de liga, 26.890/84.727 minutos, ningún exceso. Nueve comparaciones hipotéticas copa+continental compatibles, no prueban oficialidad. 17 referencias-temporada desconocidas, ocho con contexto archivado; no inferir nombres ni categoría. No sumar fuentes ni proponer penalización por ausencia de filas.
- 9 pruebas nuevas, 288 específicas PASS en Linux (165 raíz, 67 menú, 56 motor). Sin nueva regresión general/Rust ni cambios en partidas, instalación, motor o escritor. Validar offline Windows; ver `CONTRASTE_PARTIDOS_Y_ACUMULADOS.md`. 22 objetivos y estados 13/8/1 sin cambios.


## 03/12/2026 · acumulados por club y calendario por perfil (base Windows 1db52ad)

- Captura Windows confirma `VALIDACION DE PARTIDOS Y ACUMULADOS SUPERADA`, main sincronizada, 56/56 motor, 12 archivos en commit `1db52ad`. Base local equivalente por árbol exacto `4597606e8ae855bdab60bda0887a9000a88c30d9`, 1.734 huellas originales verificadas.
- Nuevo `auditar_acumulados_movilidad.py`: 456 cambios de equipo, 446 con filas vinculables, 959 grupos UID/club/equipo en 312 clubes; 1 cambio de índice del lector. 292/306 acumulados archivados candidatos; 12 referencias no resueltas, 2 duplicados como causa primaria. 152 filas con slot no resuelto.
- Cruce con perfiles de tabla del mismo par y mapeo declarado: 280 calendarios candidatos adicionales (47 ordinarios y 233 sin ID, vía aislada sin relajar plan genérico). 49 acumulados positivos frente a 16, 38 jugadores y 11 multiclub; 585 grupos sin acumulados activos completos válidos, 323 fuera de calendario. No existe aún suma anual verificada.
- 299 pruebas específicas Linux PASS (176 raíz, 67 menú, 56 motor), 11 nuevas; replay PA intacto. Ver `ACUMULADOS_MOVILIDAD_Y_CALENDARIO.md`. Sin instalar, sin escrituras, sin regresión general ni Rust. No se necesita nueva extracción de .fm. Mantener 22 objetivos y 13/8/1.


## 03/12/2026 · recibos persistentes de continuidad residente (base Windows 282ffb7)

- Captura Windows confirma `VALIDACION DE ACUMULADOS DE MOVILIDAD SUPERADA`, main sincronizada, 56/56 motor visibles, 11 archivos, commit `282ffb7`. Árbol equivalente `f2bf26ebbc64592a4cee62428b40c02ab4e11e47`, 1.741 huellas originales verificadas.
- Priorizar 14/15 sin rebajar aceptación. `observed_receipt` conserva procedencia de capturas completas revalidadas, no depende de retención ZIP; distinguir CLI/menú en deduplicación. Sin elevar parciales ni abrir producción.
- Auditoría nueva usa copia temporal de SQLite, correlaciona LOAD/SAVE residente con padre observado y recarga en otro proceso. 469 pruebas específicas Linux PASS (58 raíz, 411 menú; 13 nuevas), migración solo en copia temporal y replay de perfiles históricos. Ver `CONTINUIDAD_RESIDENTE_PERSISTENTE.md`. Sin nueva regresión general o Rust. Despliegue autorizado y ensayo agrupado Windows pendientes; 22 objetivos y 13/8/1 intactos.


## 03/12/2026 · cierre de SQLite temporal en Windows

Capturas: 58 pruebas raíz PASS y 410 de 411 menú; `WinError 32` en limpieza del directorio de `test_integrated_registered_event_history_real_replay`. `self.addCleanup(reg.close)` se ejecutaba después de `TemporaryDirectory.__exit__`. Cambio exclusivamente de test: `ExitStack` y `closing` liberan SQLite antes de borrar, incluso si falla una aserción. Comprobación instrumentada reproducible: antes FAIL y después PASS; 58 raíz + 411 menú PASS Linux. No se repite escritor ni se altera instalación/partidas, código funcional o condiciones de aceptación. Validación Windows y despliegue autorizado pendientes; estados 13/8/1. Ver `evidencia/continuidad_residente_20261203/cierre_sqlite/`.


## 03/12/2026 · bloqueo de SAVE residente (Windows 5d4be86)

469 pruebas Windows superadas. LOAD A automático corroborado; primer SAVE con `.fm.fm`, segundo con nombre correcto sigue `DESTINATION_PARENT_NOT_CORROBORATED`. Destino `WDP_CONTINUIDAD_20261203_125032.fm` leído, ausente de SQLite, sin recibo/arista. No repetir guardado. Leer `documentacion/BLOQUEO_GUARDADO_RESIDENTE.md`; corrección del indicador SAVE independiente del padre y nuevo auditor retrospectivo offline de ambos ZIP, eventos y SQLite existente. 103 pruebas específicas Linux PASS (4 nuevas). Pendiente informe real y causa exacta. Sin cambiar TTL, permisos, menú o escritor. 22 objetivos, 13/8/1 intactos.

## Captura temprana del SAVE tras prueba limpia (03/12/2026)

Prueba real `WDP_PRUEBA_LIMPIA_01.fm`: LOAD residente corroborado; SAVE nombrado seguido de SAVE sin nombre a +15,727 s; captura posterior válida en tiempo pero sin candidato de archivo ni registro. Informe Windows archivado intacto. Nuevo capturador optativo independiente del ciclo pesado y recibos de bytes aislados, más caché LRU acotada. 426 menú y 82 específicas Linux PASS (15 nuevas, conjuntos solapados). Pendiente Windows, latencia y unión segura con la ascendencia. No repetir guardados ni desplegar sin autorización; no cambiar permisos. Ver `CAPTURA_SAVE_TEMPRANA.md`.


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

Base Windows `0592501` (192 pruebas PASS, sincronizado). El ciclo local admite una primera ventana corta solo cuando puede analizar una temporada completa estrictamente interior y no hay actividad inicial/archivada relevante; resto de casos retenidos. Se comparte la conversión de objetivos PA con el ensayo nativo sin generar un plan autorizado. 255 pruebas específicas Linux PASS (nueve nuevas); 13 subidas (+37) en reproducción archivada Girona, CA intacto. Regresión general: 1.400/1.402; dos errores por dependencia `backports.zstd` ausente, Rust no ejecutado. No se modifica la instalación ni los guardados y producción sigue bloqueada. Próximo: integración con coordinador anual y prueba agrupada sobre copia autorizada. 22 objetivos y 13/8/1 intactos (59,1%). Ver `documentacion/PRIMERA_TEMPORADA_Y_PROPUESTAS_PA.md` y `evidencia/primera_temporada_20261203/`.

## Integración del coordinador deportivo con el contrato nativo (03/12/2026)

Windows `abad5f3`: 255 pruebas PASS y main sincronizada según captura. El coordinador existente admite el motor oficial con perfil confirmado en el flujo registrado de copia supervisada (`--official`) y un recorrido local observado de preflight de solo lectura (`--observed`), sin admitir UUID local en producción. 335 pruebas específicas Linux PASS, 6 nuevas; reproducción Girona conserva 13 propuestas (+37 PA, CA intacto), con recibos, sesión y persistencia simulados. Sin nueva escritura real, ejecución Rust, regresión general ni instalación. Ver `documentacion/COORDINADOR_DEPORTIVO_NATIVO.md`. Siguiente hito funcional: un ciclo completo en copia autorizada y conexión residente, sin repetir ensayos A/B. 13/22 (59,1%), 8 parciales y 1 pendiente; no se acreditan cierres adicionales.

### 03/12/2026 — candidata Beta Personal 0.1

Se acota la primera entrega a una carrera real, alcance jugable confirmado y
ciclo anual supervisado, con el motor oficial ya integrado. Rutas nuevas en
`games` para copia/resultado de cada UUID/año, diario y reserva en AppData,
conservación del inventario original y exclusividad de rutas. Control único
`WDP_BETA_PERSONAL.cmd` con confirmaciones explícitas. Se conservan las vías
históricas. 172 pruebas Python seleccionadas PASS, una prueba Rust nueva
preparada, no compilada aquí. No se modifican partidas ni instalación. La
candidata requiere compilación Windows y ciclo real antes de considerarse
jugable; los 22 objetivos y el porcentaje estricto permanecen sin cambio.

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
