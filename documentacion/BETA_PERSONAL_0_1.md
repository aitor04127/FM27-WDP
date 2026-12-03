# WDP Beta Personal 0.1 — candidata supervisada

Decisión de alcance del 03/12/2026: priorizar una carrera real del usuario, con
las ligas jugables que elija, frente a la universalización previa. No se
renuncia a los 22 objetivos de WDP 1.0; se crea un hito de entrega distinto.

## Alcance y límites

- Una carrera nueva o explícitamente registrada, rama principal y build
  compatible 27.1.1+2511875. Confirmar las divisiones una vez. Para evitar
  confundir jugable con solo visible, configurar únicamente ligas masculinas
  jugables en esta primera versión; no seleccionar ligas Solo ver ni cambiar
  el conjunto de ligas durante el ensayo. No se afirma detección nativa de
  modalidad. Se retienen los calendarios, estadísticas y jugadores ambiguos.
- Motor oficial existente, todas las competiciones oficiales de clubes en
  el alcance evaluable, calendario anual del 20 de junio, primera temporada
  corta admisible bajo las condiciones ya verificadas. No se cambian fórmula,
  CA ni criterios de retención. Las bajadas por inactividad insuficientemente
  acreditada siguen retenidas; no se promete cobertura universal.
- El ciclo se inicia desde un único control externo. No es disparo automático
  en segundo plano desde FM ni escritor de originales. El operador registra
  el origen y los checkpoints anuales, confirma alcance y carga/guardado.
- El plan y el diario residen en AppData. La copia y el resultado nuevos están
  en la carpeta games, con nombre exclusivo WDP_<UUID>_<año>_COPY.fm y
  WDP_<UUID>_<año>_RESULT.fm. El control de inventario solo admite esas rutas
  nuevas y rechaza alias, cambios en originales u otros guardados. Se conservan
  la reserva, verificación nativa, auditoría de disco, recarga y bloqueo de
  repetición. Las rutas históricas y el menú instalado no cambian.

## Preparación antes de jugar

1. Aplicar la revisión con pruebas Python y compilar en Windows con
   `VALIDAR_BETA_UNIVERSAL.cmd` (feature registered-copy-trial, 18 pruebas Rust
   esperadas después del nuevo test). Sin escribir en FM ni instalar menú.
2. Crear la carrera con la configuración que realmente se desea jugar, elegir
   únicamente ligas masculinas jugables y guardar el inicio con un nombre
   exclusivo, por ejemplo WDP_PERSONAL_INICIO (FM añade .fm). Conservarlo.
3. Con esa carrera cargada en pausa y WDP > Temporada abierto, ejecutar
   `WDP_BETA_PERSONAL.cmd`, opción 1. Seleccionar 0 solo para una carrera nueva,
   registrar el guardado exacto y activar WDP desde el menú instalado. No dar de
   alta otra carrera para esquivar un bloqueo o una reserva anual.
4. Abrir WDP > Temporada y ejecutar opción 4, confirmar países/competiciones
   usando las claves del catálogo y los clubes de la configuración real.
   Si no se acredita el perfil, no inventar correspondencias; revisar antes
   de jugar. Mantener el guardado de inicio incluso con autoguardados normales.

## Primera temporada real

Jugar normalmente hasta el 20 de junio siguiente (o primera fecha posterior
admisible). Desactivar autoguardado durante el ciclo supervisado. Guardar
como un checkpoint anual nuevo, en pausa. Opción 1 para registrar como
descendiente del origen real, nunca como carrera nueva. Opción 2 solo si
no existe un perfil inicial válido. Opción 3 para calcular y revisar el
preflight oficial. No iniciar el escritor si no hay preflight válido.

Solo después de autorizar explícitamente la prueba sobre copia, opción 5.
Seguir los nombres exactos que imprime el programa: cargar la copia desde
FM (no Guardar como), abrir WDP, confirmar el preflight y la escritura
exclusivamente de esa copia, guardar COMO el resultado nuevo, recargarlo y
verificar el recibo. No sobrescribir originales ni repetir tras fallo. Si el
resultado es REGISTERED_COPY_PERSISTENCE_VERIFIED, opción 1 sobre el resultado
verificado vincula el descendiente al registro. Conservar el original, copia,
resultado, reserva y diario; continuar jugando únicamente con el resultado
verificado. Si no hay propuestas, no forzar escritura ni declarar un ciclo
aplicado. El proceso de ciclos sin cambios sigue pendiente de validación.

## Criterios de aceptación de Beta Personal (no equivalen a 22 objetivos)

- Compilación y pruebas de Windows correctas.
- Alta inicial y alcance de ligas reales confirmado; cobertura reportada.
- Evaluación oficial real en fecha anual de la carrera elegida.
- Escritura autorizada en copia, CA intacto, resultado verificado en disco
  y recarga, originales intactos, bloqueo de repetición y vinculación del
  resultado para continuar jugando. Para demostrar continuidad multianual,
  verificar también el ciclo siguiente cuando se alcance de manera natural.

Estado actual: candidata preparada, no beta jugable certificada. 172 pruebas
Python seleccionadas PASS; Rust y FM Windows no disponibles aquí. No se ha
alterado ninguna partida o instalación. Falta confirmar las ligas del usuario,
compilar, comprobar el alcance inicial y realizar un ciclo real. La automatización
integral, detección universal, ramas arbitrarias, estadísticas incompletas y
escritor de producción quedan como objetivos de WDP 1.0. Porcentaje estricto
previo sin cambio: 13/22 (59,1 %). No inventar porcentaje para el hito personal.

## Carrera personal elegida

Real Zaragoza, inicio 13/07/2026, archivo `Zaragoza_LONG_SAVE.fm`. Las seis
ligas femeninas Solo ver pueden permanecer, se excluyen del motor personal.
Ver `BETA_PERSONAL_ZARAGOZA.md` para el alcance específico de 26 grupos y 482
clubes (ocho grupos sin ID de base de datos) y la opción 4 con manifiesto.
La primera temporada queda preparada para confirmación, no certificada para
escritura hasta la prueba anual real.
