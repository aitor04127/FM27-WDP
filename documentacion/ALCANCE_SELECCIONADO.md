# Decisión de alcance WDP 1.0

El usuario autoriza ampliar el alcance a las ligas masculinas seleccionadas en FM, tanto jugables como solo visualizables. La identificación de modalidad ya no es requisito de WDP 1.0. No se altera el requisito de exclusión femenina y de divisiones no seleccionadas, ni la exigencia de evidencia suficiente. No se modifica CA. Los casos con insuficientes estadísticas o identificación ambigua quedan retenidos.

## Implementación actual

- `codigo/menu_0982/alcance_seleccionado.py`: reutiliza el resumen nativo y cruza países, clubes, sexo, equipos, calendarios y tablas. Etiqueta candidatos; no afirma identificar nivel de división ni cierre. Los IDs locales no se reutilizan entre guardados. Las afiliaciones no se usan como correspondencia de equipo propio. El slot 0 se usa solo para restringir candidatos; no es prueba de senioridad.
- `wdp_menu_adapter.py`: en la espera por selección manual añade el listado de configuraciones masculinas y la política. No cambia la ruta de evaluación exacta histórica ni autoriza el motor cuando falta selección.
- `alcance_configurable.py` e `integrado_0969.py`: la selección manual explícita existente acepta la nueva política en los mensajes al operador. No se cambian las reglas de puntuación ni el formato histórico de informes.
- `evidencia/alcance_seleccionado_*.json`: resultados offline sobre A/B/C y copia desechable del ensayo colectivo Girona. El informe A/B/C anterior se conserva también. Se comprueba SHA-256 antes y después.

El resumen proporciona 2 países masculinos y 1 configuración femenina en A/B/C; Austria y España aparecen en las tres. Girona contiene 13 configuraciones masculinas y 5 femeninas. Se reconocen grupos domésticos, por ejemplo el 293 austríaco con 12 clubes y 132 partidos en A/B/C, pero ninguno de los tres tiene tabla exacta en este punto inicial. Girona registra 49 grupos exclusivamente femeninos excluidos por el cruce de clubes y 45 candidatos con tabla de membresía exacta; también hay grupos no resueltos, incluidas ligas con archivos de tablas de otra temporada. No confundir grupos/temporadas con divisiones seleccionadas. Hay competiciones estatales brasileñas entre candidatos que no deben incorporarse por el mero hecho de seleccionar el Brasileirão. Advertencias UnknownBuildWarning (2 por guardado): los joins de clubes no están validados universalmente.

## Uso de desarrollo

Desde `codigo/menu_0982`, con fmsave 0.14.10 instalado, ejecutar `python -B alcance_seleccionado.py ruta_del_guardado.fm ruta_nueva_del_informe.json`. No es necesario que el usuario repita las cuatro extracciones ya realizadas.

## Siguiente trabajo

Usar las configuraciones masculinas y la evidencia ya disponible para confirmar la correspondencia con divisiones y temporadas (no la modalidad). Mantener selección manual existente como alternativa segura mientras no exista correspondencia inequívoca. Usar fecha anual común del 20 de junio por defecto; adaptar los períodos de evidencia deportiva, incluyendo calendarios de año natural. Reutilizar control anual y escritor; conservar las pruebas previas. No introducir escrituras automáticas hasta tener identidad, alcance, fecha anual, historial, PA-only y validación de seguridad. No simular temporadas nuevas para repetir ensayos.

## Aclaración posterior del usuario: rendimiento oficial global
La división seleccionada determina la elegibilidad. Para el rendimiento cuentan todas las competiciones oficiales de clubes (liga, copas y continental), no solo esa división. Campeonatos estatales oficiales pueden contar como rendimiento sin convertirse en divisiones de elegibilidad adicionales. Excluir no competitivos y no duplicar totales. Ver `RENDIMIENTO_OFICIAL_1_0.md`. El motor histórico todavía no implementa este criterio.
