---
inclusion: fileMatch
fileMatchPattern: "web/**"
---

# Reglas del frontend

## Stack

React, Vite, TypeScript (modo estricto) y Tailwind. Sin librerías de estado global ni de componentes pesadas salvo necesidad justificada por un requisito (ver `alcance.md`). Textos de interfaz en español.

## Tres vistas

1. **Verificar**: subir CSV o elegir tabla del corpus, listar columnas, ingresar una descripción, elegir una guardada o generar una nueva, y verificar. Muestra etiqueta, probabilidad, umbral, reglas activadas con el fragmento resaltado en la descripción, y los features.
2. **Resultados**: matriz absoluta y normalizada, métricas por clase y macro con intervalos, líneas base, tasas por modelo y por tipo. Todo viene de `GET /api/metricas`.
3. **Anotar**: siguiente ítem, formulario con los cinco tipos, fragmento, etiqueta, dudas y guardar.

## Reglas

- La demo funciona con descripciones ya guardadas aunque no haya claves ni red. Si `generar` no está disponible, se explica el motivo y se ofrece elegir una guardada.
- Nunca se inventan ni se rellenan números. Si `metrics.json` no existe, la vista Resultados muestra un estado vacío con la causa. No muestra valores de relleno.
- Si el servidor indica `datos_origen: fixture`, se muestra un aviso permanente «EJEMPLO DE PRUEBA» y no se usa en Resultados.
- La matriz de confusión muestra eje vertical «Etiqueta real (anotación manual)», eje horizontal «Etiqueta predicha», los valores numéricos dentro de cada celda y el orden de clases `sin_error`, `con_error`. El color no es el único canal de información.
- La vista Anotar no recibe ni muestra el modelo generador ni el veredicto de las reglas. Un tipo del contrato de la API que los incluya es un defecto.
- El anotador se identifica con un campo de texto. No hay login.
- Los errores de la API (503 sin claves, 404 sin métricas, 422 por datos inválidos) se muestran con el mensaje del servidor, en español.
- Formularios con `label` asociada, foco visible, contraste suficiente y navegación con teclado.
- El archivo subido no se guarda en el navegador. El cliente no almacena claves.
- Los tipos TypeScript reflejan los esquemas de `docs` y del spec 05. Un cambio en la API exige actualizar los tipos y las pruebas.

## Estructura

`web/src/{vistas,componentes,api,tipos}`. Componentes obligatorios: `MatrizConfusion`, `FragmentoResaltado`, `TablaMetricas`, `BannerEjemplo`, `EstadoVacio`.

## Pruebas

Pruebas de componentes para `MatrizConfusion` (ejes, valores absolutos y normalizados), `FragmentoResaltado` (offsets) y la vista Resultados con respuesta vacía.
