---
inclusion: fileMatch
fileMatchPattern: "configs/**"
---

# Reglas de datos y configuración

## Fuentes

- Principal: Datos Abiertos del SRI, https://www.sri.gob.ec/datasets (CSV con diccionarios XLSX).
- Dataset insignia: Vehículos Nuevos, `https://descargas.sri.gob.ec/download/datosAbiertos/SRI_Vehiculos_Nuevos_AAAA.csv` (2017 a 2026). Archivo principal: 2025.
- Otras familias de la misma página: recaudación, ventas y compras, IAENP, presión fiscal, contribuyentes activos, inscripciones, cierres, emisores de comprobantes electrónicos, comprobantes electrónicos, facturación física, autorizados de oficio, agregadores de pago, mercados en línea. URLs y esquemas: POR VERIFICAR (tarea T01-03).
- Complemento: SERCOP en formato OCDS, https://data.open-contracting.org/en/publication/110 (CSV por año). Licencia y estructura: POR VERIFICAR (tarea T01-04).

## Familias

- Una familia es un esquema. Varios años de un dataset, o archivos con cabeceras casi iguales, son UNA familia.
- Cada familia tiene `familia_id` único y UN archivo principal. Los demás años solo sirven para el diagnóstico de esquema.
- Meta: 15 o más familias y 150 o más columnas. Las otras familias y SERCOP suman 15 con Vehículos Nuevos y no dejan margen. Si algo falla, se reporta lo alcanzado y se buscan otras fuentes de datos abiertos del Ecuador.

## Exclusiones

- Excluir el catastro RUC por provincia y el listado de empresas fantasmas (`excluida: true`).
- En cualquier otro archivo, eliminar columnas con RUC, cédula, nombres o razón social antes de enviar muestras a un modelo externo y antes de perfilar. Se aplica por lista (`columnas_excluidas`), por patrón de nombre y por patrón de contenido. Ante la duda, se excluye.
- Una columna solo se readmite con `columnas_permitidas` y un `motivo` escrito por una persona.

## Hipótesis a comprobar (no son hechos)

Entre años cambian cabeceras (AVALÚO/AVALUO, PAÍS/PAIS), codificación, formato de fecha y cantón como código o nombre. En 2025 se pierde la Ñ. El archivo 2026 tendría 241.363 filas, codificación latin-1 y 31,6 % de nulos en COLOR 2. Estado de cada una: `confirmada`, `refutada` o `no_concluyente`, según `normalize --diagnostico`.

## Normalización (antes de perfilar)

- Fechas a ISO 8601 con el formato declarado por columna. Nunca autodetectar entre DD/MM y MM/DD.
- Decimales con coma a punto, con separador de miles declarado.
- Alias de cabecera declarados en `alias_columnas`. El nombre original se conserva.

## Unidades

Las unidades (USD, cilindrada y otras) se confirman en el diccionario oficial y se anotan en `configs/units.yaml` con archivo, hoja y celda o fila. No se suponen. Estado `confirmada`, `no_documentada` o `POR VERIFICAR`. Con estado distinto de `confirmada` la regla UNIDADES no se evalúa para esa columna.

## Licencias

Cada familia lleva `licencia`, `licencia_url` y `fecha_verificacion`. Una familia con licencia vacía o `POR VERIFICAR` no entra al corpus.

## Modelos y prompts

- `models.yaml`: tres generadores (Claude vía `ClaudeCodeClient`, un modelo vía OpenRouter y uno pequeño local vía Ollama). Los identificadores viven aquí, nunca en el código. Los dos identificadores sin definir son POR DECIDIR (tarea T02-08).
- `prompts_es.yaml`: los cinco segmentos y el mensaje de sistema en español. Una vez congelada la condición (con o sin perfil), no se cambian sin registrar el motivo.
- `split.yaml`: se genera con `python -m ia5 split`. Cuando tiene `congelado: true` nadie lo edita a mano.

## Secretos

Ninguna clave, token ni URL con credenciales en `configs/`. Las claves van en `.env`.
