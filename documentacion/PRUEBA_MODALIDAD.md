# Investigación de la modalidad jugable / solo visualizable

No instalar ninguna actualización en FM ni usar guardados de carreras reales.
No avanzar días ni alterar las pruebas anteriores. Esta investigación solo
busca una diferencia reproducible en el formato de guardado.

## Capturas

Crear tres carreras de prueba independientes con la misma configuración
de base de datos, fecha de comienzo, club y demás opciones. Elegir un país
que tenga la modalidad jugable y solo visualizable disponibles; no elegir el
país del club dirigido. Ejemplo: España como país del club, Austria (código
755) como país investigado, misma profundidad de liga en los tres casos.

- `WDP_MODO_A.fm`: Austria masculina jugable.
- `WDP_MODO_B.fm`: repetir la creación independiente con las mismas opciones.
- `WDP_MODO_C.fm`: Austria masculina solo visualizable, sin cambiar las demás opciones.

Guardar con esos nombres **antes de pulsar Continuar**. Conservar evidencia de
la pantalla de selección de ligas, sobre todo de la única diferencia de C.
Si el juego no permite conservar la misma fecha o profundidad, registrar
esa limitación; no forzar el resultado.

## Análisis

Desde la carpeta del repositorio usar el intérprete Python de FM configurado
por el menú (`menu_config.json`). Work utilizó Python 3.14.2 y fmsave 0.14.10.
Ejemplo desde CMD, sustituyendo las rutas de los tres guardados:

```
py -3.14 -B codigo\menu_0982\comparar_modalidad.py "C:\ruta\WDP_MODO_A.fm" "C:\ruta\WDP_MODO_B.fm" "C:\ruta\WDP_MODO_C.fm" 755 "modalidad_resultado.json"
```

Si el intérprete no está registrado en `py`, usar la ruta exacta de Python
indicada en `menu_config.json` como primer argumento del comando. No
reinstalar fmsave sin comprobar qué intérprete se usa.

El resultado `CANDIDATES_ONLY` no confirma el significado de ningún campo.
El script no escribe en el juego ni en los guardados, y no abre el escritor.
Puede leer todo el contenido comprimido para sus huellas; la descompresión
detallada está limitada a 8 MiB por sección y 96 MiB en total. Las secciones
grandes solo se contrastan por huella comprimida; si allí está el candidato,
hará falta una lectura acotada posterior. Si los controles difieren de forma
masiva, no inferir modalidad de esa diferencia. Una nueva réplica con otro
país y con cambio inverso sería necesaria antes de habilitar una regla general.

Para continuar enviar el JSON del análisis (y la evidencia de configuración);
no hacen falta las tres partidas completas si el JSON resulta suficiente.

## Lanzador opcional

`COMPARAR_MODALIDAD.cmd` en la raíz ejecuta el mismo comparador para Austria (755), con los tres nombres anteriores. Busca los archivos en la carpeta habitual; si faltan, solicita sus rutas. Usa `py -3.14`, no instala dependencias ni sobrescribe informes. Si ese intérprete no está registrado, usa el comando manual anterior. El lanzador se ha revisado estáticamente, no ejecutado en Windows.
