# Recuperación anual: diagnóstico de interrupciones (desarrollo)

Base afd5fd3. Se mantiene la hoja de ruta de 22 objetivos. No se declaran cerrados 14–21 sin evidencia real.

## Avance del punto 19
`codigo/motor_y_escritores/recuperacion_anual.py` examina una reserva de copia existente, el diario nativo JSONL y una captura de población previamente obtenida. No abre FM ni actualiza la base SQLite: usa `mode=ro` y `query_only`, no crea una base ausente. Comprueba plan, preflight, metadatos de reserva, diario exacto si se había registrado, build, fecha, contador de cargas, UID y todos los campos no PA. Un PA nuevo solo puede explicarse por una intención duradera válida. Rechaza diarios truncados, cambios de CA, población distinta, cambios de PA inesperados y contradicciones entre captura y recibos terminales. La salida distingue población original observada, PA parcialmente modificados y todos los objetivos con PA nuevos; los tres estados permanecen bloqueados. No restaura nada, ni confirma persistencia, ni desbloquea reservas, ni permite reintentos. La captura suministrada no prueba identidad o autenticidad de sesión; tras una recarga, se rechaza la comparación deliberadamente.

Uso exclusivamente sobre evidencias de un ensayo ya reservado, no generar un ensayo para usarlo:
```
python -B recuperacion_anual.py RUTA/registered_copy_cycles.sqlite3 PLAN_SHA RUTA/native.jsonl RUTA/snapshot.json
```
Desde `codigo/motor_y_escritores`. `OBSERVED_*_BLOCKED` es diagnóstico, nunca éxito del escritor. La salida 0 significa diagnóstico legible, no permiso. Un error de evidencia devuelve salida 2. El diagnóstico no está integrado en el menú, no es un sistema de guardado y recuperación automáticos todavía.

## Validación
20 pruebas nuevas con poblaciones sintéticas y una reserva SQLite temporal real; comprobación de huella sin modificación de base de datos. Regresión completa: 833/833 Python (460 motor, 279 menú, 94 auxiliares), ver `evidencia/recuperacion_anual_20261202/regresion/`. Se empleó shim temporal de importación de backports.zstd que falla ante una descompresión real; no distribuido. No se han leído partidas .fm, ni compilado Rust/C#, ni abierto FM ni modificado instalación. Las 17 pruebas Rust anteriores son referencia, no resultado de esta regresión.

## Siguiente intervención útil para cerrar objetivos
El ZIP no contiene guardados originales. El campo opaco de game_info ya fue observado en A/A1/B/C y cuatro archivos Girona 2028. Para ampliar evidencia de estabilidad entre fechas sin repetir la prueba de eventos, pedir únicamente los dos guardados existentes de Girona 2027 y 2028 (si están disponibles), y opcionalmente A2 existente si se necesita comprobar el guardado de ese evento. No crear ni avanzar carreras ni instalar nada para esta lectura. Comparar huellas, layout, campo opaco y población identificada. Incluso si el valor coincide en dos temporadas, no tratarlo como un identificador documentado universal: aún hay que validar alcance, colisiones y comportamiento ante reinicio/ramas y build. El usuario decide antes de cualquier intervención en Windows. Los puntos 18/19/20 no se cierran con evidencia de laboratorio.
