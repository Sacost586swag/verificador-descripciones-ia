# Spec 05: API e interfaz. Tareas

Depende de los specs 01 a 04 para datos reales. Las primeras tareas se pueden hacer con fixtures rotulados.

- [ ] **T05-01** Núcleo de predicción compartido (`prediccion.py`) y comando `predict`.
  - Cubre: INT-005, MAT-10 · Toca: `src/ia5/prediccion.py`, `src/ia5/cli.py`, `tests/test_prediccion.py` · Verifica: `python -m pytest tests/test_prediccion.py -q`
- [ ] **T05-02** Aplicación FastAPI: `salud`, CORS local, manejo central de errores, ligado a `127.0.0.1`.
  - Cubre: INT-001, INT-014 · Toca: `src/ia5/api/app.py`, `src/ia5/api/__main__.py`, `tests/api/test_seguridad.py` · Verifica: `python -m pytest tests/api/test_seguridad.py -q`
- [ ] **T05-03** `POST /api/perfil`, `GET /api/corpus` y `GET /api/perfiles/{id}/columnas` con almacén en memoria y TTL. Fijar `tamano_max_mb` y `ttl_perfil_min`.
  - Cubre: INT-002, INT-003, INT-014 · Toca: `src/ia5/api/rutas/perfil.py`, `src/ia5/api/rutas/corpus.py`, `src/ia5/api/almacen.py`, `tests/api/test_perfil.py` · Verifica: `python -m pytest tests/api/test_perfil.py -q`
- [ ] **T05-04** `POST /api/verificar` con esquema de respuesta, fragmentos y advertencias (unidad no evaluable en CSV subidos).
  - Cubre: INT-005 · Toca: `src/ia5/api/rutas/verificar.py`, `src/ia5/api/esquemas.py`, `tests/api/test_verificar.py` · Verifica: `python -m pytest tests/api/test_verificar.py -q`
- [ ] **T05-05** `GET /api/descripciones` y `POST /api/descripciones/generar` con 503 sin claves.
  - Cubre: INT-004, INT-006 · Toca: `src/ia5/api/rutas/descripciones.py`, `tests/api/test_descripciones.py` · Verifica: `python -m pytest tests/api/test_descripciones.py -q`
- [ ] **T05-06** `GET /api/metricas` con 404 informativo y `datos_origen`.
  - Cubre: INT-007, INT-012 · Toca: `src/ia5/api/rutas/metricas.py`, `tests/api/test_metricas.py` · Verifica: `python -m pytest tests/api/test_metricas.py -q`
- [ ] **T05-07** `GET /api/anotacion/siguiente` y `POST /api/anotacion` con respuesta ciega y escritura atómica.
  - Cubre: INT-008, VER-012, VER-017 · Toca: `src/ia5/api/rutas/anotacion.py`, `tests/api/test_anotacion.py` · Verifica: `python -m pytest tests/api/test_anotacion.py -q`
- [ ] **T05-08** Revisión del conjunto de pruebas de la API: todo corre sin red ni claves.
  - Cubre: INT-015 · Toca: `tests/api/` · Verifica: `python -m pytest tests/api -q`
- [ ] **T05-09** Andamiaje web: Vite, React, TypeScript estricto, Tailwind, herramienta de pruebas (Vitest y Testing Library, POR CONFIRMAR) y proxy a la API.
  - Cubre: INT-009, INT-018, MAT-10 · Toca: `web/package.json`, `web/vite.config.ts`, `web/tailwind.config.js`, `web/tsconfig.json`, `web/src/main.tsx` · Verifica: `npm --prefix web run build`
- [ ] **T05-10** Cliente API tipado, tipos de respuesta y manejo de errores en español.
  - Cubre: INT-013 · Toca: `web/src/api/cliente.ts`, `web/src/tipos/` · Verifica: `npm --prefix web run typecheck`
- [ ] **T05-11** Vista Verificar con `SelectorTabla`, `FragmentoResaltado` y tabla de features.
  - Cubre: INT-009, INT-016 · Toca: `web/src/vistas/Verificar.tsx`, `web/src/componentes/` , `web/tests/FragmentoResaltado.test.tsx` · Verifica: `npm --prefix web test -- FragmentoResaltado`
- [ ] **T05-12** Vista Resultados con `MatrizConfusion` (absoluta y normalizada, ejes rotulados), `TablaMetricas` y tasas.
  - Cubre: INT-010, INT-016, MAT-09 · Toca: `web/src/vistas/Resultados.tsx`, `web/src/componentes/MatrizConfusion.tsx`, `web/tests/MatrizConfusion.test.tsx`, `web/tests/Resultados.test.tsx` · Verifica: `npm --prefix web test -- MatrizConfusion Resultados`
- [ ] **T05-13** Vista Anotar con formulario, etiqueta derivada y progreso.
  - Cubre: INT-011, INT-016 · Toca: `web/src/vistas/Anotar.tsx`, `web/src/componentes/FormularioAnotacion.tsx`, `web/tests/Anotar.test.tsx` · Verifica: `npm --prefix web test -- Anotar`
- [ ] **T05-14** Banner «EJEMPLO DE PRUEBA» y bloqueo de datos `fixture` en Resultados.
  - Cubre: INT-012 · Toca: `web/src/componentes/BannerEjemplo.tsx`, `web/tests/Resultados.test.tsx` · Verifica: `npm --prefix web test -- Resultados`
- [ ] **T05-15** Pruebas web restantes y script `npm test`.
  - Cubre: INT-015 · Toca: `web/tests/`, `web/package.json` · Verifica: `npm --prefix web test`
- [ ] **T05-16** Servir `web/dist` desde FastAPI y comando de arranque único (`python -m ia5.api`).
  - Cubre: INT-018 · Toca: `src/ia5/api/app.py`, `README.md` · Verifica: `npm --prefix web run build`, luego `python -m ia5.api` y abrir `http://127.0.0.1:8000`
- [ ] **T05-17** Medir el tiempo de `/api/verificar` en una columna del corpus y registrar el resultado en `docs/medidas_interfaz.md`.
  - Cubre: INT-017 · Toca: `docs/medidas_interfaz.md` · Verifica: ejecutar tres veces la petición de verificación y anotar los tiempos medidos
- [ ] **T05-18** [HUMANO] Ensayar la demo sin claves y sin red con descripciones reales ya guardadas: subir un CSV, verificar una columna del corpus, ver Resultados y anotar un ítem. Reportar fallos.
  - Cubre: INT-006, INT-009, INT-010, MAT-16 · Toca: `docs/guion_demo.md` · Verifica: ejecución manual con la red desactivada
