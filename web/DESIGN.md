---
name: Verificador de descripciones IA5
description: Herramienta de investigación para comprobar descripciones de columnas contra el perfil de verdad, con aspecto de cuaderno de revisión.
colors:
  fondo: "#F5F2EA"
  superficie: "#FFFEFB"
  hundido: "#ECE8DC"
  texto: "#1C2024"
  texto-suave: "#4A505A"
  acento: "#14566A"
  acento-texto: "#FFFFFF"
  acento-suave: "#DCEBEE"
  borde: "#7D7766"
  linea: "#DAD5C6"
  con-error: "#A52F1C"
  con-error-fondo: "#F8E3DD"
  sin-error: "#2F6420"
  sin-error-fondo: "#E3EEDB"
  foco: "#1D4ED8"
  marca: "#F9DE8F"
  aviso: "#7A4B00"
  aviso-fondo: "#FBEFD0"
  matriz-0: "#FFFEFB"
  matriz-1: "#D5E6EA"
  matriz-2: "#A3C8D1"
  matriz-3: "#6BA2B0"
typography:
  titulo:
    fontFamily: "Iowan Old Style, Palatino Linotype, Georgia, serif"
    fontSize: "2.25rem"
    fontWeight: 600
    lineHeight: 1.15
    letterSpacing: "-0.01em"
  seccion:
    fontFamily: "Iowan Old Style, Palatino Linotype, Georgia, serif"
    fontSize: "1.5rem"
    fontWeight: 600
    lineHeight: 1.25
  subseccion:
    fontFamily: "Iowan Old Style, Palatino Linotype, Georgia, serif"
    fontSize: "1.25rem"
    fontWeight: 600
    lineHeight: 1.3
  cuerpo:
    fontFamily: "Segoe UI Variable Text, Segoe UI, system-ui, sans-serif"
    fontSize: "1.0625rem"
    fontWeight: 400
    lineHeight: 1.6
  etiqueta:
    fontFamily: "Segoe UI Variable Text, Segoe UI, system-ui, sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 600
    lineHeight: 1.4
  dato:
    fontFamily: "Cascadia Mono, Consolas, ui-monospace, monospace"
    fontSize: "0.9375rem"
    fontWeight: 400
    lineHeight: 1.5
rounded:
  sm: "4px"
  md: "8px"
  lg: "12px"
spacing:
  1: "4px"
  2: "8px"
  3: "12px"
  4: "16px"
  6: "24px"
  8: "32px"
  12: "48px"
  16: "64px"
components:
  boton-primario:
    backgroundColor: "{colors.acento}"
    textColor: "{colors.acento-texto}"
    rounded: "{rounded.md}"
    padding: "10px 20px"
    height: "44px"
  panel:
    backgroundColor: "{colors.superficie}"
    textColor: "{colors.texto}"
    rounded: "{rounded.lg}"
    padding: "24px"
  veredicto-con-error:
    backgroundColor: "{colors.con-error-fondo}"
    textColor: "{colors.con-error}"
    rounded: "{rounded.md}"
  veredicto-sin-error:
    backgroundColor: "{colors.sin-error-fondo}"
    textColor: "{colors.sin-error}"
    rounded: "{rounded.md}"
---

# Sistema de diseño: Verificador de descripciones IA5

Modo de Impeccable: **Operate** (el visitante completa una tarea: verificar, leer resultados, anotar). La expresión cede ante la legibilidad y la marca vive en detalles precisos.

## Overview

**Estrella del norte: «El cuaderno de revisión».** Papel cálido, tinta oscura, un solo color de herramienta (azul petróleo) y dos colores que solo significan veredicto (ladrillo para `con_error`, verde oliva para `sin_error`). Se lee como el cuaderno de un revisor: titulares serif, datos en monoespaciada con cifras tabulares, bordes finos y mucho aire entre bloques. Sin sombras, sin degradados, sin cristal.

Escena de uso: un docente o el grupo mirando la pantalla de un portátil o un proyector, a 1080p, a menudo grabada en video. Por eso el cuerpo mide 17 px, el contraste es alto y el fondo es claro (papel, no negro de «herramienta técnica»).

Referencia de calidad: el nivel de acabado de mindcorpus.org (tipografía cuidada, jerarquía clara, estados completos). No se copia ningún color, forma ni texto de ese sitio. Paleta, tipografía y composición son propias.

Se rechaza explícitamente: tarjetas iguales con icono y texto como estructura, números gigantes de «métrica estrella», degradados en texto, barra de color en un lado de una caja redondeada, glass decorativo, emojis como iconos.

