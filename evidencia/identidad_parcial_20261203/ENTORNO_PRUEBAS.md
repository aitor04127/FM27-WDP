# Pruebas de esta actualización

Linux, Python 3.13.5. 111 pruebas del menú/observador/registro PASS, 7 nuevas. Grupos CLI, auditoría, empaquetado y activación: 60 pruebas ejecutadas, 58 sin error, 2 errores de importación de dependencia `backports.zstd` en `test_identidad_carrera.MetadataReader`. No es evidencia de una regresión funcional, pero tampoco un PASS global. Windows Python 3.14 debe repetir los grupos antes de crear commit. No se repitió la regresión general, ni Rust/C# ni se leyó FM en vivo.
