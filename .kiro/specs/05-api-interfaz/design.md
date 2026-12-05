# Spec 05: API e interfaz. Diseño

## Arquitectura

```mermaid
flowchart LR
  subgraph Web[web: React + Vite + TS + Tailwind]
    V[Verificar]
    R[Resultados]
    A[Anotar]
  end
  subgraph API[FastAPI en 127.0.0.1]
    RP[rutas perfil y corpus]
    RD[rutas descripciones]
    RV[rutas verificar]
    RM[rutas metricas]
    RA[rutas anotacion]
    AL[almacén en memoria con TTL]
  end
  V --> RP & RD & RV
  R --> RM
  A --> RA
  RP --> AL
  RV --> PR[prediccion.py]
  PR --> RG[reglas.py + rasgos.py]
  PR --> MD[(models/*.joblib)]
  RP --> PF[perfilado.py + normalizacion.py]
  RD --> DJ[(descriptions.jsonl)]
  RD -. si hay claves .-> GN[generacion.py]
  RM --> MJ[(reports/metrics.json)]
  RA --> HJ[(data/annotations/hojas/anotador.csv)]
```

La API no reentrena ni modifica modelos, métricas ni descripciones. Solo escribe en la hoja de anotación del anotador.

## Módulos

| Módulo | Responsabilidad |
|---|---|
| `src/ia5/prediccion.py` | `verificar(perfil, columna, descripcion, verificador, unidad=None)`: afirmaciones, reglas, features, probabilidad, etiqueta. Lo usan el CLI `predict` y la API |
| `src/ia5/api/app.py` | Aplicación, CORS local, montaje de `web/dist`, manejo central de errores |
| `src/ia5/api/esquemas.py` | Modelos pydantic de peticiones y respuestas |
| `src/ia5/api/almacen.py` | Perfiles subidos en memoria con TTL |
| `src/ia5/api/rutas/{perfil,corpus,descripciones,verificar,metricas,anotacion}.py` | Un archivo por grupo de endpoints |

Comando de arranque: `python -m ia5.api` (uvicorn, `127.0.0.1`, puerto configurable). El contrato del CLI no cambia; `python -m ia5 predict` es la versión de línea de comandos de `/api/verificar`.

## Endpoints

| Método y ruta | Entrada | Salida | Errores |
|---|---|---|---|
| `GET /api/salud` | | `version`, `modelos`, `hay_metricas`, `generacion_disponible`, `datos_origen` | |
| `POST /api/perfil` | multipart: `archivo` (CSV), `formato_fecha` (str, opcional), `separador_decimal` (str, opcional), `columna_temporal` (str, opcional) | `perfil_id`, `n_filas`, `n_columnas`, `columnas`, `excluidas` | 422 formato; 413 tamaño |
| `GET /api/corpus` | | lista de `{familia_id, archivo_id, n_filas, n_columnas}` | |
| `GET /api/perfiles/{perfil_id}/columnas` | | lista de `{clave, nombre_original, tipo_logico, es_codigo, pct_nulos, n_unicos}` | 404 perfil expirado |
| `GET /api/descripciones` | `familia_id`, `columna` | lista de descripciones guardadas (`id_descripcion`, `modelo_alias`, `descripcion`, `datos_origen`) | 404 |
| `POST /api/descripciones/generar` | `{perfil_id o familia_id, columna, modelo_alias}` | `{descripcion, modelo_alias, modelo_id, fecha_utc}` | 503 sin claves o servicio |
| `POST /api/verificar` | `{perfil_id o familia_id, columna, descripcion, verificador, unidad?}` | Ver abajo | 404, 422 |
| `GET /api/metricas` | | contenido de `metrics.json` | 404 sin archivo |
| `GET /api/anotacion/siguiente` | `anotador` | `{id_item, familia_id, columna, descripcion, perfil_verdad, progreso: {hechos, total}}` o `{terminado: true}` | 404 sin hoja |
| `POST /api/anotacion` | `{anotador, id_item, err_RANGO_FECHAS, err_UNIDADES, err_VALOR_INEXISTENTE, err_TIPO_COLUMNA, err_CIFRAS, otro_error, fragmento_error, etiqueta, no_verificable, duda, notas}` | `{guardado: true, progreso}` | 422 incoherencia |

### Respuesta de `/api/verificar`

| Campo | Tipo |
|---|---|
| `etiqueta` | `con_error` o `sin_error` |
| `probabilidad` | float 0 a 1, o null si el verificador es `reglas` |
| `umbral` | float o null |
| `verificador` | str (nombre del modelo usado) |
| `reglas` | lista de `{tipo, regla_id, activada, evaluable, fragmentos: [{texto, inicio, fin}], valor_citado, valor_esperado, explicacion}` |
| `features` | mapa de `x_*` a número |
| `advertencias` | lista de str (por ejemplo «unidad no confirmada») |
| `datos_origen` | `real` o `fixture` |

`inicio` y `fin` son posiciones de carácter en `descripcion` tal como se envió (sin recortes ni normalización de espacios).

### Cuerpos de `/api/anotacion/siguiente`

