# Trazabilidad

Cada requisito de la materia y cada criterio de rúbrica se asocia con IDs de requisito (en `.kiro/specs/*/requirements.md`) y con tareas (en `.kiro/specs/*/tasks.md`). Regla de alcance: una tarea que no trace a una fila de este documento no entra (`.kiro/steering/alcance.md`).

Convenciones: `DAT` (spec 01), `GEN` (02), `VER` (03), `ENT` (04), `INT` (05), `REP` (06). Tareas `Tss-nn`, donde `ss` es el número del spec.

## 1. Requisitos de la materia

| ID | Requisito de la materia | Requisitos | Tareas |
|---|---|---|---|
| MAT-01 | Técnica de ML entrenada y evaluada por nosotros (solo prompting no cumple) | ENT-007, ENT-010, ENT-011, VER-010 | T03-13, T03-14, T04-06, T04-09, T04-15, T04-20 |
| MAT-02 | Tipo de aprendizaje y tarea | ENT-001 | T04-15 |
| MAT-03 | Origen, tamaño, clases, balance y limpieza de datos | DAT-001 a DAT-013, DAT-021, DAT-022, DAT-025, GEN-008, GEN-011, GEN-012, ENT-002, ENT-021, ENT-022 | T01-03, T01-04, T01-06, T01-07, T01-13, T01-16, T01-22, T02-14, T02-17, T04-04 |
| MAT-04 | Features e importancia | VER-010, ENT-013 | T03-13, T03-14, T04-11 |
| MAT-05 | Partición sin fuga de información | ENT-003, ENT-004, ENT-005, ENT-008, ENT-009, ENT-010, ENT-022 | T04-02, T04-03, T04-06, T04-07 |
| MAT-06 | Algoritmo e hiperparámetros, con búsqueda y valores finales | ENT-007, ENT-019, ENT-024 | T04-01, T04-06, T04-08 |
| MAT-07 | Accuracy, precision, recall y F1 por clase y macro | ENT-011, ENT-012 | T04-09, T04-10 |
| MAT-08 | Comparación con línea base y mejora | ENT-006, ENT-012, ENT-018, VER-009 | T03-12, T04-05, T04-10, T04-15 |
| MAT-09 | Matriz de confusión sobre test: ejes rotulados, absoluta y normalizada, justificada | ENT-011, ENT-020, ENT-023, INT-010 | T04-09, T04-18, T04-19, T04-21, T05-12 |
| MAT-10 | Interfaz: cargar o ingresar datos, ejecutar el modelo, ver resultados y matriz | INT-001 a INT-018 | T05-01 a T05-18 |
| MAT-11 | Repositorio: README, código, datos originales y procesados (o enlace oficial), modelos, scripts, figuras, `requirements.txt` con versiones, semillas | DAT-001, DAT-023, GEN-001, GEN-002, REP-001, REP-002, REP-003, REP-005, REP-006, REP-007, REP-014, REP-015, INT-015 | T01-01, T01-24, T02-01, T02-02, T04-08, T05-15, T06-01, T06-02, T06-06, T06-07, T06-08, T06-10, T06-14, T06-19 |
| MAT-12 | El README reproduce los resultados, incluida la matriz | REP-001, REP-004, REP-012, REP-013, REP-017 | T06-03, T06-04, T06-05, T06-10, T06-13 |
| MAT-13 | Artículo Springer LNCS en español, 6 a 8 páginas (humano) | REP-008, REP-011 | T06-08, T06-09, T06-15 |
| MAT-14 | 10 o más referencias revisadas por pares con DOI o ISBN (humano) | REP-011 | T06-16 |
| MAT-15 | Anexo de declaración de uso de IA | REP-009, REP-011 | T06-11, T06-15 |
| MAT-16 | Video de 5 minutos o menos con demo en vivo y subtítulos (humano) | REP-010, INT-006 | T05-18, T06-12, T06-17 |

## 2. Pasos obligatorios del tema IA5

