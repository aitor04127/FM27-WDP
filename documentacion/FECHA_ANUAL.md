# Política de fecha anual — WDP 1.0

Decisión del usuario: la actualización tendrá una fecha común anual, 20 de junio por defecto, dentro del calendario de Football Manager. Incluir ligas masculinas seleccionadas (jugables y visualizables), excluir femeninas y no seleccionadas. No se requiere cierre oficial, fin de fase regular ni playoffs. Calendarios y tablas pueden seguir aportando contexto y evidencia de rendimiento, sin ser una condición temporal obligatoria. No modificar CA.

## Implementación de desarrollo

`codigo/menu_0982/fecha_anual.py` valida la fecha real del juego y la cadena registrada, calcula el ciclo anual por año de vencimiento, permite alcanzar o saltar la fecha y publica `annual_schedule` desde `UnifiedWorker`. Mantiene intactas las propuestas anteriores. La fecha no certifica identidad nativa, alcance, datos, escritura ni persistencia. El resultado `DATE_REACHED_READ_ONLY` es diagnóstico, no permiso de aplicación. Antes de la primera fecha posterior al alta se devuelve `WAITING_FIRST_ANNUAL_DATE`; si se omiten varios años, solo se considera el último ciclo vencido, no una cola de retroactividad. El registro inicial se usa como límite conservador, no prueba de fecha de creación de carrera.

Configuración de desarrollo opcional en `wdp0969_engine/fecha_anual.json` (junto al motor en la instalación actual), aún sin interfaz C#: `{"schema":1,"month":6,"day":20}`. Si no existe se usan 6 y 20. Configuración inválida bloquea el diagnóstico; se rechaza 29 de febrero. No se instala ningún archivo en Windows en esta fase. El calendario de fecha no cambia el valor original de `season_start` de las estadísticas ni el historial antiguo.

## Requisitos para completar automatización

- Clave de aplicación por carrera estable + año de vencimiento + identidad del jugador; un ciclo aplicado no se reabre al recargar, cambiar fecha configurada, cambiar de nombre o bifurcar. Bloquear años anteriores o iguales al máximo aplicado salvo reconciliación demostrada. Separar propuestas, reservas pendientes, recibos desechables y aplicaciones reales. No deducir aplicación real de un diagnóstico ni de un resultado de ensayo.
- Vincular la fecha al registro existente, a la identidad de carrera/guardado, al alcance exacto y a las validaciones del escritor. Revalidar la configuración y sesión inmediatamente antes de escribir. Las comprobaciones de calendario antiguas siguen existiendo en flujos históricos, no deben convertirse en requisito de cierre oficial para el nuevo flujo.
- Para ligas de calendario natural, utilizar evidencia de rendimiento de los últimos 12 meses disponibles, sin mezclar temporadas, duplicar partidos ni extrapolar insuficientes datos. El motor actual no implementa de manera general esa ventana móvil; mantener PA si el período no puede verificarse. La fecha de evaluación real puede ser posterior al vencimiento, por ejemplo tras un salto de simulación. No afirmar que los datos llegan exactamente al día de vencimiento si no hay guardado de ese día.
- Mantener límites PA-only, protecciones de integridad, verificación previa/posterior, recuperación y controles de duplicados. Añadir UI de fecha y texto explicativo antes del instalador final. La fecha por sí sola no debe iniciar escritura.

## Evidencia

15 pruebas específicas de fecha, incluyendo 19/20/25 de junio, cambios de año, saltos, alta tardía, configuración inválida y proyección del adaptador. Las 35 regresiones de alcance/menú seleccionadas completan 50 pruebas. La ejecución usa el lector archivado y el adaptador zstd temporal de Linux de pruebas anteriores; no se incluye dicho adaptador en la entrega. No se ejecutó FM27 ni el escritor. Las investigaciones de cierre previas se conservan como evidencia histórica, no como nuevo requisito.
