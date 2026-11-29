import pytest

from src import config


def _config_valida(monkeypatch):
    monkeypatch.setattr(config, "USUARIOS_AUTORIZADOS", [1])
    monkeypatch.setattr(config, "USUARIOS_ADMIN", [])
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")
    monkeypatch.setattr(config, "IMAGE_FUZZY_MIN_SCORE", 85.0)
    monkeypatch.setattr(config, "CLUB_PALETTE", "yellow_accent")


def test_configuracion_valida_no_falla(monkeypatch):
    _config_valida(monkeypatch)

    config.validar_configuracion()


def test_configuracion_sin_usuarios_falla(monkeypatch):
    _config_valida(monkeypatch)
    monkeypatch.setattr(config, "USUARIOS_AUTORIZADOS", [])
    monkeypatch.setattr(config, "USUARIOS_ADMIN", [])

    with pytest.raises(RuntimeError, match="USUARIOS_AUTORIZADOS"):
        config.validar_configuracion()


def test_configuracion_con_modo_desconocido_falla(monkeypatch):
    _config_valida(monkeypatch)
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "otro")

    with pytest.raises(RuntimeError, match="IMAGE_PROVIDER_MODE"):
        config.validar_configuracion()


def test_configuracion_con_umbral_fuera_de_rango_falla(monkeypatch):
    _config_valida(monkeypatch)
    monkeypatch.setattr(config, "IMAGE_FUZZY_MIN_SCORE", 150.0)

    with pytest.raises(RuntimeError, match="IMAGE_FUZZY_MIN_SCORE"):
        config.validar_configuracion()


def test_configuracion_con_paleta_desconocida_falla(monkeypatch):
    _config_valida(monkeypatch)
    monkeypatch.setattr(config, "CLUB_PALETTE", "inexistente")

    with pytest.raises(RuntimeError, match="CLUB_PALETTE"):
        config.validar_configuracion()


def test_configurar_logging_tolera_directorio_de_logs_invalido(tmp_path, monkeypatch):
    ruta = tmp_path / "logs"
    ruta.write_text("no es una carpeta", encoding="utf-8")
    monkeypatch.setattr(config, "_log_configured", False)
    monkeypatch.setattr(config, "LOG_DIR", str(ruta))

    config.configurar_logging()

    assert config._log_configured is True
