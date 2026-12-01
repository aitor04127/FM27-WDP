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
