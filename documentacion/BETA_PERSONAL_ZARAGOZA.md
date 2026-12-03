# Beta Personal 0.1 — Real Zaragoza, primera temporada

Referencia original aportada por el usuario el 03/12/2026: `Zaragoza_LONG_SAVE.fm`,
98.111.110 bytes, SHA256 `8e16def5dc33719d326d6d05334096c35f96bc4387d5a6dbb35695f5786e47b5`,
fecha de juego 13/07/2026, build 27.1.1+2511875. El resumen identifica Real
Zaragoza. No se guarda ni distribuye el FM en el repositorio. El lector de disco
obtuvo 150.984 registros de jugador, de los que 149.048 tienen UID, nacimiento,
CA y PA; no se ha contrastado aún el recuento y los valores nativos en memoria.
Dos UnknownBuildWarning; análisis local con adaptador libzstd ya archivado.

La configuración de las capturas del usuario es 12 países masculinos jugables,
21 niveles, seis países femeninos Solo ver (excluidos, no hace falta eliminarlos).
Se han encontrado 26 grupos candidatos, 482 clubes distintos y 8.820 partidos
inicialmente programados, todos sin jugar y con fechas posteriores al inicio.
El calendario de ligas divididas puede ampliarse durante la temporada. El
catálogo anterior tenía solo 18 grupos con ID de competición: faltaban Bélgica
(ref 0), dos grupos de Primera Federación (6026/6027) y cinco de Segunda
Federación (6400–6404). El club del Zaragoza aparece en 6027. Los ocho grupos
no tienen ID de base de datos en el lector, pero sí referencias locales,
composición exacta de clubes y calendario regular. No se inventan IDs. La
etiqueta de división/grupo es una identificación candidata a confirmar por el
usuario en FM, no una inferencia nativa de nivel o modalidad.

## Inicio de la carrera

1. Aplicar la candidata acumulativa y superar las pruebas Python y la compilación
   Rust en Windows. No es preciso instalar otro menú.
2. Conservar `Zaragoza_LONG_SAVE.fm` sin sobrescribir. Cargar ese archivo exacto
   en pausa, abrir WDP > Temporada, `WDP_BETA_PERSONAL.cmd`, opción 1, arrastrar
   el archivo exacto; seleccionar 0 únicamente si todavía no está registrado,
   nombre Real Zaragoza, confirmar REGISTRAR. Activar WDP en el menú instalado.
3. Con la misma sesión, abrir WDP > Temporada y ejecutar
   `WDP_BETA_PERSONAL.cmd --personal-scope evidencia/beta_personal_zaragoza_20261203/alcance_inicial.json`.
   Opción 4; confirmar las ligas masculinas jugables (SI) y revisar los 26 grupos
   (lista de clubes en `lectura_inicial.json`). Solo confirmar `CONFIRMAR ALCANCE`
   si corresponden a su configuración. La herramienta verifica SHA, fecha,
   configuración, composición, calendario inicial y UUID registrado antes de
   crear un perfil local nuevo; nunca sustituye un perfil anterior.
4. Después de alta y perfil correctos, jugar desde una copia de juego normal,
   conservando el archivo inicial. No hace falta simular ni crear partidas de
   ensayo. No modificar la configuración de ligas durante esta primera temporada.

## Primer ciclo

20/06/2027 (342 días desde el inicio), conservar un nuevo checkpoint anual,
registrarlo explícitamente como descendiente real. El coordinador oficial usa el
perfil personal y vuelve a leer los dos FM. Solo para primera temporada corta:
identifica cada grupo por país, año y conjunto exacto de UIDs de clubes; si hay
ID conocido, exige también coincidencia. Comprueba que se han disputado los
emparejamientos iniciales, final completo y tabla total coherente (o partición
sin solapamiento de tablas acumuladas), etapas enlazadas, fechas interiores y
sin duplicar clubes. Los grupos sin ID se admiten en el plan de calendario solo
por este camino explícito. Se mantienen los criterios de estadísticas del motor
oficial y las comprobaciones del escritor. Si un grupo no se resuelve, informa
el bloqueo y no escribe. El perfil no habilita por sí mismo la escritura. La
opción 3 calcula previa oficial; la opción 5 sigue exigiendo autorización de
copia y verificación de persistencia. El resultado anual real puede necesitar
ajustes por formatos de fases, cambios de composición, tablas, identidad de
jugadores y cobertura de estadísticas; no se certifica cobertura efectiva de
los 482 clubes. El perfil de la primera temporada no se reutiliza sin revisión
tras ascensos/descensos; para ciclos posteriores se requiere una vía anual
validada. No se altera el motor ni se habilitan bajadas de PA bloqueadas.

Evidencia inicial: `evidencia/beta_personal_zaragoza_20261203/`. El manifiesto
se volvió a validar contra el FM real (26 grupos, 482 clubes, 8.820 partidos).
199 pruebas específicas Linux PASS (15 nuevas; final de temporada sintético),
Rust, alta viva Windows, perfil en Windows y ciclo real pendientes. No se
modificó la partida ni la instalación. 13/22 objetivos universales (59,1%),
sin cierres adicionales; hito personal separado sin porcentaje inventado.
