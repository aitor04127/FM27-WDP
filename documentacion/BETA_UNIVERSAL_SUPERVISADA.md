# WDP candidata universal supervisada — no es release 1.0 automática

Base 5f64d6f. La prueba fija de Girona terminó con BETA_COPY_PERSISTENCE_VERIFIED,
184 escrituras de PA, 144 subidas, 40 bajadas, neto +363. Se auditó offline el
plan, recibo preflight, diario, SQLite y ambos FM originales de ensayo. El
resultado coincide con 63.516 identidades de disco; 811 jugadores de la
población nativa no son identificables por completo en disco. No se repite el
ensayo ni se importa a una carrera real. Evidencia: evidencia/beta_5f64d6f.

## Alcance del código nuevo
- `persistencia_anual.py`: verificador de disco independiente de Girona;
  comprueba fecha/build, SHA, población conocida, cobertura mínima 95%, todos
  los objetivos, nacimiento, CA intacto y PA esperado, registros excluidos y
  advertencias. No demuestra el nombre cargado ni escribe en FM.
- `registro_copia_anual.py`: SQLite independiente, persistente, único por
  carrera/año, con reserva antes de escribir, diario y estado COPY_VERIFIED
  únicamente después de verificar disco y recarga. Una interrupción bloquea
  nuevas operaciones. Un ciclo posterior exige la huella del resultado previo
  en la cadena registrada y PA anterior coherente para identidades supervivientes.
  COPY_VERIFIED no es APPLIED de producción. No borrar la base ni las reservas.
- `preflight_carrera.py`: usa el registro y las dos lecturas del menú, el
  identificador de guardados existente, un antecesor anual, el perfil de
  divisiones confirmado y el motor de previa existente. Revalida el lector,
  archivos, sesión, inventario y población, y ejecuta el preflight nativo.
- El coordinador de copia anterior se reutiliza con una política registrada.
  La vía nativa nueva exige la feature registered-copy-trial y autorización
  explícita, una carga nueva y un espacio aislado por UUID/año bajo
  %LOCALAPPDATA%/WDP/beta_registered. El modo fijo de Girona permanece intacto.
  No usar el modo fijo de nuevo. El build predeterminado sigue solo lectura.
- `CONTROL_BETA_UNIVERSAL.cmd` es un control externo (registro, alcance y
  preflight); no instala ni reemplaza el menú de FM. Requiere el menú WDP ya
  instalado con lector de huella conocida, base local y heartbeat.

## Orden de validación
1. Cerrar FM y ejecutar únicamente VALIDAR_BETA_UNIVERSAL.cmd. Esperar 17
   pruebas Rust, build correcto, enviar test.log y build.log si hay fallo.
   No se ha compilado este código nuevo en Linux. No repetir el ensayo Girona.
2. Una vez revisada la compilación, para una carrera normal compatible usar
   CONTROL_BETA_UNIVERSAL.cmd y el menú WDP. Registrar explícitamente el
   guardado inicial como nueva carrera y activar WDP en el menú. Conservar
   ese guardado. Para cada checkpoint nuevo que no se reconozca, declarar
   expresamente el padre correcto; jamás crear otra carrera para esquivar
   el registro anual. La identidad nativa y la ascendencia automática no están
   acreditadas. No se exige avanzar artificialmente temporadas.
3. En el primer ciclo anual conservar un antecesor registrado separado entre
   240 y 450 días, elegir el más próximo al aniversario. Confirmar divisiones
   con el catálogo existente; el perfil se conserva en
   %LOCALAPPDATA%/WDP/beta_registered/profiles. Si la selección cambia, confirmar
   de nuevo. Las estadísticas activas genéricas son conservadoras; los
   períodos ambiguos o sin evidencia suficiente quedan excluidos. No existe
   una evaluación real de otra carrera con un par anual disponible aquí.
4. PREFLIGHT_CARRERA.cmd es exclusivamente de lectura. Solo tras revisar el
   resultado de otra carrera y autorizar explícitamente el ensayo se puede usar
   PROBAR_BETA_UNIVERSAL_COPIA.cmd. No iniciar automáticamente. El usuario debe
   confirmar visualmente la copia cargada, desactivar autoguardado, no avanzar,
   y guardar COMO un tercer archivo. Ante fallo no guardar, no repetir y
   conservar el diario. No guardar sobre el original. Tras recargar el resultado,
   el ledger verifica y registra COPY_VERIFIED. Si se decide jugar con el
   resultado, conservar el original, copiar el resultado verificado a games sin
   sobrescribir y registrarlo como descendiente explícito del origen; no
   declarar una nueva carrera. Si la partida posterior no desciende de este
   resultado, se bloquea el ciclo siguiente.

## Límites / bloqueo de producción
No se ha instalado, no se ha escrito en el juego durante este desarrollo.
633 pruebas Python offline (405 motor, 205 menú, 15 flujo de copia, 8 preflight).
Rust nuevo pendiente de Windows. Sin prueba conjunta real en otra carrera.
La selección de divisiones requiere confirmación manual; el modelo genérico
sigue usando comparaciones locales y estadísticas activas, no reconstrucción
exacta de doce meses. Nombre de archivo cargado confirmado por operador,
no nativamente; nunca usar esta vía como escritor automático de originales.
Faltan identidad/lineage fiable, historial aplicado de producción,
automatización desde el menú instalado, instalador y validación de otra carrera.
