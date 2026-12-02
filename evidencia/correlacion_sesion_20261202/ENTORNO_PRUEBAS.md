# Regresión offline (2 diciembre 2026)

La primera ejecución sin `backports.zstd` deja dos módulos sin importar. Se conserva `regresion_sin_dependencia`. La segunda usa un módulo temporal de importación, fuera del repositorio, que lanza RuntimeError al construir cualquier descompresor. No sustituye una dependencia de producción; demuestra que estas pruebas no necesitan descomprimir guardados. Las 802 pruebas unitarias pasan; las 20 pruebas específicas de candidato pasaron previamente sin dicho módulo temporal. No se recompiló C# ni Rust y no se ejecutó FM.

Adaptador temporal reproducible (solo para pruebas sintéticas; no instalar en FM):
```python
class ZstdError(Exception): pass
class ZstdDecompressor:
    def __init__(self,*args,**kwargs):
        raise RuntimeError('No real Zstandard decoder installed; decoding is not supported in this test run')
```
Colocar el archivo en `backports/zstd.py` en un directorio temporal añadido a PYTHONPATH. Ejecutar `python -B validar_release.py --output RUTA_NUEVA`. Para validar lectura real, usar la dependencia genuina.
