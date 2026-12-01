# Instalación reversible del menú candidato (solo lectura)

Continuación de 084a302. No es el instalador de la beta automática ni habilita el escritor.

## Windows (usuario)
- Cierra FM27 sin guardar. Extrae el repositorio fuera de Steam y de games.
- Ejecuta `INSTALAR_MENU_BETA.cmd`. Usa ruta habitual de FM27; para otra instalación, pasar `--game "ruta"` al CMD.
- Compila el nuevo DLL en TEMP. Verifica build nativo, GameAssembly, referencias, lector estable y contenido exacto del payload. Si falla, no cambia el plugin.
- Solo después de comprobar el resultado, escribe `INSTALAR MENU` si autorizas sustituir el DLL del menú. El resto de archivos de la instalación anterior se conserva. No se instala ningún escritor.
- Resultado esperado `MENU_CANDIDATE_INSTALLED_READ_ONLY`. Si error, no repetir a ciegas; conservar TEMP y el respaldo.
- Cargar WDP_MODO_A.fm (13/07/2026); no volver a registrar. Confirmar Inicio y Temporada (primera fecha 20/06/2027) y Diagnóstico. Reponer B/C solo tras comprobar el nuevo menú, con FM cerrado, sin sobrescribir archivos. No simular una temporada.
- Para revertir, cierra FM27 y ejecuta `RESTAURAR_MENU_BETA.cmd`, confirma `RESTAURAR MENU`. Verifica las huellas antes de restaurar. Si la DLL actual es desconocida, se bloquea. No borra bases ni partidas. El payload aislado y respaldo se conservan; una instalación posterior no los sobrescribe y requiere revisar el respaldo.

## Diseño
Respaldo `BepInEx/WDP-backups/menu-1_0-candidate`, copia de DLL original y candidata, recibo con hashes previo a cualquier modificación del plugin. Payload aislado trasladado antes del intercambio atómico del DLL, que es el último paso. Si se interrumpe antes, la DLL antigua permanece activa. La restauración es idempotente para los hashes previstos. No tocar `version.txt`, registro, ajustes, lector, puente anterior ni guardados durante instalación/restauración. No instalar archivos de ensayo ni bases de datos del repositorio. Validación de rutas enlazadas; directorio de respaldo existente bloquea una segunda instalación. La verificación de proceso reduce pero no elimina carreras de tiempo con un arranque simultáneo de FM; el usuario debe mantener FM cerrado. Si falla antes de escribir el recibo, se conserva la copia parcial y se requiere revisión manual. No es un mecanismo de firma criptográfica de distribuciones externas: se compila localmente desde este repositorio.

## Evidencia y límites
11 pruebas de instalador (directorios temporales, DLL ficticia), regresión 653 pruebas Python exit 0 con adaptador local libzstd para Python 3.13 (no se distribuye); primer intento sin dependencia falló al importar dos módulos. No se ha compilado C# ni ejecutado el instalador en Windows, ni accedido al juego. Rust no modificado; 17 pruebas anteriores acreditadas por captura. No afirmar que el nuevo menú funciona en vivo hasta recibir el resultado. No hay escritura automática de PA ni registro aplicado de producción. Pendientes: identidad/ascendencia verificable, alcance universal, datos estadísticos, confirmación persistente de producción, automatización real y prueba en otra carrera con par anual. El ensayo Girona sigue siendo válido en su alcance y no se repite.
