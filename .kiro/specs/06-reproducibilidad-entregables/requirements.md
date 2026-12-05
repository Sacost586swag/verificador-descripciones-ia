# Spec 06: Reproducibilidad y entregables. Requisitos

Trazabilidad a la materia: MAT-11, MAT-12, MAT-13, MAT-14, MAT-15, MAT-16. Rúbrica: V1 (demo), V2 (evidencia de ML) y los criterios A y V5 y V6 sin definir en el encargo (ver `docs/trazabilidad.md`).

## Glosario

- **Entregable técnico**: lo que el repositorio contiene (código, datos, modelos, figuras, README).
- **Entregable humano**: artículo LNCS y video. Los redacta y graba el grupo; el repositorio solo los alimenta.
- **Manifiesto de reproducción**: `reports/manifiesto.json`, con huellas de las entradas y versiones del entorno usadas al generar las métricas.

## Historias de usuario

- **U1.** Como docente, quiero seguir el README y obtener las mismas métricas y la misma matriz de confusión, para validar el trabajo.
- **U2.** Como integrante del grupo, quiero que cada número del artículo tenga un comando y un archivo de origen, para no citar cifras sin respaldo.
- **U3.** Como integrante del grupo, quiero una plantilla de declaración de uso de IA y una lista de verificación de la demo y del video.
- **U4.** Como integrante del grupo, quiero saber qué falta para entregar, con la lista de comprobaciones automáticas y manuales.

## Criterios de aceptación (EARS)

### Repositorio

- **REP-001.** THE SYSTEM SHALL incluir un `README.md` con: objetivo, requisitos (Python, Node), instalación, estructura, arranque de la API y la interfaz, orden de los comandos del pipeline indicando cuáles necesitan red, claves o `data/raw/`, cómo reproducir resultados y matriz, fuentes de datos con enlaces oficiales y licencias, semillas, cita de AutoDDG (DOI 10.1145/3786626), limitaciones y enlace a `docs/declaracion_uso_ia.md`.
- **REP-002.** THE SYSTEM SHALL incluir `requirements.txt` con todas las dependencias de Python fijadas con `==`, incluida la línea de AutoDDG por commit, `openai==1.61.0` y `scikit-learn==1.6.1`, y `web/package-lock.json` para las dependencias de la web. THE SYSTEM SHALL documentar la versión de Python usada.
- **REP-003.** THE SYSTEM SHALL tomar toda semilla de una sola constante (42) definida en `src/ia5/azar.py` o en `configs/entrenamiento.yaml`, y una prueba SHALL fallar si el código de `src/` usa `random_state=None` o una fuente de aleatoriedad sin semilla.
- **REP-006.** THE SYSTEM SHALL versionar `configs/`, `data/samples/`, `data/profiles/`, `data/descriptions/`, `data/annotations/`, `data/features/`, `models/`, `reports/` y `docs/`, y SHALL excluir `data/raw/`, `data/processed/`, `.env` y `web/node_modules/`. IF un archivo versionado supera `tamano_max_git_mb` (valor POR DECIDIR), THEN THE SYSTEM SHALL advertirlo en `reproduce --check`.
- **REP-007.** THE SYSTEM SHALL incluir una licencia para el código del grupo (elección POR DECIDIR) y una nota de atribución a AutoDDG (Apache-2.0). IF se copia código de AutoDDG, THEN THE SYSTEM SHALL conservar su aviso de licencia.
- **REP-014.** THE SYSTEM SHALL generar `reports/tablas/fuentes.md` desde `configs/sources.yaml` y el manifiesto con familia, URL oficial, licencia, fecha de descarga y SHA-256 de cada archivo.

### Reproducción