Nunca incluye `modelo_*`, `condicion`, `reglas`, `features`. Una prueba compara las claves de la respuesta con una lista permitida.

## Frontend (`web/`)

```
web/
  index.html  package.json  vite.config.ts  tailwind.config.js  tsconfig.json
  src/
    main.tsx  App.tsx
    api/cliente.ts            llamadas tipadas a /api
    tipos/                    tipos de las respuestas
    vistas/Verificar.tsx  Resultados.tsx  Anotar.tsx
    componentes/MatrizConfusion.tsx  FragmentoResaltado.tsx  TablaMetricas.tsx
                BannerEjemplo.tsx  EstadoVacio.tsx  SelectorTabla.tsx  FormularioAnotacion.tsx
  tests/
```

### Vista Verificar

1. Fuente: subir CSV (con opciones de formato de fecha y separador decimal) o elegir tabla del corpus.
2. Columna: lista con tipo lógico y marca de código.
3. Descripción: textarea, selector de descripciones guardadas (tres modelos) y botón «Generar» (deshabilitado con explicación si `generacion_disponible` es falso).
4. Verificador: mejor modelo, árbol, random forest o reglas.
5. Resultado: etiqueta y probabilidad, descripción con los fragmentos resaltados (`FragmentoResaltado`), lista de reglas activadas con valor citado y esperado, reglas no evaluables y tabla de features.

### Vista Resultados

Selector de modelo; `MatrizConfusion` con un conmutador entre absoluta y normalizada, y ambas visibles en pantallas anchas; `TablaMetricas` por clase y macro con IC; comparación contra clase mayoritaria y reglas con `ml_supera_reglas` y `ic_excluye_cero`; gráficos de tasa por modelo y por tipo (barras con SVG simple o Tailwind, sin librería extra salvo necesidad justificada); precisión y recall de las reglas por tipo. Sin `metrics.json`: `EstadoVacio` con el comando que lo genera.

### Vista Anotar

Campo de anotador (texto libre, guardado en `localStorage` solo como comodidad), tarjeta con el ítem, formulario con `FormularioAnotacion`, botón «Guardar y siguiente», barra de progreso. El campo `etiqueta` se deriva de las casillas y se muestra sin poder contradecirlas.

## Manejo de errores

| Situación | Respuesta |
|---|---|
| Perfil expirado o desconocido | 404 «El perfil expiró; vuelva a subir el archivo» |
| CSV demasiado grande | 413 con el límite |
| CSV con codificación o formato de fecha inválido | 422 con el motivo y el ejemplo |
| Sin claves o sin servicio de generación | 503 con la sugerencia de usar una descripción guardada |
| Modelo entrenado ausente | 503 «Entrene los modelos con `python -m ia5 train`»; se puede usar `reglas` |
| Versión de scikit-learn distinta | 500 con mensaje claro y sin rastro interno |
| Sin `metrics.json` | 404 con el comando `python -m ia5 evaluate` |
| Hoja de anotación ausente | 404 con el comando `python -m ia5 annotation-sheet` |
| Anotación incoherente | 422 con el campo en conflicto |
| Cualquier excepción no prevista | 500 con mensaje genérico en español; el detalle va al log local, sin claves |

## Estrategia de pruebas

| Archivo | Prueba |
|---|---|
| `tests/api/test_perfil.py` | Subida válida, formato de fecha contradictorio, tamaño, columna personal excluida, expiración |
| `tests/api/test_verificar.py` | Respuesta con el esquema; fragmentos con `inicio` y `fin` correctos; `reglas` sin probabilidad; no evaluables; coincidencia con `python -m ia5 predict` |
| `tests/api/test_descripciones.py` | Guardadas sin claves; 503 de generar sin claves |
| `tests/api/test_metricas.py` | 404 sin archivo; respuesta con `datos_origen`; aviso con `fixture` |
| `tests/api/test_anotacion.py` | Respuesta ciega (lista de claves permitida); incoherencia 422; escritura atómica; fin de hoja |
| `tests/api/test_seguridad.py` | Sin claves ni rutas absolutas en respuestas; CORS solo local |
| `web/tests/MatrizConfusion.test.tsx` | Ejes rotulados, valores absolutos y normalizados en celdas |
| `web/tests/FragmentoResaltado.test.tsx` | Resaltado por offsets, incluidos varios fragmentos y tildes |
| `web/tests/Resultados.test.tsx` | Estado vacío con respuesta 404; no muestra datos `fixture` |
| `web/tests/Anotar.test.tsx` | Etiqueta derivada de casillas; no se muestran campos del modelo |

## Decisiones y supuestos

- La API es un envoltorio fino. La lógica vive en `src/ia5/` y se prueba allí.
- No hay base de datos ni usuarios. El anotador es un texto. Cada anotador tiene su hoja.
- Los CSV subidos nunca llegan a un modelo externo. Generar solo opera con tablas del corpus (ya sin columnas personales) o con un perfil subido tras la exclusión.
- La interfaz no guarda las descripciones generadas en `descriptions.jsonl`, para no mezclar descripciones de la demo con datos del experimento.
