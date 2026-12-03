# Validación real del reconocedor de carreras · Windows · 03/12/2026

Fuente: captura de terminal aportada por el operador. Transcripción de los campos visibles, no JSON original ni nueva ejecución en este entorno. El fichero original indicado es `WDP_IDENTIDAD_20261203_085744.json` en el escritorio del operador.

- Estado `CAREER_CANDIDATE_ONLY`, puerta `UNREGISTERED_POPULATION_CANDIDATE`, carrera candidata `fa9aeba8-7eac-5abc-adb3-7f614495edc7`, palabra opaca `7180255`.
- SHA candidato `b3a26a86ecbef5c2ec9a47342885d8da42f61e5c39476fed41088a4f93fe1a63`, igual al resultado del ensayo deportivo previamente auditado. Cuatro anclas de la carrera candidata, cinco anclas disponibles en total; listas de anclas ausentes/inutilizables y carreras en conflicto vacías.
- `registry_population_conflict: false`, 64.327 jugadores, 63.516 contrastados y 811 sin decodificar. `metadata_errors: []`, fecha 20280621, contador de cargas 7, tiempo 50,2 s.
- `native_save_identity_verified`, `native_lineage_verified`, `registration_authorized`, `ui_authorized`, `write_authorized`, `production_eligible`: todos false. `game_writes: 0`. Alcance `read_only_career_advisory`.

**Conclusión:** el CLI real sugiere la carrera original de un contenido nuevo, distinto de los checkpoints registrados, sin permitir escritura. Un caso positivo no demuestra unicidad universal, persistencia de identificador en otros builds ni padre inmediato. No promover la palabra de 32 bits a identidad nativa.

**Próximos controles**, sobre guardados existentes y sin guardar ni avanzar: cargar A (`WDP_MODO_A.fm`, o una rama existente A2/A3/A4) y B (`WDP_MODO_B.fm`) por separado, abrir WDP > Temporada, ejecutar el mismo CLI y conservar un informe JSON distinto por caso. Evidencia histórica de palabra opaca A=9694864, B=8212930. No exigir un estado positivo si faltan anclas; si hay sugerencia inequívoca, no debe confundirse ninguna con Girona ni A con B. Un bloqueo explícito es distinto de una atribución incorrecta. No crear archivos FM ni registrar carreras. Si falta un guardado, no recrearlo. Comparar después con los informes históricos de reinicio y los eventos LOAD/SAVE para abordar la ascendencia; una fecha o contador no identifican un padre.

No se ha cambiado código ejecutable ni repetido la regresión en este avance documental. Los 22 objetivos y estados se conservan (13/8/1). Menú nuevo no desplegado. No repetir el escritor del Girona.
