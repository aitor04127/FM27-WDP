# Corrección sobre a48ba97

- Windows: el usuario mostró 34/35 pruebas correctas; una excepción inesperada en `test_wrong_checkpoint`, sin llegar a Cargo. No se conoce todavía la versión de Python de esa ejecución. No hubo escrituras reales.
- Linux: Python 3.13.5. Las 37 pruebas específicas pasan con `PYTHONPATH=dependencias/fmsave_01410 python -B -m unittest -v test_beta_deportiva test_beta_anual_nativa test_beta_copia_girona`.
- Regresión general: 1.095 pruebas pasan, incluidas las específicas (no se suman dos veces). `validar_release.py` usa un adaptador temporal de importación `backports.zstd` que falla explícitamente si se solicita descompresión. No se distribuye. No se abren guardados reales ni el juego.
- Cargo/Windows no disponibles en este entorno. Rust y ensayo nativo siguen pendientes; la prueba histórica de 184 PA no se repite.
