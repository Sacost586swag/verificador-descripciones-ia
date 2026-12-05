# Spec 06: Reproducibilidad y entregables. Diseño

## Arquitectura de `reproduce`

```mermaid
flowchart TD
  subgraph Versionado[Entradas versionadas]
    PF[data/profiles/]
    DJ[data/descriptions/descriptions.jsonl]
    AN[data/annotations/anotaciones_finales.csv]
    SP[configs/split.yaml]
    MD[models/]
    FE[data/features/features.csv]
  end
  PF & DJ --> RU[rules]
  RU --> FT[features]
  FT --> CMP1{¿igual a features.csv versionado?}
  FE --> CMP1
  CMP1 -->|sí| EV[evaluate con modelos guardados]
  AN & SP & MD --> EV
  EV --> TM[(tmp/metrics.json + tablas)]
  TM --> CMP2{¿coincide con reports/metrics.json?}
  CMP2 --> FG[figures]
  FG --> OUT[OK o lista de diferencias; rutas de las matrices]
  CMP1 -->|no| ERR[diferencias de features]
```

`reproduce` escribe en un directorio temporal y compara; solo reescribe `reports/` con `--actualizar`, y esa opción exige que el usuario lo pida. Con `--retrain` se inserta `train` antes de `evaluate`.

Sin red: la prueba bloquea los sockets durante `reproduce` y falla si algo intenta conectar. Sin claves: la prueba borra las variables de entorno de claves. Sin AutoDDG: la prueba comprueba que `reproduce` no importa `autoddg`.

## Módulos

| Módulo | Responsabilidad |
|---|---|
| `src/ia5/reproducir.py` | `reproduce`, `reproduce --check`, comparación con tolerancias, manifiesto |
| `src/ia5/azar.py` | Constante `SEMILLA` (spec 01) |
| `tests/test_reproducir.py`, `tests/test_semillas.py`, `tests/test_secretos.py` | Pruebas |

## Orden de comandos del pipeline (para el README)

| # | Comando | Red | Claves | `data/raw/` | Humano |
|---|---|---|---|---|---|
| 1 | `python -m ia5 download` | sí | no | escribe | |
| 2 | `python -m ia5 normalize` | no | no | lee | |
| 3 | `python -m ia5 profile` | no | no | lee `processed/` | |
| 4 | `python -m ia5 generate --piloto` | sí o local | sí | no | |
| 5 | `python -m ia5 annotation-sheet` | no | no | no | |
| 6 | Anotar piloto y decidir condición | no | no | no | sí |
| 7 | `python -m ia5 generate` | sí o local | sí | no | |
| 8 | `python -m ia5 annotation-sheet` y anotación completa | no | no | no | sí |
| 9 | `python -m ia5 merge-annotations` | no | no | no | |
| 10 | `python -m ia5 split --congelar` | no | no | no | revisión |
| 11 | `python -m ia5 rules` (con `--calibrar` opcional antes) | no | no | no | |
| 12 | `python -m ia5 features` | no | no | no | |
| 13 | `python -m ia5 augment` | no | no | no | |
| 14 | `python -m ia5 train` (y `--con-aumento`) | no | no | no | |
| 15 | `python -m ia5 evaluate` | no | no | no | |
| 16 | `python -m ia5 figures` | no | no | no | |
| 17 | `python -m ia5 reproduce` | no | no | no | |

Los pasos 4, 7 y 8 no se reproducen: producen archivos versionados (`descriptions.jsonl`, anotaciones). A partir del paso 9, todo parte de archivos versionados.

## Esquemas

### `reports/manifiesto.json`

`generado_utc` (str), `python` (str), `paquetes` (mapa nombre a versión: scikit-learn, pandas, numpy, scipy, joblib, matplotlib), `semilla` (int), `entradas` (mapa ruta a SHA-256: `split.yaml`, `features.csv`, `anotaciones_finales.csv`, `descriptions.jsonl`, `models/metadatos.json`), `tolerancias` (`{conteos: 0, reales: float}`), `sistema` (str). Lo escribe `evaluate`, no `reproduce`.

### `reports/evaluaciones.log`

Una línea JSON por ejecución de `evaluate` (spec 04).

### `reports/reproduccion.json`

Resultado de la última comprobación: `fecha_utc`, `estado` (`OK` o `DIFERENCIAS`), lista de `{clave, esperado, obtenido, tolerancia}`. Lo escribe `reproduce`.

### `docs/mapa_numeros_articulo.md`

Tabla con columnas: `numero_o_figura` (como aparece en el artículo), `seccion`, `valor`, `comando`, `archivo`, `clave` (ruta dentro de `metrics.json`, por ejemplo `test.random_forest.macro.f1`), `fecha_verificacion`, `verificado_por`. La llenan personas; `reproduce --check` avisa si el archivo está vacío.

## README: contenido

1. Título, resumen y estado (qué existe y qué falta).
2. Requisitos y versiones.
3. Instalación (entorno virtual, `pip install -r requirements.txt`, `npm --prefix web ci`).
4. Inicio rápido de la demo sin claves.
5. Reproducir resultados: `python -m ia5 reproduce`, dónde quedan las métricas, las figuras y la matriz.
6. Pipeline completo (tabla de arriba).
7. Datos: tabla de fuentes (`reports/tablas/fuentes.md`), licencias, exclusiones.
8. Modelos entrenados y metadatos.
9. Semillas y determinismo (qué se reproduce y qué no).
10. Limitaciones.
11. Atribución a AutoDDG (DOI 10.1145/3786626) y a datos abiertos.
12. Declaración de uso de IA y trazabilidad.
13. Licencia.

El README no repite números de resultados; los enlaza a `reports/metrics.json` o los muestra con la salida de `reproduce`.

## Manejo de errores

| Situación | Comportamiento |
|---|---|
| Falta una entrada versionada | `reproduce` lista las rutas faltantes y sale con código distinto de cero |
| `features.csv` regenerado difiere | Muestra primeras diferencias; no continúa |
| Métricas difieren | Lista de diferencias con tolerancia; código distinto de cero |
| Versión de scikit-learn distinta de la del manifiesto | Aviso fuerte y sugerencia de recrear el entorno |
| `metrics.json` con `parcial: true` | `reproduce --check` falla |
| Datos `fixture` en `reports/` | `reproduce --check` falla |
| Patrón de clave en un archivo versionado | La prueba `test_secretos` falla |

## Estrategia de pruebas

| Archivo | Prueba |
|---|---|
| `test_reproducir.py` | Con datos de juguete: sin red (sockets bloqueados), sin claves, sin importar AutoDDG; detecta una métrica alterada; `--check` lista lo que falta |
| `test_semillas.py` | Ningún `random_state=None` ni aleatoriedad sin semilla en `src/` |
| `test_secretos.py` | Ningún patrón de clave en archivos versionados; `.gitignore` incluye `.env` |
| `test_tablas.py` | Las tablas salen de `metrics.json` y no de otra fuente |

## Decisiones y supuestos

- `reproduce` usa los modelos guardados por defecto porque la búsqueda con `GridSearchCV` puede variar entre plataformas. `--retrain` queda disponible y compara.
- Solo se reproduce lo que puede reproducirse. La generación depende de modelos externos no deterministas y la anotación es humana; ambas producen archivos versionados.
- El artículo, la bibliografía y el video son del grupo. El repositorio entrega tablas, figuras y el mapa de números.