| ID | Paso | Requisitos | Tareas |
|---|---|---|---|
| TEMA-1 | Catalogar tipos de error | VER-001 | T03-01, T03-02, T03-18 |
| TEMA-2 | Generar descripciones de varios datasets con distintos modelos | GEN-001 a GEN-016, DAT-020 | T01-21, T02-01 a T02-20 |
| TEMA-3 | Verificar automáticamente contra el perfil estadístico | DAT-014 a DAT-019, DAT-024, VER-002 a VER-011, INT-005 | T01-18, T01-19, T01-20, T03-03 a T03-14, T05-01, T05-04 |
| TEMA-4 | Anotar a mano una muestra para medir la precisión del verificador | VER-012 a VER-018, ENT-015, ENT-016, INT-008, INT-011 | T03-15 a T03-22, T04-13, T04-14, T05-07, T05-13 |
| TEMA-5 | Tasa de error por modelo y por tipo de error | ENT-014 | T04-12 |

## 3. Rúbrica

La rúbrica oficial no estaba completa en el encargo. Solo se conocen los pesos de todos los criterios y los nombres de V1 a V4. Los demás criterios están **POR VERIFICAR**: no se les asigna requisito hasta que una persona copie su descripción exacta de la rúbrica oficial (tarea T06-18). Suma de pesos, calculada: criterios A 4,0 y criterios V 3,0, total 7,0.

| Criterio | Peso | Descripción | Requisitos | Tareas |
|---|---|---|---|---|
| A1 | 0,4 | POR VERIFICAR contra la rúbrica | Pendiente (T06-18) | Pendiente (T06-18) |
| A2 | 0,4 | POR VERIFICAR contra la rúbrica | Pendiente (T06-18) | Pendiente (T06-18) |
| A3 | 0,5 | POR VERIFICAR contra la rúbrica | Pendiente (T06-18) | Pendiente (T06-18) |
| A4 | 0,8 | POR VERIFICAR contra la rúbrica | Pendiente (T06-18) | Pendiente (T06-18) |
| A5 | 0,6 | POR VERIFICAR contra la rúbrica | Pendiente (T06-18) | Pendiente (T06-18) |
| A6 | 0,6 | POR VERIFICAR contra la rúbrica | Pendiente (T06-18) | Pendiente (T06-18) |
| A7 | 0,4 | POR VERIFICAR contra la rúbrica | Pendiente (T06-18) | Pendiente (T06-18) |
| A8 | 0,3 | POR VERIFICAR contra la rúbrica | Pendiente (T06-18) | Pendiente (T06-18) |
| V1 | 0,9 | Demo | INT-005, INT-006, INT-009, INT-010, INT-017, REP-010 | T05-04, T05-05, T05-11, T05-12, T05-17, T05-18, T06-12, T06-17 |
| V2 | 0,6 | Evidencia de ML | ENT-001 a ENT-025 | T04-01 a T04-21 |
| V3 | 0,5 | Matriz de confusión | ENT-011, ENT-020, ENT-023, INT-010 | T04-09, T04-18, T04-19, T04-21, T05-12 |
| V4 | 0,3 | Interfaz | INT-001 a INT-018 | T05-01 a T05-18 |
| V5 | 0,4 | POR VERIFICAR contra la rúbrica | Pendiente (T06-18) | Pendiente (T06-18) |
| V6 | 0,3 | POR VERIFICAR contra la rúbrica | Pendiente (T06-18) | Pendiente (T06-18) |

## 4. Trazabilidad inversa: por qué existe cada grupo de requisitos

Un requisito que no aparezca en esta tabla no tiene justificación y debe retirarse o justificarse.

