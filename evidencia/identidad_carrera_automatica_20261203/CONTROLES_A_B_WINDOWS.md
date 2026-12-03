# Controles de separación A/B en Windows · 03/12/2026

Transcripción de capturas aportadas por el operador, no JSON originales. Base remota `80b3acc`, rama main limpia y sincronizada según la captura.

| Control | Estado | Cargas | Fecha FM | Tiempo | Resultado |
|---|---|---:|---|---:|---|
| Girona deportivo | CAREER_CANDIDATE_ONLY | 7 | 2028-06-21 | 50,2 s | Carrera candidata correcta, palabra 7180255 |
| A | BLOCKED_SNAPSHOT_CHANGED | 8 | 2026-07-13 | 41,0 s | Inconcluso; sin candidato publicado |
| B | UNKNOWN_CAREER_CANDIDATE | 9 | 2026-07-13 | 39,9 s | No asignado al Girona ni a otra carrera registrada |

B: SHA candidato `f2bf5da6a4316815c0e22f229d9e9e46c4ac0ee3310d36949df2b9c71c644d91`; 15.938 de 15.938 jugadores decodificados, cinco anclas disponibles, cero conflictos de palabra, cero errores de metadatos. El informe anterior no exponía la palabra de candidato desconocido. A: el estado indica desigualdad entre fecha, huella, recuento o contador de la puerta y la captura clasificadora; el campo responsable no está acreditado. No inferir que fue el nombre. Todos los permisos falsos y cero escrituras en las tres observaciones.

## Mejora posterior

El clasificador devuelve los valores esperados/observados de los campos discordantes. El CLI permite un único reintento de puerta completa solamente ante una diferencia exclusiva de huella poblacional; conserva el guard de sesión, exige inventario y filas de registro sin cambios y no reutiliza la decisión de puerta anterior. Otros bloqueos y la segunda discrepancia se conservan. Se publica la palabra opaca en un resultado desconocido sin atribuir carrera. No se modifica la puerta original, ni SQLite de instalación, ni el menú instalado. No se registra automáticamente ningún guardado.

Validación Linux Python 3.13.5: 39 pruebas del reconocedor/empaquetado (8 nuevas respecto a esa batería), 4 del menú, todas PASS. Shim local de importación backports.zstd que no descomprime archivos reales, no distribuido; las pruebas de cabecera simulan los bytes. Sin nueva regresión general ni validación Windows de este ajuste; sin cambios Rust/C#. Ver logs adjuntos. Pendiente repetir únicamente A, con el guardado existente, sin guardar ni avanzar. Luego reutilizar el observador de eventos y el registro observado para candidatos de ascendencia; la identidad permanente y el padre nativo aún no están demostrados.
