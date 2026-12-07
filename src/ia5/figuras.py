"""Las diez figuras de `reports/figures/` (spec 04, ENT-020). Todas salen de `reports/metrics.json`.

Una métrica indefinida se dibuja como «n/d», nunca como cero. Backend `Agg` (sin ventanas).
"""
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from ia5.catalogo import TIPOS_ERROR  # noqa: E402

FIGURAS = (
    "fig01_balance_clases.png", "fig02_matriz_absoluta.png", "fig03_matriz_normalizada.png", "fig04_matrices_lineas_base.png",
    "fig05_f1_comparacion_ic.png", "fig06_tasa_error_modelo.png", "fig07_tasa_error_tipo_modelo.png",
    "fig08_importancia_permutacion.png", "fig09_busqueda_cv.png", "fig10_aumento_sintetico.png",
)
ETIQUETAS = ("sin_error", "con_error")
EJE_X, EJE_Y = "Etiqueta predicha", "Etiqueta real (anotación manual)"
COLORES = {"sin_error": "#4C78A8", "con_error": "#E45756"}
FUENTE = "Fuente: reports/metrics.json"


def _cierre(fig, titulo: str):
    fig.suptitle(titulo, fontsize=12, fontweight="bold")
    fig.text(0.995, 0.005, FUENTE, ha="right", va="bottom", fontsize=7, color="#555555")
    fig.tight_layout(rect=(0, 0.02, 1, 0.96))
    return fig


def _dibujar_matriz(ax, matriz: dict, titulo: str, modo: str) -> None:
    valores = matriz["absoluta"] if modo == "absoluta" else matriz["normalizada"]
    datos = np.array([[np.nan if v is None else v for v in fila] for fila in valores], dtype=float)
    ax.imshow(np.nan_to_num(datos, nan=0.0), cmap="Blues", vmin=0, vmax=(None if modo == "absoluta" else 1))
    for i in range(2):
        for j in range(2):
            v = valores[i][j]
            texto = "n/d" if v is None else (str(int(v)) if modo == "absoluta" else f"{v:.2f}")
            fuerte = not np.isnan(datos[i, j]) and datos[i, j] > (np.nanmax(datos) / 2 if modo == "absoluta" else 0.5)
            ax.text(j, i, texto, ha="center", va="center", fontsize=14, color="white" if fuerte else "black")
    ax.set_xticks([0, 1], labels=list(matriz["etiquetas"]))
    ax.set_yticks([0, 1], labels=list(matriz["etiquetas"]))
    ax.set_xlabel(EJE_X)
    ax.set_ylabel(EJE_Y)
    ax.set_title(f"{titulo} ({'valores absolutos' if modo == 'absoluta' else 'normalizada por fila'})", fontsize=10)


def figura_matriz(matriz: dict, titulo: str, modo: str):
    fig, ax = plt.subplots(figsize=(5.2, 4.8))
    _dibujar_matriz(ax, matriz, titulo, modo)
    return _cierre(fig, "Matriz de confusión sobre el test retenido")


def _barras_apiladas(ax, datos: dict, titulo: str) -> None:
    nombres = list(datos)
    sin = [datos[n]["sin_error"] for n in nombres]
    con = [datos[n]["con_error"] for n in nombres]
    y = np.arange(len(nombres))
    ax.barh(y, sin, color=COLORES["sin_error"], label="sin_error")
    ax.barh(y, con, left=sin, color=COLORES["con_error"], label="con_error")
    ax.set_yticks(y, labels=nombres, fontsize=7)
    ax.set_xlabel("Descripciones anotadas")
    ax.set_title(titulo, fontsize=10)
    ax.legend(fontsize=8)


def fig01(m: dict):
    fig, (a, b) = plt.subplots(1, 2, figsize=(12, max(4, 0.25 * len(m["datos"]["por_familia"]) + 1.5)), gridspec_kw={"width_ratios": [2, 1]})
    _barras_apiladas(a, m["datos"]["por_familia"], "Por familia")
    _barras_apiladas(b, m["datos"]["por_modelo"], "Por modelo generador")
    return _cierre(fig, "Balance de clases (anotación manual)")


def _barra_ic(ax, x, valor, ic, color, ancho=0.35):
    if valor is None:
        ax.text(x, 0.02, "n/d", ha="center", fontsize=8)
        return
    ax.bar(x, valor, ancho, color=color, yerr=None if not ic else [[max(valor - ic[0], 0)], [max(ic[1] - valor, 0)]], capsize=3)


