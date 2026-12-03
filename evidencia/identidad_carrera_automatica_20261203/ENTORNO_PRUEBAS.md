# Validación offline de la identificación general

Base reconstruida del ZIP 70acf34 aplicando los nueve parches sucesivos hasta `FM27-WDP-recarga-estable.patch`. Antes de modificar: 1.593 entradas del inventario SHA256 verificadas, cero discrepancias. La reconstrucción tiene un historial Git local sintético, no conectado al remoto; se entrega un parche basado en el árbol exacto, no un commit remoto.

- Python 3.13.5 Linux: 30 pruebas específicas del reconocedor y 4 de integración real con el menú usando lectores simulados. Regresión completa: 1.170 pruebas, todas PASS; incluye estas 34 pruebas nuevas.
- Los datos de prueba históricos son metadatos ya archivados de diez archivos (nueve SHA distintos); se agrupan con etiquetas conocidas de las pruebas, sin afirmar que los registros sintéticos del replay sean una exportación SQLite real.
- Se utilizó el shim local de importación de `backports.zstd` para las pruebas que no descomprimen guardados; el shim no se distribuye. Las pruebas nuevas de cabecera simulan los bytes de `game_info` y comprueban integridad SHA. No se han leído nuevos `.fm` reales ni ejecutado FM en Linux.
- No se ejecutó Cargo ni se compiló C#; no hay cambios Rust/C#. La versión del menú actualizada es código fuente y puede prepararse en el paquete candidato habitual; no instalada.
- Cero escrituras en el juego o bases del operador, no se ha alterado el registro experimental previo. El CLI abre SQLite `mode=ro`, `query_only=ON`; su único archivo de salida opcional es un JSON nuevo.