- **REP-004.** WHEN el usuario ejecuta `python -m ia5 reproduce`, THE SYSTEM SHALL, sin red, sin claves y sin `data/raw/`, regenerar reglas y features desde los perfiles, descripciones y anotaciones versionados, verificar que `features.csv` coincide con el versionado, recalcular las métricas con los modelos guardados y la partición congelada, regenerar figuras y tablas, comparar con `reports/metrics.json` (iguales los conteos; los valores reales con tolerancia configurable) e imprimir el resultado `OK` o la lista de diferencias, con código de salida distinto de cero si hay diferencias.
- **REP-017.** WHERE se usa la opción `--retrain`, THE SYSTEM SHALL repetir también la búsqueda con `GridSearchCV` y el cálculo del umbral, y comparar hiperparámetros y métricas con los versionados.
- **REP-012.** THE SYSTEM SHALL imprimir al final de `reproduce` las rutas de la matriz de confusión absoluta y normalizada (`reports/figures/fig02_matriz_absoluta.png`, `fig03_matriz_normalizada.png`) y de `reports/matriz_confusion.md`, y el README SHALL indicar el mismo paso.
- **REP-013.** THE SYSTEM SHALL documentar en `docs/prueba_clon_limpio.md` la fecha, el sistema operativo, la versión de Python y el resultado de seguir el README en un clon limpio con un entorno virtual nuevo.
- **REP-015.** WHEN el usuario ejecuta `python -m ia5 reproduce --check`, THE SYSTEM SHALL comprobar que existen `README.md`, `requirements.txt` fijado, `models/`, `reports/metrics.json`, las diez figuras, `reports/matriz_confusion.md`, `docs/declaracion_uso_ia.md`, `docs/trazabilidad.md`, `.env.example`, y que ni `.env` ni `data/raw/` están versionados, que ningún archivo de `reports/` contiene datos `fixture` y que `metrics.json` no es parcial. THE SYSTEM SHALL avisar además si `docs/declaracion_uso_ia.md` tiene entradas con la verificación o el aporte vacíos, si `docs/mapa_numeros_articulo.md` está vacío y si `docs/trazabilidad.md` conserva criterios «POR VERIFICAR». THE SYSTEM SHALL listar lo que falta sin inventarlo.

### Soporte de los entregables humanos

- **REP-005.** THE SYSTEM SHALL versionar `.env.example` con los nombres de las variables sin valores, excluir `.env`, y una prueba SHALL fallar si el repositorio contiene un patrón de clave de API o credencial en código, configuración o documentos.
- **REP-008.** THE SYSTEM SHALL generar `reports/tablas/` desde `reports/metrics.json` con todas las cifras que el artículo pueda citar, y `docs/mapa_numeros_articulo.md` SHALL asociar cada número, figura o tabla del artículo con su comando, su archivo y su clave, sin cifras sueltas.
- **REP-009.** THE SYSTEM SHALL mantener `docs/declaracion_uso_ia.md` con una entrada por cada uso de IA que produjo artefactos, y los campos de verificación por ejecución propia y de aporte del grupo SHALL llenarlos personas.
- **REP-010.** THE SYSTEM SHALL incluir `docs/guion_demo.md` con la lista de pasos de la demo en vivo (sin red ni claves), el orden de las tres vistas, las columnas del corpus a mostrar y el tiempo objetivo total de 5 minutos o menos, y SHALL recordar subtítulos.
- **REP-011.** THE SYSTEM SHALL NOT generar el texto del artículo ni la bibliografía. El grupo SHALL redactar el artículo (Springer LNCS, español, 6 a 8 páginas, con 10 o más referencias revisadas por pares con DOI o ISBN verificados por una persona y con el anexo de declaración de uso de IA).
- **REP-016.** THE SYSTEM SHALL mantener `docs/trazabilidad.md` con los criterios A1 a A8 y V1 a V6 de la rúbrica, su peso y su descripción exacta copiada de la rúbrica oficial por una persona, asociados a IDs de requisito y tareas.

## Riesgos y puntos POR VERIFICAR

| Punto | Tarea |
|---|---|
| Versiones de pandas, numpy, scipy, matplotlib, FastAPI y demás | T06-01 |
| Compatibilidad de Python 3.12 con AutoDDG en el commit fijado | T02-01, T06-13 |
| Diferencias numéricas entre plataformas en `reproduce`; la tolerancia se fija en T06-03 | T06-03, T06-04 |
| Licencia del código del grupo | T06-07 |
| Tamaño de `models/` y de `descriptions.jsonl` frente al límite del alojamiento | T06-19 |
| Criterios A1 a A8, V5 y V6 no descritos en el encargo | T06-18 |
| Plantilla Springer LNCS en español: obtenerla y verificar el límite de páginas | T06-15 |