def fig05(m: dict):
    fig, ax = plt.subplots(figsize=(max(7, 1.6 * len(m["test"])), 4.8))
    for k, nombre in enumerate(m["test"]):
        r = m["test"][nombre]
        ic = r.get("ic95", {})
        _barra_ic(ax, k - 0.2, r["por_clase"]["con_error"]["f1"], ic.get("por_clase", {}).get("con_error", {}).get("f1"), COLORES["con_error"])
        _barra_ic(ax, k + 0.2, r["macro"]["f1"], ic.get("macro", {}).get("f1"), "#54A24B")
    ax.set_xticks(range(len(m["test"])), labels=list(m["test"]), rotation=20, ha="right")
    ax.set_ylabel("F1 (intervalo bootstrap 95 % por columna)")
    ax.set_ylim(0, 1.05)
    ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=COLORES["con_error"]), plt.Rectangle((0, 0), 1, 1, color="#54A24B")],
              labels=["F1 con_error", "F1 macro"], fontsize=8)
    return _cierre(fig, "F1 en el test: modelos y líneas base")


def _grupo_tasas(ax, d: dict, titulo: str):
    nombres = list(d["anotacion"]["por_modelo"])
    ancho = 0.38
    for j, (fuente, color) in enumerate((("anotacion", "#4C78A8"), ("reglas", "#F58518"))):
        for k, n in enumerate(nombres):
            c = d[fuente]["por_modelo"][n]
            _barra_ic(ax, k + (j - 0.5) * ancho, c["tasa"], c["ic95"], color, ancho)
    ax.set_xticks(range(len(nombres)), labels=nombres, rotation=15, ha="right")
    ax.set_ylabel("Tasa de descripciones con error")
    ax.set_ylim(0, 1.05)
    ax.set_xlabel("Modelo generador")
    ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color="#4C78A8"), plt.Rectangle((0, 0), 1, 1, color="#F58518")],
              labels=["Anotación manual", "Reglas"], fontsize=8)
    ax.set_title(titulo, fontsize=10)


def fig06(m: dict):
    fig, ax = plt.subplots(figsize=(8, 4.8))
    _grupo_tasas(ax, m["tasas_error"], "Intervalos bootstrap del 95 % por columna")
    return _cierre(fig, "Tasa de error por modelo generador")


def fig07(m: dict):
    d = m["tasas_error"]["anotacion"]["por_modelo_y_tipo"]
    modelos = list(d)
    fig, ax = plt.subplots(figsize=(10, 4.8))
    ancho = 0.8 / max(len(modelos), 1)
    for j, mod in enumerate(modelos):
        for k, t in enumerate(TIPOS_ERROR):
            c = d[mod][t]
            _barra_ic(ax, k + (j - (len(modelos) - 1) / 2) * ancho, c["tasa"], c["ic95"], plt.cm.tab10(j), ancho)
    ax.set_xticks(range(len(TIPOS_ERROR)), labels=list(TIPOS_ERROR), rotation=15, ha="right")
    ax.set_xlabel("Tipo de error")
    ax.set_ylabel("Tasa (anotación manual)")
    ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=plt.cm.tab10(j)) for j in range(len(modelos))], labels=modelos, fontsize=8)
    return _cierre(fig, "Tasa de error por tipo y modelo generador")


def fig08(m: dict):
    mejor = m["mejor_modelo"]["nombre"]
    imp = m["importancia"][mejor]
    top = sorted(imp["validacion"], key=lambda f: imp["validacion"][f]["media"], reverse=True)[:12][::-1]
    fig, ax = plt.subplots(figsize=(8.5, 5.5))
    y = np.arange(len(top))
    for j, (conj, color) in enumerate((("validacion", "#4C78A8"), ("test", "#E45756"))):
        ax.barh(y + (j - 0.5) * 0.38, [imp[conj][f]["media"] for f in top], 0.38, xerr=[imp[conj][f]["desv"] for f in top],
                color=color, label="validación (OOF)" if conj == "validacion" else "test")
    ax.set_yticks(y, labels=top, fontsize=8)
    ax.set_xlabel("Caída de F1 de con_error al permutar la feature")
    ax.legend(fontsize=8)
    return _cierre(fig, f"Importancia por permutación ({mejor})")


