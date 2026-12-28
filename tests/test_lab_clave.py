"""La clave de lectura de Conkosafe LAB, contra un servidor local que responde como su middleware.js."""
import http.server
import json
import threading

import pytest

import agente

CLAVE = "k" * 40


@pytest.fixture
def lab(monkeypatch):
    vistas = []

    class Lab(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            clave = self.headers.get("X-Lab-Lectura")
            vistas.append((self.path, clave))
            if self.path == "/data/mudada.json":
                self.send_response(302)
                self.send_header("Location", "/data/otro-servidor.json")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            cuerpo = json.dumps({"ok": clave == CLAVE}).encode()
            self.send_response(200 if clave == CLAVE else 401)
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Lab)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    real = agente.requests.get
    # LAB_URL sigue siendo https (requisito para enviar la clave); solo se desvía la conexión al servidor local
    monkeypatch.setattr(agente, "LAB_URL", "https://lab.example")
    monkeypatch.setattr(agente.requests, "get", lambda url, **k: real(
        url.replace("https://lab.example", f"http://127.0.0.1:{srv.server_port}"), **k))
    yield vistas
    srv.shutdown()


def test_envia_la_clave_y_lee(lab, monkeypatch):
    monkeypatch.setattr(agente, "LAB_CLAVE", CLAVE)
    datos, sha = agente._lab_get("index.json")
    assert datos == {"ok": True} and len(sha) == 64
    assert lab == [("/data/index.json", CLAVE)]


@pytest.mark.parametrize("clave,mensaje", [("", "falta el secreto"), ("corta", "falta el secreto"),
                                           ("x" * 20 + "\n" + "x" * 20, "falta el secreto"), ("z" * 40, "rechazó la clave")])
def test_clave_ausente_o_erronea_explica_que_hacer_sin_mostrarla(lab, monkeypatch, clave, mensaje):
    monkeypatch.setattr(agente, "LAB_CLAVE", clave)
    agente._CACHE_LAB.clear()
    r = agente.leer_corrida_lab("HEP-CKS101-001.json", "resumen", log=lambda *a, **k: None)
    assert mensaje in r["error"] and "LAB_LECTURA_CLAVE" in r["error"]
    assert not clave or clave not in r["error"]


def test_no_sigue_redirecciones_con_la_clave(lab, monkeypatch):
    monkeypatch.setattr(agente, "LAB_CLAVE", CLAVE)
    with pytest.raises(ValueError, match="redirección"):
        agente._lab_get("mudada.json")
    assert [ruta for ruta, _ in lab] == ["/data/mudada.json"]


def test_no_envia_la_clave_sin_https(lab, monkeypatch):
    monkeypatch.setattr(agente, "LAB_CLAVE", CLAVE)
    real = agente.requests.get
    monkeypatch.setattr(agente, "LAB_URL", "http://lab.example")
    monkeypatch.setattr(agente.requests, "get", lambda url, **k: real(url.replace("http://", "https://"), **k))
    with pytest.raises(ValueError, match="falta el secreto"):
        agente._lab_get("index.json")
    assert lab == [("/data/index.json", None)]
