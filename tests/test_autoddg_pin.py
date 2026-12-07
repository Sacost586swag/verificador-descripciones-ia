import importlib.metadata as md
import json

from ia5.generacion import commit_autoddg

COMMIT_FIJADO = "f286ac697bdb0a199eac1ce0778401f30341b4bb"


def test_commit_instalado_es_el_fijado():
    info = json.loads(md.distribution("autoddg").read_text("direct_url.json"))
    assert info["vcs_info"]["vcs"] == "git"
    assert info["vcs_info"]["commit_id"] == COMMIT_FIJADO
    assert "VIDA-NYU/AutoDDG" in info["url"]


def test_commit_autoddg_coincide():
    assert commit_autoddg() == COMMIT_FIJADO