def fig09(m: dict):
    base = [n for n in m["busqueda"] if m["busqueda"][n].get("variante") == "base"]
    fig, axs = plt.subplots(1, len(base), figsize=(6 * len(base), 4.8), squeeze=False)
    for ax, n in zip(axs[0], base):
        cv = sorted(m["busqueda"][n]["cv_results"], key=lambda r: r["rango"])[:10]
        ax.bar(range(len(cv)), [r["media"] for r in cv], yerr=[r["std"] for r in cv], color="#4C78A8", capsize=3)
        ax.set_xticks(range(len(cv)), labels=[f"#{r['rango']}" for r in cv])
        ax.set_xlabel("Configuración de hiperparámetros (rango de validación)")
        ax.set_ylabel("F1 de con_error en validación")
        ax.set_ylim(0, 1.05)
        ax.set_title(f"{n}: mejores {len(cv)} de {len(m['busqueda'][n]['cv_results'])}", fontsize=10)
    return _cierre(fig, "Búsqueda de hiperparámetros con validación cruzada por familias")


def fig10(m: dict):
    fig, ax = plt.subplots(figsize=(8, 4.8))
    a = m.get("aumento", {})
    if not a.get("disponible"):
        ax.text(0.5, 0.5, "Experimento con errores sintéticos no ejecutado.\nNo se dibuja ningún valor.", ha="center", va="center")
        ax.set_axis_off()
    else:
        nombres = list(a["modelos"])
        for k, n in enumerate(nombres):
            _barra_ic(ax, k - 0.2, a["modelos"][n]["base"]["f1_con_error"], None, "#4C78A8")
            _barra_ic(ax, k + 0.2, a["modelos"][n]["aug"]["f1_con_error"], None, "#E45756")
        ax.set_xticks(range(len(nombres)), labels=nombres)
        ax.set_ylabel("F1 de con_error en el mismo test real")
        ax.set_ylim(0, 1.05)
        ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color="#4C78A8"), plt.Rectangle((0, 0), 1, 1, color="#E45756")],
                  labels=["Sin sintéticos", "Con sintéticos"], fontsize=8)
    return _cierre(fig, "Experimento secundario: errores sintéticos solo en entrenamiento")


def _matrices(m: dict, modo: str):
    mejor = m["mejor_modelo"]["nombre"]
    return figura_matriz(m["test"][mejor]["matriz"], mejor, modo)


def fig04(m: dict):
    fig, axs = plt.subplots(1, 2, figsize=(10.5, 4.8))
    for ax, n in zip(axs, ("mayoritaria", "reglas")):
        _dibujar_matriz(ax, m["test"][n]["matriz"], n, "absoluta")
    return _cierre(fig, "Líneas base sobre el test retenido")


def generar_figuras(metricas: dict, dir_salida: Path, dpi: int = 150) -> list[Path]:
    dir_salida = Path(dir_salida)
    dir_salida.mkdir(parents=True, exist_ok=True)
    fabricas = {
        FIGURAS[0]: fig01, FIGURAS[1]: lambda m: _matrices(m, "absoluta"), FIGURAS[2]: lambda m: _matrices(m, "normalizada"),
        FIGURAS[3]: fig04, FIGURAS[4]: fig05, FIGURAS[5]: fig06, FIGURAS[6]: fig07, FIGURAS[7]: fig08, FIGURAS[8]: fig09,
        FIGURAS[9]: fig10}
    rutas = []
    for nombre in FIGURAS:
        fig = fabricas[nombre](metricas)
        ruta = dir_salida / nombre
        fig.savefig(ruta, dpi=dpi)
        plt.close(fig)
        rutas.append(ruta)
    return rutas


def comando_figures(args=None) -> int:
    ruta = Path("reports/metrics.json")
    if not ruta.exists():
        print("figures: falta reports/metrics.json; ejecute `python -m ia5 evaluate`", file=sys.stderr)
        return 1
    try:
        m = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        print(f"figures: metrics.json ilegible ({e})", file=sys.stderr)
        return 1
    if m.get("datos_origen") != "real" or m.get("meta", {}).get("datos_origen") != "real":
        print("figures: las métricas no son de datos reales; no se generan figuras", file=sys.stderr)
        return 1
    try:
        rutas = generar_figuras(m, Path("reports/figures"))
    except (KeyError, ValueError) as e:
        print(f"figures: metrics.json no tiene la sección esperada ({e})", file=sys.stderr)
        return 1
    print(f"figures: {len(rutas)} figuras en reports/figures/")
    return 0
