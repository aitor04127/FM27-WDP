# Activos que permanecen en el ordenador del usuario
Los archivos .fm no se incluyen en el paquete: son grandes y están en el PC. No se incluyen binarios compilados en ese PC, bases de datos del historial ni BepInEx completo. Antes de tocar nada, inventariar rutas, hashes y versiones con permisos. No subirlos a terceros. Copiar a un área de trabajo independiente solo lo necesario y nunca sobrescribir las partidas originales.

Ruta observada de instalación: `C:\Program Files (x86)\Steam\steamapps\common\Football Manager 27\BepInEx\plugins\FM27WDPMenu`.
Ruta observada de guardados: `C:\Users\aitor\Documents\Sports Interactive\Football Manager 27\games`.
Carpeta de ensayo acumulada: `C:\Users\aitor\Downloads\FM27_v0.9.71_Preparacion_Escritor_PA`. Conservar los build_0971 y posteriores, manifiestos, diarios nativos, carpetas de los ensayos 0974/0976 y guardados, aunque se renombren. No borrar archivos en estas rutas. Verificar rutas actuales porque pueden haber cambiado.

| Archivo | Identidad esperada |
|---|---|
| GIRONA_TEST_MUNDIAL_v086.fm | 21/06/2027, SHA256 90ba374e90967833f927f1aaaa6ef84b1f67c250e2270cf7563d087ca9d106f6 (registrado en código, no rehash en migración) |
| GIRONA_TEST_2028v086.fm | 21/06/2028, SHA256 0680bef63fb5ddf37a26504c130d0f52e1aa8811623fce4a2897f95d1c3a9af6 (registrado en código, no rehash en migración) |
| GIRONA_TEST_MUNDIAL_TEST_EVOLUCION_v086.fm | 21/07/2027, guardado intermedio |
| WDP_RESULTADO_0974.fm | fd885e44cfb9c4a6a3475da71819ff033690650888028fd5bbe388336fad86b7 (rehash en migración) |
| WDP_ORIGEN_0976_2026120.fm | 3678576bcad57755a8442948ef67d3f8676dcc50c9c88215e2042f17e05400a2 (rehash en migración; es el resultado colectivo pese al nombre) |

Carrera experimental UUID fa9aeba8-7eac-5abc-adb3-7f614495edc7. Checkpoint original exacto es el de 2028 de la tabla. Lector nativo estable SHA256 e43159f56e2a69dbf60dc046f82be4bf71068738a170a26f9e957ed59ee4d26c (esperado por el instalador). Build probado: size of image 0x1849a000, link timestamp 0x6aff57a2. Comprobar si cambió el juego; no asumir offsets. No cambiar el lector instalado por el escritor.

Conservar `menu_config.json`, `menu_sesion.json`, `menu_estado.json`, `wdp_0978_etapas.log`, `wdp_0978_watchdog.log`, bases `carreras.sqlite3`, `beta_anual.sqlite3` y cualquier otra SQLite vinculada, más backups de BepInEx. Las bases se deben respaldar de forma consistente, preferiblemente con FM cerrado, incluyendo WAL si procede; no reemplazar por bases de pruebas. Los JSON históricos del paquete no sustituyen el estado actual. No modificar los archivos de sesión para simular una autorización.

Los dos guardados de resultados se han contrastado por huella durante el traspaso; no se han vuelto a ejecutar contra FM. Los originales 2027/2028 no están disponibles en el contenedor actual. Usar copias locales autorizadas si se necesita reproducir los errores de estadísticas reales. La migración no otorga acceso a Windows automáticamente; Work local requiere los permisos que ofrezca la app y el usuario.
