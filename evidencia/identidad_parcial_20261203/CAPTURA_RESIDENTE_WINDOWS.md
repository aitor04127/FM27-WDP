# Captura residente real de A · 03/12/2026

Base remota `5aa64fa`. Evidencia transcrita de capturas del operador, no ZIP ni JSON originales.
- Menú instalado en Windows: `MENU_UPGRADE_INSTALLED_READ_ONLY`, backup creado, preflight nativo de lectura, observador habilitado, `AUTOMATIC_OBSERVATION_ENABLED`.
- Auditoría posterior al reinicio: SQLite disponible, `persistent_only: true`, `bundle_replayed: false`, 2 nodos, 1 arista, 2 perfiles; cero escrituras WDP y permisos de producción falsos.
- Diagnóstico de `DiagnosticRecorder.load()` muestra tres capturas: dos CLI del proceso 12264 (LOAD y SAVE, loads=12) y una `MENU_MULTIFACTOR_READ_ONLY` del nuevo proceso 29160 (LOAD, loads=1). SHA de LOAD: `302141e550a8aa565be8b65a48a89183afbeb2d55cd53538129f098780c8a590`. `CAPTURAS AUTOMATICAS: 1`. Git limpio, sincronizado.
- La carga de A se capturó automáticamente tras reiniciar FM. No prueba todavía captura residente de SAVE ni cobertura incompleta, identidad/ascendencia nativa o autorización de producción. No repetir carga A ni ensayo de PA.
