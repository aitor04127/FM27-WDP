# WDP candidata universal: identidad, calendario y nueva interfaz (no producción)

Base 47b5193. En Windows se superaron las 17 pruebas Rust y la compilación.
El alta de Austria (WDP_MODO_A.fm, fecha 20260713, 15941 jugadores, 0 sin
decodificar) fue bloqueada por B/C. Tras aislar temporalmente B/C, se registró
con éxito y el menú 0.9.49 mostró el nombre Austria - Beta Universal, preferencia
activada e historial vacío. No volver a registrar A. No repetir Girona.

- Identificador: comprueba primero contradicciones válidas de UID compartido,
  nacimiento y CA/PA, con índices y valores decodificados válidos. Puede excluir
  archivos de tamaño distinto por evidencia positiva, pero no por mero recuento.
  Mantiene los controles de cobertura, hashes, ambigüedad y doble lectura.
  Reproducción offline con los tres FM reales (referencia de disco A, NO lectura
  de memoria real): A 15941/15941, B 3763 contradicciones, C 2717; candidato A
  único, 0 no resueltos. Evidencia: evidencia/beta_47b5193/replay_austria_guard.json.
  A tiene la misma huella que la mostrada al registrar la carrera. Sigue sin
  acreditarse la identidad de archivo o la ascendencia nativa.
- UnifiedWorker: bloquea evaluación y limpieza del plan antes de fecha anual
  o ante calendario inválido. Austria espera al 20/06/2027. Se unifica la ruta
  fecha_anual.json (carpeta plugin) y la selección de perfil entre control
  externo y menú: preferencia por %LOCALAPPDATA%/WDP/beta_registered/profiles,
  después perfil en carpeta plugin, después confirmación del par en plugin.
  Si existe un perfil antiguo solo en wdp0969_engine, conservarlo y no asumir
  su migración automática; revisar/confirmar antes de usarlo. No se afirma
  detección automática de divisiones.
- codigo/menu_1_0: fuente C# derivada de 0.9.49, conserva el historial y la
  preferencia local; cambia los textos y fecha anual, elimina aviso de cierre
  oficial. El nuevo DLL arrancaría el puente de una carpeta aislada
  wdp1_candidate, no modifica el puente 0982 histórico. Sin comandos de escritura.
- PREPARAR_MENU_BETA.cmd: genera en TEMP un paquete aislado y compila el DLL
  contra las referencias FM con comprobación previa del build, lector y FM
  cerrado. NO instala, no copia a Steam y no modifica partidas, DB, ejecutables
  ni menú instalado. Validación de staging offline, no build C# en Windows.
  No usar el paquete staged como instalador; aún falta el despliegue transaccional
  con respaldo/reversión y la validación real de interfaz. No ejecutar CMD aún
  salvo decisión explícita de preparar el DLL. No reponer B/C hasta disponer de
  la corrección instalada y autorización para hacerlo.

Validación: 642 pruebas Python (405 motor, 213 menú, 15 copia, 8 preflight,
1 staging). Rust no modificado; 17 pruebas de Windows previas acreditadas por
captura del usuario. Python 3.13 con adaptador local libzstd, no distribuido.
C# no compilado; no dotnet ni bibliotecas Unity/IL2CPP del juego disponibles.
Sin acceso en vivo a FM durante esta fase, cero escrituras de juego.

Pendientes: identidad/ascendencia verificable, registro de producción,
automatización del escritor, alcance y ventana estadística, instalación real
con rollback, prueba integrada en otra carrera con par anual. No confundir
registro/previa/ensayo en copia con beta automática ni generar nuevas partidas
artificialmente. Conservar código y compilación Rust previa del usuario.
