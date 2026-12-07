import pytest

from ia5.prompts_es import CLAVES_SEGMENTOS, PromptsIncompatibles, aplicar_prompts, cargar_prompts, validar_generador
from tests.fixtures.FIXTURE_cliente_falso import ClienteFalso

PERFIL = "PERFIL-FIXTURE"
FRASE_PERFIL = "el perfil estadístico de la tabla"


def _autoddg(cliente=None):
    from autoddg import AutoDDG  # diferido: AutoDDG tarda varios segundos en importar

    return AutoDDG(client=cliente or ClienteFalso(), model_name="fixture-modelo", description_words=50)


def _describir(a, use_profile=True):
    return a.describe_dataset(dataset_sample="a,b\n1,2\n", dataset_profile=PERFIL, use_profile=use_profile)


def test_claves_de_autoddg_no_cambiaron():
    gen = _autoddg().description_generator
    assert set(gen._prompt_segments) == set(CLAVES_SEGMENTOS)
    assert hasattr(gen, "_system_message")


def test_yaml_tiene_las_cinco_claves():
    p = cargar_prompts()
    assert set(p["segmentos"]) == set(CLAVES_SEGMENTOS)
    assert p["marcador_columna"] in p["segmentos"]["introduction"]


def test_atributo_ausente_lanza():
    class SinNada:
        pass

    with pytest.raises(PromptsIncompatibles, match="_prompt_segments"):
        validar_generador(SinNada())
    a = _autoddg()
    a.description_generator._prompt_segments["extra"] = "x"
    with pytest.raises(PromptsIncompatibles, match="extra"):
        validar_generador(a)
    del a.description_generator._prompt_segments["extra"], a.description_generator._prompt_segments["closing_instruction"]
    with pytest.raises(PromptsIncompatibles, match="closing_instruction"):
        validar_generador(a)


def test_prompt_enviado_en_espanol_con_columna():
    p, c = cargar_prompts(), ClienteFalso()
    a = _autoddg(c)
    aplicar_prompts(a, p, "MARCA")
    _describir(a)
    assert "MARCA" in c.llamadas[-1]["messages"][1]["content"]
    assert FRASE_PERFIL in c.llamadas[-1]["messages"][1]["content"]
    assert c.llamadas[-1]["messages"][0]["content"] == p["system_message"].strip()
    assert "Target length: approximately 50 words." in c.texto()


def test_dos_columnas_seguidas():
    p, c = cargar_prompts(), ClienteFalso()
    a = _autoddg(c)
    aplicar_prompts(a, p, "MARCA")
    _describir(a)
    aplicar_prompts(a, p, "MODELO")
    _describir(a)
    assert "MARCA" in c.texto(0) and "MODELO" not in c.texto(0)
    assert "MODELO" in c.texto(1) and "MARCA" not in c.texto(1)


def test_sin_perfil_omite_segmento_perfil():
    p, c = cargar_prompts(), ClienteFalso()
    a = _autoddg(c)
    aplicar_prompts(a, p, "MARCA")
    _describir(a, use_profile=False)
    assert FRASE_PERFIL not in c.texto() and PERFIL not in c.texto()


def test_instancias_no_comparten_segmentos():
    p, c1, c2 = cargar_prompts(), ClienteFalso(), ClienteFalso()
    a1, a2 = _autoddg(c1), _autoddg(c2)
    aplicar_prompts(a1, p, "MARCA")
    aplicar_prompts(a2, p, "MODELO")
    assert a1.description_generator._prompt_segments is not a2.description_generator._prompt_segments
    _describir(a1)
    _describir(a2)
    assert "MARCA" in c1.texto() and "MODELO" not in c1.texto()
    assert "MODELO" in c2.texto() and "MARCA" not in c2.texto()
    assert p["marcador_columna"] in p["segmentos"]["introduction"]  # el dict cargado no se modifica


def test_llaves_en_columna_no_rompen_format():
    p, c = cargar_prompts(), ClienteFalso()
    a = _autoddg(c)
    aplicar_prompts(a, p, "A{B}")
    _describir(a)
    assert "A{B}" in c.texto()
