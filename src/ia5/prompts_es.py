from pathlib import Path

from ia5.config import ErrorConfig, cargar_yaml

CLAVES_SEGMENTOS = ("introduction", "profile_instruction", "semantic_instruction", "topic_instruction", "closing_instruction")
# Marcadores que AutoDDG rellena con str.format (docs/autoddg_interfaz.md §5).
_PLACEHOLDERS = {
    "introduction": "{dataset_sample}",
    "profile_instruction": "{dataset_profile}",
    "semantic_instruction": "{semantic_profile}",
    "topic_instruction": "{data_topic}",
}


class PromptsIncompatibles(Exception):
    """El AutoDDG instalado no tiene los atributos privados o las claves que esperamos."""


def cargar_prompts(ruta: Path = Path("configs/prompts_es.yaml")) -> dict:
    p = cargar_yaml(ruta)
    errores = []
    if not isinstance(p.get("version"), int):
        errores.append("version: debe ser un entero")
    for campo in ("system_message", "marcador_columna", "nota_longitud"):
        if not (isinstance(p.get(campo), str) and p[campo].strip()):
            errores.append(f"{campo}: debe ser un texto no vacío")
    seg = p.get("segmentos")
    if not isinstance(seg, dict) or set(seg) != set(CLAVES_SEGMENTOS):
        errores.append(f"segmentos: las claves deben ser exactamente {CLAVES_SEGMENTOS}")
    else:
        for clave, marca in _PLACEHOLDERS.items():
            if marca not in seg[clave]:
                errores.append(f"segmentos.{clave}: falta {marca}")
        if not errores and p["marcador_columna"] not in seg["introduction"]:
            errores.append("segmentos.introduction: falta marcador_columna")
    if errores:
        raise ErrorConfig("\n".join(f"{ruta}: {e}" for e in errores))
    return p


def validar_generador(autoddg) -> None:
    gen = getattr(autoddg, "description_generator", None)
    for atributo in ("_prompt_segments", "_system_message"):
        if not hasattr(gen, atributo):
            raise PromptsIncompatibles(f"AutoDDG no tiene description_generator.{atributo}")
    claves = set(gen._prompt_segments)
    esperadas = set(CLAVES_SEGMENTOS)
    if claves != esperadas:
        raise PromptsIncompatibles(
            f"_prompt_segments cambió: sobran {sorted(claves - esperadas)}, faltan {sorted(esperadas - claves)}")


def aplicar_prompts(autoddg, prompts: dict, columna: str) -> None:
    """Reemplaza los prompts de ESTA instancia por los del YAML, con `columna` en `introduction`."""
    validar_generador(autoddg)
    segmentos = dict(prompts["segmentos"])  # copia: la instancia no comparte el dict con el YAML
    # AutoDDG aplica str.format a introduction: las llaves del nombre se duplican
    segmentos["introduction"] = segmentos["introduction"].replace(
        prompts["marcador_columna"], columna.replace("{", "{{").replace("}", "}}"))
    gen = autoddg.description_generator
    gen._prompt_segments = segmentos
    gen._system_message = prompts["system_message"].strip()
