import json
import shutil
from pathlib import Path

import yaml

from ia5.cli import main
from ia5.descarga import ruta_raw
from ia5.normalizacion import contar_corruptos, diagnosticar

FIXTURES = Path(__file__).parent / "fixtures"
FAM = "vehiculos_nuevos"
FECHA = "FECHA_COMPRA_DD_MM_AAAA"


def _archivo(anio, codificacion="latin-1", fechas=None):
    a = {"archivo_id": f"vn_{anio}", "codificacion": codificacion, "separador": ";", "anio": anio}
    if fechas:
        a["formato_fecha"] = {FECHA: fechas}
    return a


def _cfg(*archivos):
    fam = {"familia_id": FAM, "alias_columnas": {}, "archivos": list(archivos)}
    return {"umbral_canton_codigo": 0.95, "familias": [fam]}


def _poner(tmp_path, monkeypatch, **crudos):
    """crudos: anio -> ruta de fixture o bytes."""
    monkeypatch.chdir(tmp_path)
    for anio, origen in crudos.items():
        destino = ruta_raw(FAM, f"vn_{anio[1:]}")
        destino.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(origen, bytes):
            destino.write_bytes(origen)
        else:
            shutil.copy(origen, destino)


def _h(diag, id_):
    return next(h for h in diag["hipotesis"] if h["id"] == id_)


def _dos_anios(tmp_path, monkeypatch, a24=None, a25=None):
    _poner(tmp_path, monkeypatch, a2024=FIXTURES / "FIXTURE_vn_2024.csv", a2025=FIXTURES / "FIXTURE_vn_2025.csv")
    return diagnosticar(_cfg(a24 or _archivo(2024, fechas="DD/MM/AAAA"), a25 or _archivo(2025, fechas="DD/MM/AAAA")), FAM)


def test_contar_corruptos():
    assert contar_corruptos("IMPORTACI?N y IMPORTACI\ufffdN") == 2
    assert contar_corruptos("¿Qué? ok ?x a? 1?2 ?") == 0  # signo suelto o junto a espacio, dígito o borde


def test_h1_cabeceras(tmp_path, monkeypatch):
    diag = _dos_anios(tmp_path, monkeypatch)
    h1 = _h(diag, "H1")
    assert h1["estado"] == "confirmada"
    texto = " ".join(h1["evidencia"])
    assert "PAÍS" in texto and "PAIS" in texto and "AVALÚO" in texto and "AVALUO" in texto
    assert [a["anio"] for a in diag["anios"]] == [2024, 2025]
    assert diag["anios"][0]["cabeceras"][0] == "PAÍS"


def test_h2_codificacion(tmp_path, monkeypatch):
    u8 = "PAIS;CANTON\nECUADOR;QUITO\n".encode("utf-8-sig")
    _poner(tmp_path, monkeypatch, a2024=FIXTURES / "FIXTURE_vn_2024.csv", a2025=u8)
    diag = diagnosticar(_cfg(_archivo(2024), _archivo(2025, "utf-8")), FAM)
    assert _h(diag, "H2")["estado"] == "confirmada"
    assert [a["codificacion"] for a in diag["anios"]] == ["latin-1", "utf-8"]
    assert diag["anios"][1]["cabeceras"] == ["PAIS", "CANTON"]  # el BOM no entra en la cabecera
    assert _h(_dos_anios(tmp_path, monkeypatch), "H2")["estado"] == "refutada"


def test_h3_fecha_y_contradiccion_con_cabecera(tmp_path, monkeypatch):
    diag = _dos_anios(tmp_path, monkeypatch)
    assert _h(diag, "H3")["estado"] == "refutada"
    assert diag["anios"][0]["formato_fecha"] == {FECHA: "DD/MM/AAAA"}
    diag = _dos_anios(tmp_path, monkeypatch, a25=_archivo(2025, fechas="MM/DD/AAAA"))
    h3 = _h(diag, "H3")
    assert h3["estado"] == "confirmada"
    assert any("2025" in e and "(DD/MM/AAAA)" in e and "MM/DD/AAAA" in e for e in h3["evidencia"])


def test_h4_canton(tmp_path, monkeypatch):
    diag = _dos_anios(tmp_path, monkeypatch)
    assert [a["canton_representacion"] for a in diag["anios"]] == ["nombre", "codigo"]
    assert _h(diag, "H4")["estado"] == "confirmada"


