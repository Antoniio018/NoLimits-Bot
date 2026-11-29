import os
import time

from src import config
from src.health import latido_vigente, main


def test_latido_reciente_es_vigente(tmp_path):
    ruta = tmp_path / "heartbeat"
    ruta.write_text(str(time.time()), encoding="utf-8")

    assert latido_vigente(str(ruta), max_edad=120)


def test_latido_antiguo_no_es_vigente(tmp_path):
    ruta = tmp_path / "heartbeat"
    ruta.write_text(str(time.time()), encoding="utf-8")
    antiguo = time.time() - 300
    os.utime(ruta, (antiguo, antiguo))

    assert not latido_vigente(str(ruta), max_edad=120)


def test_latido_inexistente_no_es_vigente(tmp_path):
    assert not latido_vigente(str(tmp_path / "no-existe"), max_edad=120)


def test_main_usa_ruta_configurada(tmp_path, monkeypatch):
    ruta = tmp_path / "heartbeat"
    ruta.write_text(str(time.time()), encoding="utf-8")
    monkeypatch.setattr(config, "RUTA_LATIDO", str(ruta))

    assert main() == 0


def test_main_devuelve_error_si_latido_es_antiguo(tmp_path, monkeypatch):
    ruta = tmp_path / "heartbeat"
    ruta.write_text(str(time.time()), encoding="utf-8")
    antiguo = time.time() - 300
    os.utime(ruta, (antiguo, antiguo))
    monkeypatch.setattr(config, "RUTA_LATIDO", str(ruta))

    assert main() == 1