| Requisitos | Soportan | Justificación |
|---|---|---|
| DAT-001 a DAT-004, DAT-025 | MAT-03, MAT-11 | Origen, licencia y enlace oficial de los datos; exclusión de fuentes que identifican contribuyentes |
| DAT-005, DAT-006, DAT-018 | MAT-03 | Limpieza de datos y privacidad antes de enviar muestras a modelos externos |
| DAT-007 a DAT-013 | MAT-03, TEMA-3 | Normalización de fechas, decimales y cabeceras; comprobación de hipótesis; evita las trampas 1 y 2 de AutoDDG |
| DAT-014 a DAT-019, DAT-024 | TEMA-3, MAT-04 | Perfil de verdad contra el que se verifica y de donde salen los features |
| DAT-020 | TEMA-2 | Muestra fija de 20 filas que reciben los tres modelos |
| DAT-021, DAT-022 | MAT-03 | Tamaño del corpus y definición de familia |
| DAT-023 | MAT-11 | Qué se versiona |
| GEN-001 a GEN-016 | TEMA-2, MAT-03, MAT-11 | Generación de las descripciones con trazabilidad por descripción; piloto que determina el balance de clases |
| VER-001 | TEMA-1 | Catálogo cerrado de tipos |
| VER-002 a VER-009, VER-011 | TEMA-3, MAT-08 | Verificador de reglas, línea base |
| VER-010 | MAT-01, MAT-04 | Features del clasificador propio |
| VER-012 a VER-018 | TEMA-4, MAT-03 | Anotación manual ciega, acuerdo y etiquetas finales (clases del dataset) |
| ENT-001 a ENT-025 | MAT-01 a MAT-09, TEMA-4, TEMA-5 | Evidencia de ML y resultados del tema |
| INT-001 a INT-018 | MAT-10, MAT-09, MAT-16, TEMA-3, TEMA-4 | Interfaz y demo |
| REP-001 a REP-017 | MAT-11 a MAT-16 | Repositorio reproducible y soporte de los entregables humanos |

## 5. Puntos POR VERIFICAR consolidados

| Punto | Tarea que lo comprueba |
|---|---|
| URLs, esquemas y licencia de las otras familias del SRI | T01-03 |
| Licencia y estructura de SERCOP (OCDS) | T01-04 |
| Hipótesis sobre cambios entre años de Vehículos Nuevos (cabeceras, codificación, fecha, cantón, Ñ, 241.363 filas, 31,6 % de nulos) | T01-15 |
| Unidades (USD, cilindrada) según el diccionario oficial | T01-19 |
| Exactitud del perfil de verdad | T01-23 |
| Versión de Python compatible con AutoDDG | T02-01 |
| Interfaz real de AutoDDG y de `ClaudeCodeClient`; detección del muestreo interno | T02-03 |
| Identificadores de los modelos de OpenRouter y Ollama | T02-08 |
| Criterio de decisión con perfil o sin perfil | T02-17 |
| Definición de `x_desv_rel_rango` | T03-13 |
| Ampliación de CIFRAS a mínimo, media y mediana; regla de `otro_error`; tolerancia de redondeo | T03-18 |
| Número de anotadores y desempate | T03-20, T03-21 |
| Vehículos Nuevos siempre en entrenamiento o no | T04-03 |
| Costo relativo de FN y FP | T04-21 |
| Versiones de pandas y demás dependencias | T06-01 |
| Licencia del código del grupo | T06-07 |
| Criterios A1 a A8, V5 y V6 de la rúbrica | T06-18 |
| Plantilla LNCS y referencias | T06-15, T06-16 |

## 6. Decisiones de herramientas web

| Decisión | Fecha | Origen | Justifica |
|---|---|---|---|
| Se aprueban Vitest, `@testing-library/react`, `@testing-library/user-event`, `@testing-library/jest-dom` y `jsdom` como herramientas de prueba de `web/`. Cierra el POR CONFIRMAR de T05-09. | 2026-12-06 | Aprobación explícita del usuario en la sesión de construcción del plan 05 | INT-015, MAT-10 |
| No se instalan librerías de animación (GSAP, Framer Motion) ni de gráficos. El movimiento usa transiciones CSS y los gráficos son SVG escrito a mano. | 2026-12-06 | Decisión del usuario; `alcance.md` y `frontend.md` (sin librerías pesadas sin requisito) | INT-016 |
| Se registran como infraestructura implícita de React, Vite y Tailwind (no figuran en `tech.md`): `react`, `react-dom`, `vite`, `@vitejs/plugin-react`, `typescript`, `tailwindcss` (3.x), `postcss`, `autoprefixer`, `@types/react`, `@types/react-dom` y `@testing-library/dom` (requerida por `@testing-library/react`). Versiones exactas en `web/package-lock.json`. | 2026-12-06 | Registro del implementador; la revisión pidió dejar constancia. Un grupo que no las quiera debe decidirlo antes de T06-01 | INT-009, INT-015, MAT-10 |
