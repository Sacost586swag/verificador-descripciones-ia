---
inclusion: always
---

# Producto: verificador de descripciones generadas por IA (tema IA5)

Trabajo de investigación de Inteligencia Artificial (ICC604, Universidad del Azuay). Tema IA5: «Detección de errores en las descripciones generadas por IA».

## Qué construimos

Un verificador que detecta cuándo la descripción de una columna, escrita en español por una IA, contradice los datos de esa columna. Con él medimos con qué frecuencia y de qué tipo se equivocan tres modelos generadores.

AutoDDG (VIDA-NYU, Apache-2.0, DOI 10.1145/3786626) es el generador y el primer perfilador. Nuestro aporte es el verificador: un clasificador entrenado y evaluado por nosotros, comparado con una línea base de reglas y con la clase mayoritaria.

## Pasos obligatorios del tema

| Paso | Resultado en el repositorio |
|---|---|
| 1. Catalogar tipos de error | Cinco tipos: RANGO_FECHAS, UNIDADES, VALOR_INEXISTENTE, TIPO_COLUMNA, CIFRAS (`docs/guia_anotacion.md`) |
| 2. Generar descripciones | `data/descriptions/descriptions.jsonl`, unas 450, de 3 modelos |
| 3. Verificar contra el perfil estadístico | Reglas y clasificador sobre el perfil de verdad |
| 4. Anotar a mano una muestra | `data/annotations/`, ciega, con kappa de Cohen sobre el 20 % |
| 5. Tasa de error por modelo y tipo | `reports/metrics.json` y figuras |

## Usuarios

- El grupo de trabajo: genera, anota, entrena y escribe el artículo.
- El docente y el tribunal: ejecutan el README, ven la demo y revisan la evidencia de ML.

## Experiencia de uso (tres vistas)

1. **Verificar**: cargar un CSV o elegir una tabla del corpus, elegir columna, ingresar o generar una descripción y ver etiqueta, probabilidad, reglas activadas con el fragmento señalado y features.
2. **Resultados**: matriz de confusión absoluta y normalizada, métricas por clase y macro, líneas base, tasas de error por modelo y por tipo.
3. **Anotar**: siguiente ítem y guardar anotación, sin mostrar el modelo generador ni el veredicto de las reglas.

La demostración funciona con descripciones ya guardadas aunque no haya claves ni red.

## Criterios de éxito

- Un clasificador propio, entrenado y evaluado sobre un test retenido por familias, con comparación contra las líneas base.
- Todo número del artículo sale de un comando del repositorio.
- Si el aprendizaje automático no supera a las reglas, se reporta así.

## Entregables humanos que el repositorio debe alimentar

Artículo Springer LNCS en español (6 a 8 páginas, 10 o más referencias revisadas por pares con DOI/ISBN, anexo de declaración de uso de IA) y video de 5 minutos o menos con demo en vivo y subtítulos. Los agentes no los redactan ni los graban.

Detalle de requisitos: `.kiro/specs/`. Trazabilidad: `docs/trazabilidad.md`.
