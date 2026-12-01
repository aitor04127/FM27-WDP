# Regresiones y entorno
Fecha 1/12/2026. Se han repetido los grupos siguientes desde las carpetas del paquete en Linux/Python 3.13.5, con fmsave-0.14.10 extraído del wheel original y las dependencias disponibles del entorno. 325 + 143 + 19 = 487 pruebas superadas. No se ha compilado ni ejecutado Rust ni FM27 durante esta migración. Los 14 checks adicionales de la distribución anterior son repetidos, no 14 pruebas distintas nuevas. Los logs de esta migración están en evidencia/migracion_*.log. No equivalen a una certificación end-to-end.

## Reproducción de pruebas (solo Python, offline y en copia de código)
Usar intérprete con dependencias instaladas (incl. fmsave original y lz4). En Windows, primero verificar `python --version` y dependencias en un entorno virtual dedicado, no tocar el Python global del juego. Las rutas siguientes son desde la raíz; ejecutar cada grupo en un proceso separado para evitar importaciones de módulos homónimos. Ejemplo PowerShell (ajustar el intérprete si procede):

```powershell
$root = (Get-Location).Path
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONPATH = "$root\dependencias\fmsave_01410"
Push-Location "$root\codigo\motor_y_escritores"
python -m unittest discover -p 'test_*.py'
Pop-Location
Push-Location "$root\codigo\menu_0978_referencia"
python -m unittest discover -p 'test_*.py'
Pop-Location
$env:PYTHONPATH = "$root\dependencias\fmsave_01410;$root\entregas\v0982"
Push-Location "$root\codigo\menu_0982"
python -m unittest discover -s "$root\entregas\v0982\pruebas" -p 'test_*.py'
Pop-Location
```

En Linux usar `:` como separador PYTHONPATH. En el entorno de migración se usó Python 3.13.5 y lz4 ya instalado. El entorno de FM observado es Python 3.14. No asumir compatibilidad de dependencias ni instalar una versión distinta sin reproducir el error. No ejecutar los CMD históricos que manipulan memoria o archivos del juego. Repetir pruebas ante cambios de código relevantes; no repetir ensayos reales sin una razón concreta y autorización. Los logs anteriores de distribución son referencia, no resultado de una prueba nueva.

## Regresión del cambio de alcance
- `codigo/menu_0982`: `python -B -m unittest test_alcance_seleccionado test_alcance_resumen test_menu_adapter test_comparar_modalidad` — 35/35, incluidos dos contrastes contra los cuatro informes reales.
- `codigo/motor_y_escritores`: `python -B -m unittest discover` — 325/325. Logs `evidencia/regresion_*_alcance_seleccionado.log`.
- Extracciones de cuatro archivos FM con las dependencias archivadas y un adaptador Linux local de libzstd (solo de laboratorio, no forma parte del mod), no con el entorno Windows. Sin cambios en las huellas de los guardados. Las advertencias de build se conservan. No se repitieron pruebas de escritura ni se evaluó el motor sobre el alcance ampliado.

## Transacción anual
`codigo/motor_y_escritores`: `python -B -m unittest -v test_transaccion_anual test_registro_0980 test_coordinador_0981` (48/48). La comparación de población y la recarga son simuladas; el ensayo histórico de 184 cambios se usa solo como fixture de objetivos. No hay compilación Rust ni ejecución FM. Ver TRANSACCION_ANUAL.md.

## Contrato nativo anual
58/58 pruebas Python offline (10 nuevas, 48 regresiones) en evidencia/regresion_contrato_nativo_anual.log. Siete pruebas Rust añadidas, no ejecutadas por falta de toolchain/entorno nativo compatible. No se ha probado el preflight nuevo en FM ni se ha compilado un ejecutable. Ver CONTRATO_NATIVO_ANUAL.md.
