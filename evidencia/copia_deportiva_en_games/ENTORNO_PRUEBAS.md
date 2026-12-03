# Evidencia de la adaptación de rutas

- Windows, 03/12/2026 (capturas del operador): 52 pruebas Python, 19 Rust y compilación PASS antes del cambio de rutas. El filtro de disco terminó, se creó la copia y el operador la movió a games; el ensayo se detuvo con BLOCKED_BEFORE_WRITE / WinError 2. El diagnóstico muestra el mismo SHA256 de referencia en el original y WDP_BETA_COPY.fm, y no existe el SQLite experimental en la ruta consultada. El informe completo y los contenidos del espacio deben verificarse localmente antes de recuperar.
- Linux: 57 pruebas específicas PASS. Python usa el lector archivado y un shim backports.zstd que falla si se intenta descomprimir de verdad; son pruebas unitarias/simuladas, no acceso a FM ni guardados reales. Cargo no disponible en este entorno. No se toca la instalación ni el registro de carreras ni los originales.

Regresión de esta actualización: 1.115/1.115 pruebas Python superadas en Linux; Rust no ejecutado. Ver `evidencia/copia_deportiva_en_games/`.
