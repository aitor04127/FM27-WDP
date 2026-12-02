# Beta deportiva supervisada

## Primera prueba

Extrae el proyecto completo en una carpeta nueva. Con Python 3.12 o posterior, abre **PROBAR_BETA_DEPORTIVA.cmd**. La prueba por defecto recalcula la muestra del Girona que viene en el paquete. Al terminar verás los conteos, hasta cinco propuestas de ejemplo y la ruta del JSON completo en una carpeta temporal. Puedes abrir el informe con un editor. Cada jugador vinculado tiene su PA actual, la PA propuesta o un motivo de retención. Una propuesta vacía significa que el motor no pudo evaluarlo. El comando admite una ruta JSON nueva mediante `--salida`.

## Dos copias de una carrera

Para analizar tus propias copias de una misma carrera, sepáralas por una temporada de 365–366 días y usa la misma versión compatible de FM27 (27.1.1+2511875). A ser posible usa la fecha anual acordada del 20 de junio en ambas. La prueba del Girona usa el 21 de junio. El lector incluido requiere el módulo Zstandard de Python 3.14 o su dependencia backports-zstd en Python 3.12/3.13. La demostración por defecto solo necesita Python. Ejecuta los comandos desde la carpeta extraída. El primero enumera las referencias candidatas con ejemplos de clubes.

```powershell
python -B beta_deportiva.py --copias "inicio.fm" "final.fm" --salida referencias.json
```

Comprueba las divisiones que corresponden a tu configuración y pasa sus referencias. En la pareja del Girona usada para el desarrollo, 51, 293 y 124 corresponden a las muestras de España, Austria y Brasil. En otra carrera comprueba su correspondencia. El cálculo incluye ligas jugables y visibles. En calendarios que cruzan temporadas se toman los clubes presentes en ambas. Se descartan calendarios ambiguos.

```powershell
python -B beta_deportiva.py --copias "inicio.fm" "final.fm" --divisiones 51 293 124 --salida mi_previa.json
```

El lector obtiene estadísticas de liga, copa y continental, contrasta los acumulados de club y compara jugadores de edad, posición y capacidad similares. El informe separa las retenciones estadísticas, los problemas de identidad y la falta de muestra o de comparables. Los avisos del lector se conservan. La selección de referencias es supervisada. La pertenencia de las dos copias a la misma carrera debe comprobarla quien las selecciona.

## Cómo interpretar las bajas y los cambios de equipo

El contraste adicional cruza partidos fechados con el calendario por competición, día y rival. Cuenta minutos en ligas declaradas y primeros equipos cuando existe una sola correspondencia. Las fechas límite, los registros contradictorios y una asignación ambigua se descartan. Un jugador ausente puede haber jugado partidos que el guardado ya no conserva. Los minutos observados son parciales y pueden incluir clubes distintos. No se suman a los acumulados porque podrían contar dos veces el mismo partido. Esta lectura diagnóstica no fija fechas de traspaso ni convierte pocos minutos observados en una bajada de PA. Falta acreditar la disponibilidad y el período completo antes de activar reducciones por inactividad.

## Alcance de la entrega

La beta permite comprobar el cálculo y sus exclusiones sin instalar nada en FM. El escritor y el registro de aplicación anual siguen pendientes de integración y validación de extremo a extremo en Windows. Los comandos históricos de instalación y escritura no forman parte de esta prueba. La hoja de ruta de 22 objetivos continúa en HOJA_RUTA_1_0.md.

## Resultado reproducido con Girona

La lectura de las dos copias y el cálculo a partir de sus capturas coinciden en los 500 jugadores vinculados y las 230 evaluaciones. El motor propone 13 subidas, 217 valores iguales y ninguna bajada. De los otros 270 jugadores vinculados, 105 tienen muestra estadística insuficiente, 39 pertenecen a una división con pocos jugadores comparables y 126 carecen de suficientes pares para su perfil. Las exclusiones estadísticas previas y las de identidad aparecen por separado en el JSON.

El lector devolvió 10.465 registros individuales de partidos retenidos en la copia final. En la muestra se pudieron atribuir minutos fechados a 76 jugadores. Para 17 se observaron al menos 900 minutos. Cuatro de esos 17 quedaron fuera de los 500 vinculados en la evaluación anual. Esto explica por qué la ausencia de una fila anual no acredita inactividad. Entre los 57 jugadores con ambas fuentes disponibles, en ninguno los minutos fechados aceptados superaron el acumulado oficial.

Se ejecutaron 1.081 pruebas Python en Linux. Para el contraste directo de los archivos se usó Python 3.13, el lector incluido y un adaptador temporal de laboratorio a libzstd; el adaptador no se distribuye. Se conservó la lectura estricta de fmsave. El lector advierte de cobertura parcial de la compilación de FM. Los resultados y los registros están en evidencia/beta_deportiva_supervisada. Quedan pendientes la compilación nativa y la prueba del menú en Windows.


## Continuación

La evaluación de 13 propuestas se conecta al plan nativo mediante el mismo puente que la simulación. La nueva ruta experimental no sustituye la previsualización ni cambia las fórmulas; la escritura deportiva real está pendiente de Windows. Ver `BETA_DEPORTIVA_NATIVA.md` para los comandos separados de validación y ensayo autorizado.
