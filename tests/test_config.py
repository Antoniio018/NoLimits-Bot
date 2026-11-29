import logging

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


def test_configuracion_ai_avisa_de_solo_cache_sin_secretos(monkeypatch, caplog):
    _config_valida(monkeypatch)
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "ai")
    monkeypatch.setattr(config, "IMAGE_API_URL", "")
    monkeypatch.setattr(config, "IMAGE_API_KEY", "clave-oculta")
    monkeypatch.setattr(config, "IMAGE_MODEL", "")

    with caplog.at_level(logging.WARNING):
        config.validar_configuracion()

    assert "solo imágenes en caché" in caplog.text
    assert "IMAGE_API_URL" in caplog.text
    assert "clave-oculta" not in caplog.text


def test_palette_se_resuelve_desde_config_no_desde_entorno(monkeypatch):
    from src import club_palette

    monkeypatch.setattr(config, "CLUB_PALETTE", "black_dominant")
    monkeypatch.setenv("CLUB_PALETTE", "yellow_accent")

    assert club_palette.get_palette().name == "black_dominant"


def test_configurar_logging_tolera_directorio_de_logs_invalido(tmp_path, monkeypatch):
    ruta = tmp_path / "logs"
    ruta.write_text("no es una carpeta", encoding="utf-8")
    monkeypatch.setattr(config, "_log_configured", False)
    monkeypatch.setattr(config, "LOG_DIR", str(ruta))

    config.configurar_logging()

    assert config._log_configured is True
