import hashlib
import json
import shutil
from pathlib import Path

import pandas as pd
import pytest
import yaml

from ia5.cli import main
from ia5.descarga import RUTA_MANIFIESTO, ruta_raw
from ia5.exclusion import ErrorIdentificador
from ia5.normalizacion import ErrorColumna, normalizar_tabla, ruta_procesado, ruta_registro

FIXTURES = Path(__file__).parent / "fixtures"
FAMILIA, ARCHIVO = "familia_demo", "demo_2025"
FECHA, AVALUO = "FECHA_COMPRA_DD_MM_AAAA", "AVALUO"


def _entorno(tmp_path, monkeypatch, descarga="manual", crudo=True):
    monkeypatch.chdir(tmp_path)
    cfg = yaml.safe_load((FIXTURES / "FIXTURE_sources.yaml").read_text(encoding="utf-8"))
    fam = cfg["familias"][0]
    fam.update(columnas_excluidas=[], alias_columnas={})
    arch = fam["archivos"][0]
    arch.update(descarga=descarga, formato_fecha={FECHA: "DD/MM/AAAA"},
                columnas_decimales={AVALUO: {"decimal": ",", "miles": None}})
    (tmp_path / "configs").mkdir()
    (tmp_path / "configs" / "sources.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    if crudo:
        destino = ruta_raw(FAMILIA, ARCHIVO)
        destino.parent.mkdir(parents=True)
        shutil.copy(FIXTURES / "FIXTURE_vehiculos.csv", destino)
    return ruta_raw(FAMILIA, ARCHIVO)


def _procesado():
    return pd.read_csv(ruta_procesado(FAMILIA, ARCHIVO), dtype=str, keep_default_na=False)


def test_orden_y_salida(tmp_path, monkeypatch):
    _entorno(tmp_path, monkeypatch)
    assert main(["normalize", "--familia", FAMILIA]) == 0
    texto = ruta_procesado(FAMILIA, ARCHIVO).read_bytes().decode("utf-8")  # UTF-8 estricto
    assert texto.splitlines()[0] == f"{FECHA},{AVALUO},CANTON,MARCA"
    df = _procesado()
    assert len(df) == 25
    assert df[FECHA].iloc[0] == "2025-01-01" and df[FECHA].iloc[1] == "2025-02-02"
    assert df[AVALUO].iloc[0] == "20000.0" and df[AVALUO].iloc[1] == "21537.37"
    assert df[AVALUO].iloc[4] == ""  # nulo sigue nulo
    assert df["CANTON"].iloc[0] == "0101"  # el código conserva el cero inicial en el texto
    assert "1790" not in texto  # los RUC no llegan a la salida
    assert not list(ruta_procesado(FAMILIA, ARCHIVO).parent.glob("*.part"))


def test_registro(tmp_path, monkeypatch):
    _entorno(tmp_path, monkeypatch)
    assert main(["normalize", "--familia", FAMILIA]) == 0
    registro = json.loads(ruta_registro(FAMILIA, ARCHIVO).read_text(encoding="utf-8"))
    assert ruta_registro(FAMILIA, ARCHIVO) == Path("data/processed") / FAMILIA / f"{ARCHIVO}.registro.json"
    assert registro["excluidas"] == [{"nombre_original": "RUC", "motivo": "patron_nombre"}]
    assert registro["alias_aplicados"] == {
        AVALUO: "AVALÚO", "CANTON": "CANTÓN", FECHA: "FECHA COMPRA (DD/MM/AAAA)"}
    assert registro["fechas"] == {FECHA: {"formato_origen": "DD/MM/AAAA", "n_fallos": 0}}
    assert registro["decimales"] == {AVALUO: {"decimal": ",", "miles": None, "n_fallos": 0}}


def test_manual_registra_sha(tmp_path, monkeypatch):
    crudo = _entorno(tmp_path, monkeypatch)
    assert main(["normalize", "--familia", FAMILIA]) == 0
    (entrada,) = json.loads(RUTA_MANIFIESTO.read_text(encoding="utf-8"))
    assert entrada["familia_id"] == FAMILIA and entrada["archivo_id"] == ARCHIVO
    assert entrada["sha256"] == hashlib.sha256(crudo.read_bytes()).hexdigest()
    assert entrada["bytes"] == crudo.stat().st_size and entrada["codificacion"] == "latin-1"


def test_manual_ausente(tmp_path, monkeypatch, capsys):
    crudo = _entorno(tmp_path, monkeypatch, crudo=False)
    assert main(["normalize", "--familia", FAMILIA]) == 1
    assert str(crudo) in capsys.readouterr().err
    assert not Path("data/processed").exists() and not RUTA_MANIFIESTO.exists()


def test_manual_sha_cambiado_exige_aceptar(tmp_path, monkeypatch, capsys):
    crudo = _entorno(tmp_path, monkeypatch)
    assert main(["normalize", "--familia", FAMILIA]) == 0
    crudo.write_bytes(crudo.read_bytes() + b"X;1/1/2025;1,0;0101;KIA\r\n")
    assert main(["normalize", "--familia", FAMILIA]) == 1
    assert "SHA-256 distinto" in capsys.readouterr().err
    assert len(_procesado()) == 25  # sin sobrescribir
    assert main(["normalize", "--familia", FAMILIA, "--aceptar-cambio"]) == 0
    assert len(_procesado()) == 26


def test_excluida_codigo_2(tmp_path, monkeypatch, capsys):
    _entorno(tmp_path, monkeypatch)
    assert main(["normalize", "--familia", "catastro_ruc_provincia"]) == 2
    assert "excluida" in capsys.readouterr().err
    assert not Path("data/processed").exists()


def test_aborta_identificador(tmp_path, monkeypatch, capsys):
    crudo = _entorno(tmp_path, monkeypatch)
    lineas = crudo.read_bytes().decode("latin-1").splitlines()
    lineas[1:] = [f"{l.rsplit(';', 1)[0]};09{i:08d}" for i, l in enumerate(lineas[1:])]  # MARCA = cédulas
    crudo.write_bytes(("\r\n".join(lineas) + "\r\n").encode("latin-1"))
    assert main(["normalize", "--familia", FAMILIA]) == 1
    salida = capsys.readouterr()
    assert "MARCA" in salida.err and "0900000001" not in salida.err + salida.out
    assert not Path("data/processed").exists()


def test_aborta_fecha_contradice(tmp_path, monkeypatch, capsys):
    crudo = _entorno(tmp_path, monkeypatch)
    crudo.write_bytes(crudo.read_bytes().replace(b"1/1/2025", b"1/25/2025"))
    assert main(["normalize", "--familia", FAMILIA]) == 1
    assert "1/25/2025" in capsys.readouterr().err
    assert not Path("data/processed").exists()


def test_sin_familia_omite_excluidas(tmp_path, monkeypatch, capsys):
    _entorno(tmp_path, monkeypatch)
    # familia_pendiente es manual y no tiene crudo: falla esa, pero la demo se procesa igual.
    assert main(["normalize"]) == 1
    err = capsys.readouterr().err
    assert "excluida: catastro_ruc_provincia omitida" in err and "pend_2024" in err
    assert ruta_procesado(FAMILIA, ARCHIVO).exists()


# --- normalizar_tabla directo ---

def _familia(**extra):
    return {"umbral_identificador": 0.05, **extra}


def test_alias_solo_si_difiere():
    df = pd.DataFrame({"AVALÚO": ["1"], "MARCA": ["a"], "precio x": ["2"]})
    _, registro = normalizar_tabla(df, _familia(), {})
    assert registro["alias_aplicados"] == {"AVALUO": "AVALÚO", "PRECIO_X": "precio x"}
    _, registro = normalizar_tabla(df, _familia(alias_columnas={"MARCA": "fabricante"}), {})
    assert registro["alias_aplicados"]["FABRICANTE"] == "MARCA"


def test_exclusion_ambas_grafias_y_patron_config():
    df = pd.DataFrame({"Propietario Legal": ["a"], "TITULAR": ["b"], "MARCA": ["c"]})
    familia = _familia(columnas_excluidas=["PROPIETARIO_LEGAL"], patrones_nombre_sensible=["titular"])
    salida, registro = normalizar_tabla(df, familia, {})
    assert list(salida.columns) == ["MARCA"]
    assert registro["excluidas"] == [{"nombre_original": "Propietario Legal", "motivo": "lista"},
                                     {"nombre_original": "TITULAR", "motivo": "patron_nombre"}]
    salida, _ = normalizar_tabla(df, _familia(columnas_excluidas=["Propietario Legal"]), {})
    assert "PROPIETARIO_LEGAL" not in salida.columns


def test_contenido_solo_sobre_retenidas():
    cedulas = ["0912345678"] * 3
    normalizar_tabla(pd.DataFrame({"NOMBRE": cedulas}), _familia(), {})  # excluida por nombre: no aborta
    with pytest.raises(ErrorIdentificador) as e:
        normalizar_tabla(pd.DataFrame({"CODIGO_X": cedulas}), _familia(), {})
    assert "0912345678" not in str(e.value)
    permitida = _familia(columnas_permitidas=[{"columna": "NOMBRE", "motivo": "FIXTURE permitida"}])
    with pytest.raises(ErrorIdentificador):  # permitida por nombre sigue sujeta al contenido
        normalizar_tabla(pd.DataFrame({"NOMBRE": cedulas}), permitida, {})


def test_tolerancia_en_registro():
    df = pd.DataFrame({"F": ["1/3/2023", "31/2/2023", None], "V": ["1,5", "x", None]})
    archivo = {"formato_fecha": {"F": "DD/MM/AAAA"}, "tolerancia_fallos_fecha": 1,
               "columnas_decimales": {"V": {"decimal": ",", "miles": None}}, "tolerancia_fallos_decimal": 50.0}
    salida, registro = normalizar_tabla(df, _familia(), archivo)
    assert registro["fechas"]["F"]["n_fallos"] == 1 and registro["decimales"]["V"]["n_fallos"] == 1
    assert salida["F"].tolist()[0] == "2023-03-01" and salida["V"].iloc[0] == 1.5


def test_columna_declarada_ausente():
    with pytest.raises(ErrorColumna, match="FECHA"):
        normalizar_tabla(pd.DataFrame({"A": ["1"]}), _familia(), {"formato_fecha": {"FECHA": "DD/MM/AAAA"}})
    with pytest.raises(ErrorColumna, match="MONTO"):
        normalizar_tabla(pd.DataFrame({"A": ["1"]}), _familia(),
                         {"columnas_decimales": {"MONTO": {"decimal": ",", "miles": None}}})


@pytest.mark.parametrize("cabecera, mensaje", [("AVALÚO;AVALÚO", "duplicada"), ("AVALÚO;AVALUO", "misma clave")])
def test_cabeceras_repetidas_abortan(tmp_path, monkeypatch, capsys, cabecera, mensaje):
    crudo = _entorno(tmp_path, monkeypatch)
    crudo.write_bytes(f"RUC;FECHA COMPRA (DD/MM/AAAA);{cabecera}\r\n1;1/1/2025;1,0;2\r\n".encode("latin-1"))
    assert main(["normalize", "--familia", FAMILIA]) == 1
    assert mensaje in capsys.readouterr().err
    assert not Path("data/processed").exists()


def test_manual_no_reescribe_manifiesto_si_el_sha_no_cambia(tmp_path, monkeypatch):
    crudo = _entorno(tmp_path, monkeypatch)
    assert main(["normalize", "--familia", FAMILIA]) == 0
    manifiesto = json.loads(RUTA_MANIFIESTO.read_text(encoding="utf-8"))
    manifiesto[0]["fecha_utc"] = "2020-01-01T00:00:00+00:00"
    RUTA_MANIFIESTO.write_text(json.dumps(manifiesto), encoding="utf-8")
    antes = RUTA_MANIFIESTO.read_bytes()
    assert main(["normalize", "--familia", FAMILIA]) == 0
    assert RUTA_MANIFIESTO.read_bytes() == antes


def test_registro_guarda_sha_del_crudo(tmp_path, monkeypatch):
    crudo = _entorno(tmp_path, monkeypatch)
    assert main(["normalize", "--familia", FAMILIA]) == 0
    registro = json.loads(ruta_registro(FAMILIA, ARCHIVO).read_text(encoding="utf-8"))
    assert registro["sha256_origen"] == hashlib.sha256(crudo.read_bytes()).hexdigest()
