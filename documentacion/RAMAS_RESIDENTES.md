# Comparación de ramas residentes (03/12/2026)

Base Windows `b0cb4bf`, árbol reconstruido `cfa2779a3df78981a759a79923930f4fbeb3addb`.

El nuevo `auditar_ramas_residentes.py` compara dos SHA exactos con el grafo observado existente. Lee una copia temporal de SQLite sin reproyectar el ZIP ni modificar el registro de producción. Para cada tramo del camino hacia el ancestro común, exige la corroboración del auditor residente (LOAD y SAVE de menú, cursor, sesión, perfil y arista observada). Un mismo UUID candidato sin camino demostrado no implica identidad del contenido ni una rama común. Una palabra opaca, un nombre, una fecha o una población coincidentes nunca unen componentes. El auditor de recarga ahora exige igualdad de digest del perfil entre SAVE y LOAD posterior del mismo SHA.

Resultados: `RESIDENT_ANCESTOR_PATH_CORROBORATED_ONLY` (uno es antecesor observado del otro), `RESIDENT_DIVERGENT_BRANCHES_CORROBORATED_ONLY` (caminos observados separados desde un ancestro común), `DISTINCT_REGISTERED_CAREER_CANDIDATES_ONLY` (anclas registradas distintas), `DISCONNECTED_SAME_CAREER_CANDIDATE_ONLY` (misma ancla candidata sin camino), `SAME_OBSERVED_CONTENT_ONLY` (mismo SHA con componente anclado), `OBSERVED_BRANCH_EVIDENCE_INCOMPLETE`, `UNANCHORED_COMPONENT_ONLY`, `MISSING_OBSERVED_CONTENT`, `BLOCKED_COMPONENT_CONFLICT` o `NO_COMMON_OBSERVED_ANCESTOR`. Ningún resultado acredita identidad o ascendencia nativa ni selecciona padre/checkpoint de producción. Las ramas no implican aún aislamiento del ciclo anual en producción.

Uso desde raíz con PYTHONPATH a `codigo/menu_0982`, `codigo/motor_y_escritores` y `dependencias/fmsave_01410`:

```
python -B auditar_ramas_residentes.py --left SHA_A --right SHA_B --output informe.json
```

La salida debe ser nueva. Se puede ejecutar con FM cerrado o abierto sin interactuar. Las pruebas incluyen ramas sintéticas de varias generaciones, conflicto, perfiles discordantes tras reinicio, falta de recibo, anclas independientes, copia temporal de SQLite y reconstrucción del último informe Windows archivado (no es replay nativo). Linux: 13 nuevas pruebas, 93 específicas y 426 del menú superadas; conjuntos parcialmente solapados. No se repite el ensayo previo. Pendiente comprobar la comparación contra el SQLite real de Windows; si no existen dos ramas automáticas completas en el registro, la divergencia real queda pendiente. No se instala nada ni se cambia el escritor. Objetivos 14/15/18 siguen parciales; 13/8/1 intactos.
