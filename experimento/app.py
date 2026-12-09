"""Interfaz del verificador IA5.  Ejecutar desde la raíz del repo:
    .venv\\Scripts\\python -m streamlit run experimento/app.py
"""
import importlib.util
import json
from pathlib import Path

import joblib
import pandas as pd
import streamlit as st

from ia5.anotacion import resumen_perfil_verdad
from ia5.config import cargar_reglas
from ia5.rasgos import calcular_rasgos
from ia5.reglas import evaluar_reglas, veredicto

RAIZ = Path(__file__).resolve().parent
RES = RAIZ / "resultados"
spec = importlib.util.spec_from_file_location("exp", RAIZ / "02_experimento.py")
exp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(exp)

st.set_page_config(page_title="IA5 · Verificador de descripciones", layout="wide")
st.title("IA5 · Verificador de descripciones generadas por IA")
st.caption("Detecta cuándo la descripción de una columna contradice el perfil estadístico real del dataset (SRI y SERCOP).")

lote = json.loads((RAIZ / "salidas/lote_generacion.json").read_text(encoding="utf-8"))
gen = {m: {json.loads(l)["id"]: json.loads(l)["descripcion"] for l in (RAIZ / f"salidas/gen_{m}.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}
       for m in ("haiku", "sonnet", "opus")}
modelo = joblib.load(RES / "modelo.joblib")
cfg = cargar_reglas()
NOMBRES = {"RANGO_FECHAS": "Rango de fechas", "UNIDADES": "Unidades", "VALOR_INEXISTENTE": "Valor inexistente",
           "TIPO_COLUMNA": "Tipo de columna", "CIFRAS": "Cifras"}

tab1, tab2, tab3 = st.tabs(["🔎 Verificar", "📊 Resultados", "🗂️ Datos"])

with tab1:
    c1, c2 = st.columns([1, 1])
    with c1:
        fuente = st.radio("Origen del perfil", ["Tabla del corpus (SRI / SERCOP)", "Subir un CSV propio"], horizontal=True)
        if fuente.startswith("Tabla"):
            familias = sorted({x["familia_id"] for x in lote})
            fam = st.selectbox("Tabla", familias, index=familias.index("vehiculos_nuevos"))
            arch = next(x["archivo_id"] for x in lote if x["familia_id"] == fam)
            perfil = json.loads((RAIZ.parent / f"data/profiles/{fam}/{arch}.json").read_text(encoding="utf-8"))
        else:
            from ia5.perfil_subido import perfilar_csv
            subido = st.file_uploader("CSV (UTF-8)", type="csv")
            if not subido:
                st.stop()
            perfil = perfilar_csv(subido.getvalue(), separador_decimal=st.selectbox("Separador decimal", [".", ","]))
            fam = "subido"
        cols = [c["clave"] for c in perfil["columnas"]]
        col = st.selectbox("Columna", cols)
        st.text_area("Perfil estadístico de verdad (archivo completo)", resumen_perfil_verdad(perfil, col), height=190, disabled=True)
    with c2:
        idc = f"{fam}:{col}"
        opciones = ["Escribir mi propia descripción"] + [f"Generada por {m.capitalize()}" for m in gen if idc in gen[m]]
        elec = st.selectbox("Descripción", opciones)
        base = "" if elec.startswith("Escribir") else gen[elec.split()[-1].lower()][idc]
        texto = st.text_area("Texto a verificar", base, height=190)
        if st.button("Verificar", type="primary") and texto.strip():
            res = evaluar_reglas(texto, perfil, col, None, cfg)
            x = calcular_rasgos(texto, perfil, col, None, cfg)
            a = exp.rasgos_alcance(texto, perfil, col, cfg)
            fila = pd.DataFrame([{**x, **a}])[modelo["columnas"]].astype(float)
            prob = float(modelo["modelo"].predict_proba(fila.values)[0, 1])
            etiqueta = "con_error" if prob >= 0.5 else "sin_error"
            m1, m2, m3 = st.columns(3)
            m1.metric("Random forest", "Con error" if etiqueta == "con_error" else "Sin error")
            m2.metric("Probabilidad de error", f"{prob:.0%}")
            m3.metric("Reglas (línea base)", "Con error" if veredicto(res) == "con_error" else "Sin error")
            st.subheader("Reglas activadas")
            for r in res:
                if r["activada"]:
                    frag = "; ".join(f"«{f['texto']}»" for f in r.get("fragmentos", []))
                    st.error(f"**{NOMBRES[r['tipo']]}** → {frag}")
            if not any(r["activada"] for r in res):
                st.success("Ninguna regla se activó.")
            st.caption(f"Frases que hablan solo de la muestra: {a['a_n_frases_muestra']} de {a['a_n_frases']}. "
                       f"Reglas sobre el resto de frases: {'activadas' if a['a_regla_fuera_muestra'] else 'sin activar'}.")
            with st.expander("Features enviadas al modelo"):
                st.dataframe(fila.T.rename(columns={0: "valor"}))

with tab2:
    m = json.loads((RES / "metricas.json").read_text(encoding="utf-8"))
    st.markdown(f"**Conjunto de prueba:** familias {', '.join(m['familias_test'])} · n = {m['n_test']} "
                f"({m['test_con_error']} con error, {m['test_sin_error']} sin error). Mejor modelo: **{m['mejor_modelo']}**.")
    filas = []
    for k, nom in [("mayoritaria", "Clase mayoritaria"), ("reglas", "Reglas"), ("arbol_decision", "Árbol de decisión"),
                   ("random_forest", "Random forest")]:
        r = m["resultados"][k]
        filas.append({"Verificador": nom, "Exactitud": r["exactitud"], "Precisión (con error)": r["por_clase"]["con_error"]["precision"],
                      "Recall (con error)": r["por_clase"]["con_error"]["recall"], "F1 (con error)": r["f1_con_error"],
                      "F1 macro": r["macro"]["f1"]})
    st.dataframe(pd.DataFrame(filas).style.format(precision=3), hide_index=True, use_container_width=True)
    a, b = st.columns(2)
    a.image(str(RES / "figuras/matriz_random_forest_abs.png"), caption="Matriz de confusión (valores absolutos)")
    b.image(str(RES / "figuras/matriz_random_forest_norm.png"), caption="Matriz de confusión normalizada (%)")
    a, b = st.columns(2)
    a.image(str(RES / "figuras/matriz_reglas_abs.png"), caption="Línea base: reglas")
    b.image(str(RES / "figuras/comparacion_modelos.png"), caption="F1 de la clase con error con IC 95 %")
    a, b = st.columns(2)
    a.image(str(RES / "figuras/tasa_error_modelo_tipo.png"), caption="Tasa de error por modelo y por tipo (descripciones naturales)")
    b.image(str(RES / "figuras/importancia_features.png"), caption="Importancia de las features")

with tab3:
    df = pd.read_csv(RES / "dataset_experimento.csv")
    st.markdown(f"**{len(df)} descripciones** ({(df.origen == 'natural').sum()} naturales de 3 modelos + sintéticas controladas) "
                f"sobre {df.familia_id.nunique()} tablas reales del SRI y SERCOP.")
    st.dataframe(df[["id_descripcion", "origen", "modelo", "familia_id", "columna", "y", "tipos_error", "regla_pred", "descripcion"]],
                 use_container_width=True, height=420)
