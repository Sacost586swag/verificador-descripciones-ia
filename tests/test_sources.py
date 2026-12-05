import copy
import shutil
from pathlib import Path

import pandas as pd
import pytest
import yaml

from ia5.cli import main
from ia5.exclusion import PATRONES_NOMBRE_DEFECTO, columnas_a_excluir
from ia5.config import (
    FAMILIAS_EXCLUIDAS_OBLIGATORIAS,
    FORMATOS_FECHA,
    ErrorConfig,
    cargar_sources,
    cargar_yaml,
    familia,
    familias_admitidas,
    validar_sources,
)

FIXTURE = Path(__file__).parent / "fixtures" / "FIXTURE_sources.yaml"


@pytest.fixture
def cfg():
    return yaml.safe_load(FIXTURE.read_text(encoding="utf-8"))


def _ids(cfg):
    return [f["familia_id"] for f in familias_admitidas(cfg)]


def test_fixture_valido(cfg):
    assert validar_sources(cfg) == []
    assert FORMATOS_FECHA == ("DD/MM/AAAA", "MM/DD/AAAA", "AAAA-MM-DD")
    assert FAMILIAS_EXCLUIDAS_OBLIGATORIAS == ("catastro_ruc_provincia", "empresas_fantasmas")


def test_id_duplicado(cfg):
    cfg["familias"][1]["familia_id"] = cfg["familias"][0]["familia_id"]
    assert any("familias[1].familia_id" in e for e in validar_sources(cfg))


def test_excluidas_presentes(cfg):
    sin = copy.deepcopy(cfg)
    sin["familias"] = [f for f in sin["familias"] if f["familia_id"] != "empresas_fantasmas"]
    assert any("empresas_fantasmas" in e for e in validar_sources(sin))
    cfg["familias"][3]["excluida"] = False
    assert any("empresas_fantasmas" in e for e in validar_sources(cfg))


@pytest.mark.parametrize("licencia", ["", "POR VERIFICAR", "  "])
def test_licencia_vacia_fuera(cfg, licencia):
    assert _ids(cfg) == ["familia_demo"]
    cfg["familias"][0]["licencia"] = licencia
    assert _ids(cfg) == []


def test_formato_fecha_desconocido(cfg):
    cfg["familias"][0]["archivos"][0]["formato_fecha"] = {"FECHA": "DD-MM-AA"}
    assert any("archivos[0].formato_fecha.FECHA" in e for e in validar_sources(cfg))


def test_archivo_principal_existe(cfg):
    cfg["familias"][0]["archivo_principal"] = "otro"
    assert any("archivo_principal" in e for e in validar_sources(cfg))


def test_permitida_sin_motivo(cfg):
    cfg["familias"][0]["columnas_permitidas"] = [{"columna": "X"}]
    assert any("columnas_permitidas[0].motivo" in e for e in validar_sources(cfg))


@pytest.mark.parametrize(
    "ruta, valor, texto",
    [
        (("origen",), "otro", "familias[0].origen"),
        (("excluida",), "no", "familias[0].excluida"),
        (("max_valores_unicos",), 0, "familias[0].max_valores_unicos"),
        (("tipos_forzados",), {"A": "inventado"}, "familias[0].tipos_forzados.A"),
        (("archivos", 0, "descarga"), "http", "archivos[0].descarga"),
        (("archivos", 0, "url"), None, "archivos[0].url"),
        (("archivos", 0, "columnas_decimales"), {"V": {"miles": "."}}, "columnas_decimales.V"),
        (("archivos", 0, "tolerancia_fallos_decimal"), 101, "tolerancia_fallos_decimal"),
        (("archivos", 0, "anio"), "2025", "archivos[0].anio"),
    ],
)
def test_campos_invalidos(cfg, ruta, valor, texto):
    destino = cfg["familias"][0]
    for k in ruta[:-1]:
        destino = destino[k]
    destino[ruta[-1]] = valor
    assert any(texto in e for e in validar_sources(cfg))


def test_obligatorios_y_globales(cfg):
    del cfg["familias"][0]["nombre"]
    del cfg["umbral_familia"]
    cfg["umbrales_tipo"]["max_unicos_discreto"] = "x"
    cfg["patrones_nombre_sensible"] = ["("]
    errores = " | ".join(validar_sources(cfg))
    for texto in ("familias[0].nombre", "umbral_familia", "umbrales_tipo.max_unicos_discreto",
                  "patrones_nombre_sensible"):
        assert texto in errores


def test_excluida_sin_archivos_valida(cfg):
    # las excluidas del fixture no traen archivos: no se exigen
    assert "archivos" not in cfg["familias"][2]
    assert validar_sources(cfg) == []
    del cfg["familias"][0]["archivos"]
    assert any("familias[0].archivos" in e for e in validar_sources(cfg))


