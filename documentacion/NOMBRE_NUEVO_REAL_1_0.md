# Nombre nuevo validado en Windows y correlación diagnóstica
Base 3e416c0. No se altera el motor, CA, PA, escritor, instalación ni partidas.

## Evidencia real
Log completo recibido: 61 eventos, 8 ejecuciones. Última ejecución, 9 eventos: adjunto con `structural_name_evidence=1` y 4 hooks, carga A2 (2→3), guardar como nombre nuevo (4→5/6), carga B (7→8/9). Dos espejos agrupados. Los tres hashes de nombre normalizado coinciden con la secuencia solicitada, incluido `WDP_PRUEBA_NOMBRE_NUEVO_01.fm` que se emite como `fm_structural_name_hash`. El estado B identifica 15.938 jugadores sin errores y un solo candidato entre 20 contenidos; el cursor coincide con la última operación y el SHA-256 de B coincide con el archivo real disponible. `event_session_verified` y los permisos permanecen falsos. El archivo del nuevo guardado no se recibió: no se acredita su huella, identidad interna ni parentesco. No inferir el estado de A inmediatamente después del guardado a partir del estado posterior B.

## Código
`eventos_guardado.candidate_hint` consume ahora la evidencia estructural exclusivamente para SAVE, con marcador de protocolo, cursor correlacionado, estructura y tipos exactos del registro real, sin huellas de nombre conocidas que puedan entrar en conflicto. Exige coincidencia única de nombre en inventario, de contenido y población decodificada, sesión fresca y demás controles previos. `save_transition` hereda este reconocimiento exclusivamente como sugerencia, no alta ni escritura. `hashes` y `name_key_hashes` siguen separando los dos tipos de evidencia. No se modifica C#; la captura implementada en la versión anterior está validada en Windows, no la integración Python de esta versión. Los replays usan inventario/challenge reconstruidos; no reproducen la sesión de A en vivo.

Captura adicional del portero: fila Liga, 22 apariciones, 17 goles encajados, 8 porterías a cero, nota 6,96. No hay etiqueta específica de Brasileirão; no cambia el nivel de certeza de atribución por competición.

## Pruebas y próxima evidencia
915 pruebas Python superadas (12 nuevas), con adaptador Linux libzstd real. Rust no ejecutado y C# sin cambios. Mantener 13 hechos, 8 parciales y 1 pendiente. Solicitar únicamente el archivo existente WDP_PRUEBA_NOMBRE_NUEVO_01.fm; no repetir guardado, no actualizar ni avanzar juego. Contrastar su identidad y contenido con A2 y B y el evento ya registrado. Para un eventual ensayo en vivo de la sugerencia, capturar el estado del menú antes de cambiar de partida; no solicitarlo aún. No hay autorización de escritura.