def test_h5_enie(tmp_path, monkeypatch):
    diag = _dos_anios(tmp_path, monkeypatch)
    assert [a["n_caracteres_corruptos"] for a in diag["anios"]] == [0, 2]
    assert _h(diag, "H5")["estado"] == "confirmada"
    assert diag["anios"][1]["n_filas"] == 3


def test_h5_y_lectura_fallida_no_aborta(tmp_path, monkeypatch):
    # U+FFFD hace fallar leer_csv; el diagnóstico lo informa y sigue (F7).
    malo = "PAIS;ORIGEN\nECUADOR;IMPORTACI\ufffdN\n".encode("utf-8")
    _poner(tmp_path, monkeypatch, a2024=FIXTURES / "FIXTURE_vn_2024.csv", a2025=malo)
    diag = diagnosticar(_cfg(_archivo(2024), _archivo(2025, "utf-8")), FAM)
    a = diag["anios"][1]
    assert a["n_caracteres_corruptos"] == 1 and a["cabeceras"] is None and a["n_filas"] is None
    assert a["canton_representacion"] is None
    assert any("2025" in e and "U+FFFD" in e for e in _h(diag, "H5")["evidencia"])
    assert _h(diag, "H5")["estado"] == "confirmada"


def test_h6_ausente(tmp_path, monkeypatch):
    diag = _dos_anios(tmp_path, monkeypatch)
    h6 = _h(diag, "H6")
    assert h6["estado"] == "no_concluyente"
    assert any("2026" in e for e in h6["evidencia"])


def _tabla_2026(filas, nulos):
    cuerpo = "".join(f"x;{'ROJO' if i >= nulos else ''}\n" for i in range(filas))
    return ("X;COLOR 2\n" + cuerpo).encode("latin-1")


def test_h6_comparacion_literal(tmp_path, monkeypatch):
    # 241.363 filas, latin-1 y 31,6 % de nulos en COLOR_2: 76.266 / 241.363 = 31,598 %
    crudo = _tabla_2026(241363, 76266)
    _poner(tmp_path, monkeypatch, a2026=crudo)
    h6 = _h(diagnosticar(_cfg(_archivo(2026)), FAM), "H6")
    assert h6["estado"] == "confirmada"
    assert any("241363" in e for e in h6["evidencia"]) and any("31.6" in e for e in h6["evidencia"])
    # 2026 real observado: utf-8, otras filas y otros nulos: cada parte queda en la evidencia
    _poner(tmp_path, monkeypatch, a2026=_tabla_2026(10, 0))
    h6 = _h(diagnosticar(_cfg(_archivo(2026, "utf-8")), FAM), "H6")
    assert h6["estado"] == "refutada"
    texto = " ".join(h6["evidencia"])
    assert "filas" in texto and "utf-8" in texto and "COLOR_2" in texto


def test_cli_diagnostico(tmp_path, monkeypatch):
    _poner(tmp_path, monkeypatch, a2024=FIXTURES / "FIXTURE_vn_2024.csv", a2025=FIXTURES / "FIXTURE_vn_2025.csv")
    cfg = yaml.safe_load((FIXTURES / "FIXTURE_sources.yaml").read_text(encoding="utf-8"))
    cfg["familias"][0].update(familia_id=FAM, archivo_principal="vn_2025", columnas_excluidas=[], alias_columnas={},
                              archivos=[{**_archivo(a, c), "descarga": "auto", "url": "https://example.invalid/F.csv"}
                                        for a, c in ((2024, "latin-1"), (2025, "latin-1"), (2026, "utf-8"))])
    (tmp_path / "configs").mkdir()
    (tmp_path / "configs" / "sources.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    assert main(["normalize", "--diagnostico", "--familia", FAM]) == 0
    ruta = Path("data/profiles") / FAM / "diagnostico.json"
    texto = ruta.read_text(encoding="utf-8")
    d = json.loads(texto)
    assert texto == json.dumps(d, sort_keys=True, ensure_ascii=False, indent=2) + "\n"
    assert [a["anio"] for a in d["anios"]] == [2024, 2025]  # 2026 ausente de data/raw
    assert any("2026" in e for e in _h(d, "H6")["evidencia"])
    assert [h["id"] for h in d["hipotesis"]] == ["H1", "H2", "H3", "H4", "H5", "H6"]
