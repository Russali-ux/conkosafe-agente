"""Pruebas sin red de la herramienta red_de_senales (tabla grafo_relaciones)."""
import json
import pathlib

import pytest

import agente

FILAS = json.loads((pathlib.Path(__file__).parent / "fixtures" / "grafo_relaciones.json").read_text(encoding="utf-8"))


class LogFalso:
    def __init__(self):
        self.eventos = []

    def __call__(self, estacion, tipo, mensaje, **metricas):
        self.eventos.append((estacion, tipo, mensaje, metricas))


def _cumple(f, cond):
    """Intérprete mínimo de las condiciones que arma red_de_senales."""
    if cond.startswith("or(fecha.gte."):
        desde = cond[len("or(fecha.gte."):].split(",")[0]
        return (f["fecha"] or "") >= desde or (not f["fecha"] and (f["anio"] or 0) >= int(desde[:4]))
    if cond.startswith("or(molecula.ilike."):
        t = agente.unquote(cond.split("ilike.")[1].split(",")[0]).strip("*").lower()
        return t in f["molecula"].lower() or t in f["molecula_clave"].lower()
    if cond.startswith("atc.like."):
        return (f["atc"] or "").startswith(agente.unquote(cond[len("atc.like."):]).rstrip("*"))
    if cond.startswith("agencia.eq."):
        return f["agencia"] == agente.unquote(cond[len("agencia.eq."):])
    raise AssertionError(f"condición no prevista: {cond}")


@pytest.fixture(autouse=True)
def tabla_falsa(monkeypatch):
    monkeypatch.setattr(agente, "_red_filas", lambda filtros: [f for f in FILAS if all(_cumple(f, c) for c in filtros)])


def test_detalle_molecula_agencias_y_enlace():
    log = LogFalso()
    res = agente.red_de_senales("semaglutid", log=log)
    m = res["moleculas"][0]
    assert m["molecula"] == "Semaglutida" and m["atc"] == "A10BJ06"
    assert m["n_agencias"] >= 2 and "FDA" in m["agencias"]
    assert res["enlace_red"].endswith("?m=Semaglutida")
    assert res["linea_de_tiempo"] and res["linea_de_tiempo"] == sorted(res["linea_de_tiempo"], key=lambda x: x["fecha"], reverse=True)
    assert any(c["molecula"] == "Liraglutida" for c in res["misma_clase_atc"])  # misma clase A10BJ
    assert log.eventos[-1][0] == "red" and log.eventos[-1][1] == "ok"


def test_ranking_ordenado_por_agencias():
    res = agente.red_de_senales(min_agencias=2, log=LogFalso())
    n = [m["n_agencias"] for m in res["ranking"]]
    assert n == sorted(n, reverse=True) and all(x >= 2 for x in n)


def test_filtro_por_agencia_conserva_las_otras_agencias():
    res = agente.red_de_senales(agencia="famhp", min_agencias=1, log=LogFalso())
    assert res["ranking"]
    assert all("FAMHP" in m["agencias"] for m in res["ranking"])
    assert any(len(m["agencias"]) > 1 for m in res["ranking"])  # no se pierden las demás agencias


def test_termino_inexistente_avisa():
    log = LogFalso()
    res = agente.red_de_senales("xyzmolecula", log=log)
    assert res["total"] == 0 and log.eventos[-1][1] == "aviso"


def test_herramienta_registrada_y_despachada():
    nombres = {h["name"] for h in agente.HERRAMIENTAS}
    assert "red_de_senales" in nombres
    res = agente._ejecutar("red_de_senales", {"termino": "tirzepatida"}, LogFalso(), nombres)
    assert res["moleculas"][0]["molecula"] == "Tirzepatida"