def test_umbrales_tipo_obligatorio(cfg):
    del cfg["umbrales_tipo"]
    assert any(e.startswith("sources.umbrales_tipo") for e in validar_sources(cfg))


def test_umbrales_tipo_no_compartido():
    f = cargar_sources(FIXTURE)
    a, b = f["familias"][0], f["familias"][1]
    assert a["umbrales_tipo"] == b["umbrales_tipo"] == f["umbrales_tipo"]
    assert a["umbrales_tipo"] is not f["umbrales_tipo"] and a["umbrales_tipo"] is not b["umbrales_tipo"]
    a["umbrales_tipo"]["max_unicos_discreto"] = 1
    assert b["umbrales_tipo"]["max_unicos_discreto"] == 20 and f["umbrales_tipo"]["max_unicos_discreto"] == 20


def test_excluida_con_licencia_valida_sigue_excluida(cfg):
    cfg["familias"][2]["licencia"] = "FIXTURE licencia abierta"
    assert validar_sources(cfg) == []
    assert "catastro_ruc_provincia" not in _ids(cfg)


def test_licencia_null_solo_en_excluida(cfg):
    cfg["familias"][2]["licencia"] = None
    assert validar_sources(cfg) == []
    cfg["familias"][0]["licencia"] = None
    assert [e for e in validar_sources(cfg) if "licencia" in e] == [
        "familias[0].licencia: no puede ser null en una familia no excluida"]


def test_cargar_sources_y_familia(tmp_path, cfg):
    f = cargar_sources(FIXTURE)
    demo = familia(f, "familia_demo")
    assert demo["umbral_identificador"] == 0.05
    assert demo["umbrales_tipo"]["max_unicos_discreto"] == 20
    with pytest.raises(ErrorConfig, match="desconocida"):
        familia(f, "nada")
    cfg["familias"][0]["origen"] = "x"
    cfg["familias"][1]["origen"] = "y"
    ruta = tmp_path / "s.yaml"
    ruta.write_text(yaml.safe_dump(cfg), encoding="utf-8")
    with pytest.raises(ErrorConfig) as e:
        cargar_sources(ruta)
    assert "familias[0].origen" in str(e.value) and "familias[1].origen" in str(e.value)
    assert str(ruta) in str(e.value)


def test_cli_validar_config(tmp_path, monkeypatch, capsys, cfg):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "configs").mkdir()
    ruta = tmp_path / "configs" / "sources.yaml"
    shutil.copy(FIXTURE, ruta)
    assert main(["profile", "--validar-config"]) == 0
    salida = capsys.readouterr().out
    assert salida.count("fuera del corpus: familia_pendiente: licencia POR VERIFICAR") == 1
    assert salida.count("fuera del corpus:") == 3  # pendiente y las dos excluidas
    assert "1 familias admitidas" in salida
    cfg["familias"][0]["origen"] = "x"
    cfg["familias"][1]["origen"] = "y"
    ruta.write_text(yaml.safe_dump(cfg), encoding="utf-8")
    assert main(["profile", "--validar-config"]) == 1
    err = capsys.readouterr().err
    assert err.count("familias[0].origen") == 1 and err.count("familias[1].origen") == 1
    ruta.unlink()
    assert main(["profile", "--validar-config"]) == 1


def test_cli_sin_subcomando_sale_1(capsys):
    assert main([]) == 1
    assert main(["profile", "--no-existe"]) == 1
    assert main(["profile", "--resumen", "--familia", "x"]) == 1  # stub, no implementado
    main(["normalize", "--familia", "x", "--diagnostico"])
    main(["download", "--familia", "x", "--aceptar-cambio"])


def test_sources_real_valido():
    ruta = Path("configs/sources.yaml")
    if not ruta.exists():
        pytest.skip("configs/sources.yaml no existe")
    assert validar_sources(cargar_yaml(ruta)) == []


def test_patrones_globales_cubren_nombres_en_ingles():
    ruta = Path("configs/sources.yaml")
    if not ruta.exists():
        pytest.skip("configs/sources.yaml no existe")
    patrones = PATRONES_NOMBRE_DEFECTO + cargar_yaml(ruta)["patrones_nombre_sensible"]
    sensibles = ["NAME", "BUYER_NAME", "LEGALNAME", "IDENTIFIER_LEGALNAME", "STREETADDRESS", "ADDRESS_STREETADDRESS", "EMAIL",
                 "CONTACTPOINT_EMAIL", "TELEPHONE", "CONTACTPOINT_TELEPHONE", "FAXNUMBER", "CONTACTPOINT_NAME", "CONTACTPOINT"]
    inocuas = ["ID", "CLASSIFICATION_ID", "TENDER_VALUE_AMOUNT", "COUNTRYNAME", "RENAME_COUNT", "BUYER_ID"]
    df = pd.DataFrame({c: ["a"] for c in sensibles + inocuas})
    assert [e["nombre_original"] for e in columnas_a_excluir(df, {}, patrones)] == sensibles