Reglas de `design-taste-frontend` que sí aplican: coherencia de un solo sistema (un estilo de botón, un radio, un estilo de enlace), bordes izquierdo y derecho iguales, estados reales (carga, vacío, error), copy propio del producto, comprobación en navegador. Sus reglas de sitios de marketing (una sección por pantalla, fotografías reales, escenas WebGL) **no aplican**: esto es una herramienta de trabajo y no lleva fotografías ni efectos.

## Colors

Paleta de neutros cálidos con un acento frío. Solo el acento y los dos colores de veredicto llevan significado.

### Neutros
- **Papel** `fondo` (#F5F2EA): fondo de página.
- **Hoja** `superficie` (#FFFEFB): paneles, tablas y campos.
- **Hundido** `hundido` (#ECE8DC): zonas secundarias, cabeceras de tabla, pistas de barra.
- **Tinta** `texto` (#1C2024): texto principal.
- **Tinta suave** `texto-suave` (#4A505A): texto secundario. Nunca se usan grises más claros para texto.
- **Borde de control** `borde` (#7D7766): borde de campos, casillas y matriz (≥ 3:1).
- **Línea** `linea` (#DAD5C6): separadores decorativos entre filas. No porta información, por eso no entra en la tabla de contraste.

### Acento
- **Petróleo** `acento` (#14566A): botones primarios, enlaces, pestaña activa, barras de datos. Aparece en menos de 10 % de cada pantalla.
- `acento-suave` (#DCEBEE): fondo de la pestaña activa y de selecciones.

### Veredicto
- **Ladrillo** `con-error` (#A52F1C) sobre `con-error-fondo` (#F8E3DD).
- **Oliva** `sin-error` (#2F6420) sobre `sin-error-fondo` (#E3EEDB).
- El color nunca es el único canal: el veredicto siempre lleva texto («con error», «sin error») y un símbolo (✕ dibujado en SVG o ✓ dibujado en SVG, no glifo Unicode).

### Otros
- **Foco** `foco` (#1D4ED8): anillo de foco de 3 px con 2 px de separación. Es un color funcional, distinto de acento y veredictos para no confundirse con ellos.
- **Marca** `marca` (#F9DE8F): resaltado de fragmentos en `FragmentoResaltado`, siempre con subrayado además del color.
- **Aviso** `aviso` (#7A4B00) sobre `aviso-fondo` (#FBEFD0): advertencias y banner «EJEMPLO DE PRUEBA».
- **Escala de matriz** `matriz-0` a `matriz-3`: intensidad de celda por valor normalizado (0 a 0,25; 0,25 a 0,5; 0,5 a 0,75; 0,75 a 1). Canal secundario: el número siempre está escrito en la celda.

### Pares de contraste medidos

Razón WCAG 2.x calculada con la fórmula de luminancia relativa. La prueba `web/tests/contraste.test.ts` lee esta tabla, recalcula cada razón y exige el mínimo (4,5 texto, 3 bordes y foco). También comprueba que cada color de la cabecera coincide con `web/src/index.css`.

| Primer plano | Fondo | Uso | Mínimo | Medido |
|---|---|---|---|---|
| texto | fondo | texto principal sobre papel | 4.5 | 14.65 |
| texto | superficie | texto en paneles | 4.5 | 16.25 |
| texto-suave | fondo | texto secundario sobre papel | 4.5 | 7.26 |
| texto-suave | superficie | texto secundario en paneles | 4.5 | 8.05 |
| texto-suave | hundido | texto secundario en zonas hundidas | 4.5 | 6.63 |
| acento | fondo | enlaces sobre papel | 4.5 | 7.31 |
| acento | superficie | enlaces en paneles | 4.5 | 8.11 |
| acento-texto | acento | texto del botón primario | 4.5 | 8.17 |
| acento | acento-suave | pestaña activa | 4.5 | 6.68 |
| texto | acento-suave | texto sobre selección | 4.5 | 13.39 |
| con-error | superficie | texto de error en paneles | 4.5 | 6.89 |
| con-error | con-error-fondo | veredicto con error | 4.5 | 5.63 |
| sin-error | superficie | texto sin error en paneles | 4.5 | 7.02 |
| sin-error | sin-error-fondo | veredicto sin error | 4.5 | 5.91 |
| texto | marca | fragmento resaltado | 4.5 | 12.39 |
| aviso | aviso-fondo | advertencia y banner de ejemplo | 4.5 | 6.48 |
| texto | matriz-0 | celda de matriz, nivel 0 | 4.5 | 16.25 |
| texto | matriz-1 | celda de matriz, nivel 1 | 4.5 | 12.75 |
| texto | matriz-2 | celda de matriz, nivel 2 | 4.5 | 9.16 |
| texto | matriz-3 | celda de matriz, nivel 3 | 4.5 | 5.79 |
| borde | fondo | borde de control sobre papel | 3 | 3.99 |
| borde | superficie | borde de control en paneles | 3 | 4.43 |
| foco | fondo | anillo de foco sobre papel | 3 | 5.99 |
| foco | superficie | anillo de foco en paneles | 3 | 6.64 |

El anillo de foco sobre un botón `acento` no se solapa con el relleno: se dibuja con 2 px de separación sobre el fondo de la página, por eso no hay par `foco` / `acento`.

## Typography

Pila de sistema: no se descargan fuentes (la demo funciona sin red y sin dependencias nuevas). Si el grupo decide autoalojar una fuente, es una dependencia nueva y requiere su aprobación.

- **Titulares:** `Iowan Old Style, Palatino Linotype, Georgia, serif`.
- **Cuerpo y controles:** `Segoe UI Variable Text, Segoe UI, system-ui, sans-serif`.
- **Datos:** `Cascadia Mono, Consolas, ui-monospace, monospace`, solo para fragmentos de descripción, nombres de columna, comandos y cifras. Todas las cifras llevan `font-variant-numeric: tabular-nums`.

### Escala (legible en grabación 1080p)
- **Título** (600, 2.25rem, 1.15): un `h1` por vista.
- **Sección** (600, 1.5rem, 1.25): `h2`.
- **Subsección** (600, 1.25rem, 1.3): `h3`.
- **Cuerpo** (400, 1.0625rem = 17 px, 1.6): medida máxima 70 ch.
- **Etiqueta** (600, 0.9375rem = 15 px, 1.4): etiquetas de campo y cabeceras de tabla. Es el tamaño mínimo; ningún texto lleva menos de 15 px.
- **Dato** (400, 0.9375rem, 1.5).
- Sin interletraje negativo por debajo de -0,02 em. Titulares con `text-wrap: balance`.

### Regla de la cifra
Los números de resultados se escriben con el separador decimal español (coma) y con cifras tabulares para que las columnas se alineen. Un valor `null` se escribe «indefinida» o «—», nunca «0».

## Layout

- Contenedor de 72 rem (1152 px) como máximo, centrado, con márgenes iguales a izquierda y derecha; a 375 px, 16 px de margen.
- Barra superior con el nombre del producto y las tres vistas como pestañas (enlaces con `aria-current="page"`). Sin barra lateral: son tres vistas.
- Verificar: dos columnas desde `lg` (entrada a la izquierda, resultado a la derecha); una columna debajo de `lg`.
- Resultados: matriz absoluta y normalizada lado a lado desde `lg`; debajo, un conmutador.
- Escala de espaciado de 4 px (valores en la cabecera). Más aire sobre un encabezado que debajo. Entre bloques de una vista: 32 px; dentro de un panel: 16 a 24 px.
- Objetivos táctiles de al menos 44 px de alto.
- Contenido sin desbordar a 375, 768, 1024 y 1440 px. La tabla ancha se desplaza dentro de su propio contenedor con `tabindex="0"` y nombre accesible.

## Elevation & Depth

Plano. La profundidad se transmite con borde fino (`linea` para separar, `borde` para controles) y con el cambio de fondo `fondo` → `superficie` → `hundido`. No hay sombras. Un solo mecanismo de elevación: el borde.

## Shapes

Radios 4 / 8 / 12 px (`sm` para chips y casillas, `md` para controles, `lg` para paneles). Sin píldoras salvo etiquetas pequeñas. Sin cajas con una barra de color en un solo lado: se usa borde completo o fondo tintado con icono al inicio.

## Components

- **Botón primario:** fondo `acento`, texto `acento-texto`, 44 px de alto, radio `md`. Hover un tono más oscuro (instantáneo, ≤ 120 ms). Cargando: el texto cambia («Verificando…») y el botón queda deshabilitado con `aria-busy`. Deshabilitado: fondo `hundido`, texto `texto-suave`, y siempre un motivo escrito visible, asociado con `aria-describedby`.
- **Botón secundario:** borde `borde`, fondo `superficie`.
- **Campo:** `label` visible asociada, borde `borde` 1 px, radio `md`, alto mínimo 44 px. Error: texto `con-error` bajo el campo con icono, `aria-invalid` y `aria-describedby`.
- **Panel:** fondo `superficie`, borde `linea`, radio `lg`, relleno 24 px. Nunca un panel dentro de otro.
- **Veredicto:** bloque `con-error` o `sin-error` con símbolo SVG, etiqueta de texto, y probabilidad con cifras tabulares. «no aplica (reglas)» cuando no hay probabilidad.
- **Fragmento resaltado:** `<mark>` con fondo `marca`, subrayado grueso y texto accesible con el tipo de error.
- **Matriz de confusión:** `<table>` con `<caption>`, eje vertical «Etiqueta real (anotación manual)», eje horizontal «Etiqueta predicha», clases en el orden `sin_error`, `con_error`, número en cada celda y fondo `matriz-0..3` como canal secundario.
- **Barras de tasa:** SVG a mano, barra `acento` sobre pista `hundido`, valor escrito junto a la barra; intervalo como segmento con tope.
- **Banner de ejemplo:** `aviso` sobre `aviso-fondo`, fijo en la parte superior, `role="status"`, visible desde 375 px.

### Estados por vista

| Vista | Carga | Vacío | Error |
|---|---|---|---|
| Verificar | Botón en estado «Verificando…» y el panel de resultado con un esqueleto de texto (sin animación continua) | Panel de resultado con instrucción: «Elija una tabla y una columna, escriba una descripción y pulse Verificar» | `MensajeError` con `role="alert"` y el texto del servidor; la descripción escrita se conserva |
| Resultados | Esqueleto de matriz y tabla | `EstadoVacio` con la causa y el comando `python -m ia5 evaluate`; ninguna cifra | `MensajeError` con el texto del servidor |
| Anotar | Esqueleto de la tarjeta del ítem | Estado final «No quedan ítems por anotar» con el progreso; o, sin hoja, el comando `python -m ia5 annotation-sheet` | `MensajeError`; 422 nombra el campo en conflicto y conserva lo marcado |

### Foco y orden de tabulación
- Foco visible siempre: `outline: 3px solid foco; outline-offset: 2px`. Nunca `outline: none` sin sustituto.
- Primer Tab: enlace «Saltar al contenido». Después: pestañas de vista, y los controles de la vista en orden de lectura (fuente, columna, descripción, verificador, acción, resultado).
- Las pestañas son enlaces; se recorren con Tab y se activan con Enter.
- Orden del DOM igual al orden visual. Sin `tabindex` positivo.

## Movimiento

Solo dos movimientos, porque solo ellos explican algo:

1. **Aparición del veredicto:** opacidad de 0 a 1 y desplazamiento vertical de 8 px a 0, 220 ms, curva exponencial de salida (`cubic-bezier(0.16, 1, 0.3, 1)`). Dice «esto es lo nuevo».
2. **Resaltado del fragmento:** el fondo de `<mark>` crece de izquierda a derecha, 180 ms. Dice «aquí está el problema».

Fuera de eso, solo cambios de color de estado (hover, foco, pulsado) de 120 ms como máximo. Se anima únicamente `opacity`, `transform` y `background-size`. Con `prefers-reduced-motion: reduce` todo se muestra en su estado final y sin transición. Sin librerías de animación (GSAP, Framer Motion): transiciones CSS.

## Do's and Don'ts

**Hacer**
- Escribir siempre el número en la celda y en la barra; el color es un canal secundario.
- Mostrar el motivo cuando algo está deshabilitado.
- Usar el mensaje del servidor, en español, para los errores.
- Rotular los datos de prueba con «EJEMPLO DE PRUEBA».

**No hacer**
- Hex directo en componentes: todo color sale de un token (`bg-fondo`, `text-texto`, etc.).
- Mostrar cifras de relleno o inventadas; sin datos, un estado vacío con la causa.
- Mostrar el modelo generador o el veredicto de las reglas en la vista Anotar.
- Usar color como único canal de información.
- Gradientes, sombras, cristal, emojis como iconos, kickers sobre los títulos.

## Herramientas de diseño consultadas

- `ui-ux-pro-max` (búsqueda `--design-system`, `--domain ux`, `--domain chart`, `--domain gsap`): de ahí salen el patrón «app shell» de herramienta interna, la regla de no depender del color en mapas de calor (número en la celda y tabla de respaldo), el desplazamiento de 8 a 16 px en revelados y la obligación de respetar `prefers-reduced-motion`. Su paleta azul con naranja se descartó por genérica.
- `impeccable` (modo Operate, `context`, `craft-floor.md`, formato DESIGN.md): estructura de este archivo y suelo de calidad (contraste, estados, foco, superficies del navegador temadas: selección de texto y color de acento del navegador).
- `design-taste-frontend`: solo reglas anti-plantilla y la comprobación en navegador; las reglas de marketing no aplican.
- No existe una skill GSAP independiente ni hay un MCP ReactBits conectado: no se sustituyen por otra fuente. Cualquier librería de animación requiere aprobación del usuario.
