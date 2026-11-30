"""Clave de Claude desde el panel «Configuración IA» de ConkoSafe (sin red)."""
from unittest import mock

import agente


class _R:
    def __init__(self, datos):
        self._d = datos

    def raise_for_status(self):
        pass

    def json(self):
        return self._d


def _rpc(estado, clave=None):
    def post(url, **_):
        return _R([estado] if url.endswith("ia_estado") else clave)
    return post


def test_clave_del_panel_reemplaza_al_secreto(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-secreto-github")
    est = {"activo": True, "tiene_clave": True, "pista": "sk-ant-…ZZ99"}
    with mock.patch.object(agente.requests, "post", _rpc(est, "sk-ant-del-panel-xxxxxxxxxxxxxxxxxxxx")):
        agente.cargar_clave_panel()
    assert agente.os.environ["ANTHROPIC_API_KEY"] == "sk-ant-del-panel-xxxxxxxxxxxxxxxxxxxx"


def test_ia_desactivada_quita_la_clave(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-secreto-github")
    with mock.patch.object(agente.requests, "post", _rpc({"activo": False, "tiene_clave": True})):
        agente.cargar_clave_panel()
    assert "ANTHROPIC_API_KEY" not in agente.os.environ


def test_sin_clave_en_panel_mantiene_el_secreto(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-secreto-github")
    with mock.patch.object(agente.requests, "post", _rpc({"activo": True, "tiene_clave": False})):
        agente.cargar_clave_panel()
    assert agente.os.environ["ANTHROPIC_API_KEY"] == "sk-ant-secreto-github"


def test_panel_caido_mantiene_el_secreto(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-secreto-github")

    def falla(*_, **__):
        raise agente.requests.ConnectionError("sin red")
    with mock.patch.object(agente.requests, "post", falla):
        agente.cargar_clave_panel()
    assert agente.os.environ["ANTHROPIC_API_KEY"] == "sk-ant-secreto-github"
