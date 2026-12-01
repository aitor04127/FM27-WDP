# Puente offline hacia el preflight anual

La herramienta de desarrollo `codigo/menu_0982/puente_preflight_anual.py` reutiliza `registro.py`, `fecha_anual.py`, `wdp_menu_adapter.validate` y `contrato_nativo_anual.compact_plan`. No ejecutar en producción ni instalar directamente.

Entradas: registro de carreras SQLite, estado de menú, dos snapshots completos del mismo ciclo de sesión, resultado completo del motor, ruta de configuración anual (puede no existir para usar 20/06), y archivos `.fm` actual y antecesor. La CLI requiere `--registry --state --first --second --preview --settings --current --baseline --output`. La salida es un JSON nuevo con diagnóstico y `plan` (o null). La entrada del preflight Rust sería exclusivamente el objeto `plan` extraído, no el informe envolvente. No ejecuta Rust.

El puente verifica preferencia del registro, coincidencia poblacional única, pertenencia a la cadena, fechas, huellas de archivos y consistencia de previa. No acredita que los snapshots procedan del proceso actual ni identidad nativa; los archivos sintéticos de las pruebas solo verifican el contrato. La autorización y el registro real de aplicaciones siguen pendientes. No se importa el historial experimental como aplicaciones reales. Los planes se mantienen de solo lectura y no se marcan ciclos sin objetivos. Los datos de sexo ausentes requieren verificación en el preflight nativo; la ausencia no prueba sexo masculino.

## Próxima sesión Work

Desde `codigo/motor_y_escritores/native_source`, con Cargo y dependencias disponibles, ejecutar `cargo test -p wdp-annual-preflight` (siete pruebas previstas, confirmar resultado real), y compilar `cargo build -p wdp-annual-preflight`. Solo si procede, probar el preflight de solo lectura con snapshots frescos en Windows. No abrir un proceso en modo escritura, no repetir ensayos de persistencia ya verificados. Quedan pendientes el alcance por divisiones, ventana estadística, identidad nativa/continuidad fiable y el enlace del registro aplicado con el escritor. No habilitar producción basándose solo en este puente.
