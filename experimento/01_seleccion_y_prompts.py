"""Paso 2a: selecciona columnas reales del corpus SRI/SERCOP y arma el lote de generacion (condicion sin_perfil).
Semilla 42. Salida: experimento/salidas/lote_generacion.json"""
import csv, json, random
from pathlib import Path

SEMILLA = 42
FAMILIAS = {  # familia -> archivo principal
    "vehiculos_nuevos": "vehiculos_nuevos_2025", "recaudacion": "recaudacion_2025", "ventas_compras": "ventas_compras_2025",
    "contribuyentes_activos": "contribuyentes_activos_2024", "presion_fiscal": "presion_fiscal", "iaenp_mensual": "iaenp_mensual",
    "cierres": "cierres_2024", "facturacion_fisica": "facturacion_fisica_2025", "comprobantes_cel": "comprobantes_cel_2025",
    "emisores_cel": "emisores_cel_2024", "mercados_en_linea": "mercados_en_linea", "sercop_awards": "sercop_awards_2025",
    "sercop_contracts": "sercop_contracts_2025", "sercop_tender_lots": "sercop_tender_lots_2025",
}
PRIORIDAD = ["fecha", "numerico_continuo", "numerico_discreto", "categorico", "booleano", "texto_libre"]
MAX_POR_FAMILIA = 6
N_FILAS_MUESTRA = 12

rng = random.Random(SEMILLA)
lote = []
for fam, arch in FAMILIAS.items():
    perfil = json.loads(Path(f"data/profiles/{fam}/{arch}.json").read_text(encoding="utf-8"))
    cols = list(perfil["columnas"])
    rng.shuffle(cols)
    cols.sort(key=lambda c: PRIORIDAD.index(c["tipo_logico"]))
    # una por tipo primero, luego el resto
    elegidas, vistos = [], set()
    for c in cols:
        if c["tipo_logico"] not in vistos:
            elegidas.append(c); vistos.add(c["tipo_logico"])
    for c in cols:
        if c not in elegidas: elegidas.append(c)
    elegidas = elegidas[:MAX_POR_FAMILIA]
    with open(f"data/samples/{fam}/{arch}_muestra.csv", encoding="utf-8") as f:
        filas = list(csv.reader(f))
    cab, cuerpo = filas[0], filas[1:1 + N_FILAS_MUESTRA]
    claves_perfil = {c["clave"] for c in perfil["columnas"]}
    idx = [i for i, h in enumerate(cab) if h in claves_perfil]
    muestra = "\n".join(",".join(r[i] for i in idx) for r in [cab] + cuerpo)
    for c in elegidas:
        lote.append({"id": f"{fam}:{c['clave']}", "familia_id": fam, "archivo_id": arch, "columna": c["clave"],
                     "tipo_logico": c["tipo_logico"], "muestra_csv": muestra})
Path("experimento/salidas").mkdir(parents=True, exist_ok=True)
Path("experimento/salidas/lote_generacion.json").write_text(json.dumps(lote, ensure_ascii=False, indent=1), encoding="utf-8")
from collections import Counter
print(len(lote), Counter(x["tipo_logico"] for x in lote))
# version compacta para los generadores: una tabla por familia
porfam = {}
for x in lote:
    porfam.setdefault(x["familia_id"], {"muestra_csv": x["muestra_csv"], "columnas": []})["columnas"].append(x["columna"])
Path("experimento/salidas/entrada_generadores.json").write_text(json.dumps(porfam, ensure_ascii=False, indent=1), encoding="utf-8")
print(len(json.dumps(porfam, ensure_ascii=False)))
