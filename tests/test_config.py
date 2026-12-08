import logging

import pytest

from src import config


def _config_valida(monkeypatch):
    monkeypatch.setattr(config, "USUARIOS_AUTORIZADOS", [1])
    monkeypatch.setattr(config, "USUARIOS_ADMIN", [])
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")
    monkeypatch.setattr(config, "IMAGE_FUZZY_MIN_SCORE", 85.0)
    monkeypatch.setattr(config, "CLUB_PALETTE", "yellow_accent")


def test_parsear_ids_factoriza_variables_y_rechaza_invalidos(monkeypatch):
    monkeypatch.setenv("USUARIOS_PRUEBA", "123, abc, 456,,")

    assert config._parsear_ids("USUARIOS_PRUEBA") == [123, 456]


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


def test_configuracion_ai_requiere_credenciales_sin_incluirlas(monkeypatch):
    _config_valida(monkeypatch)
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "ai")
    monkeypatch.setattr(config, "IMAGE_API_URL", "")
    monkeypatch.setattr(config, "IMAGE_API_KEY", "clave-oculta")
    monkeypatch.setattr(config, "IMAGE_MODEL", "")

    with pytest.raises(RuntimeError, match="IMAGE_PROVIDER_MODE=ai requiere") as exc:
        config.validar_configuracion()

    mensaje = str(exc.value)
    assert "IMAGE_API_URL" in mensaje
    assert "IMAGE_MODEL" in mensaje
    assert "clave-oculta" not in mensaje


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


def test_configurar_logging_silencia_httpx_y_httpcore(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "_log_configured", False)
    monkeypatch.setattr(config, "LOG_DIR", str(tmp_path / "logs"))
    logging.getLogger("httpx").setLevel(logging.INFO)
    logging.getLogger("httpcore").setLevel(logging.INFO)

    config.configurar_logging()

    assert logging.getLogger("httpx").level == logging.WARNING
    assert logging.getLogger("httpcore").level == logging.WARNING


def test_filtro_oculta_token_en_mensaje_y_argumentos():
    token = "123456789:ABCdefGHIjklMNOpqrsTUVwxyz123456789"
    filtro = config._OcultarTokenFilter(token)
    registro = logging.LogRecord(
        "httpx",
        logging.INFO,
        __file__,
        1,
        "HTTP Request: POST https://api.telegram.org/bot%s/getUpdates",
        (token,),
        None,
    )

    assert filtro.filter(registro) is True
    assert token not in registro.getMessage()
    assert "***" in registro.getMessage()


def test_filtro_no_rompe_mensajes_sin_token_o_con_placeholder():
    for token in ("", "PON_AQUI_TU_TOKEN", "otro-token"):
        filtro = config._OcultarTokenFilter(token)
        registro = logging.LogRecord(
            "bot",
            logging.INFO,
            __file__,
            1,
            "Mensaje con %s",
            ("valor",),
            None,
        )

        assert filtro.filter(registro) is True
        assert registro.getMessage() == "Mensaje con valor"


def test_configurar_logging_aplica_filtro_a_handlers(tmp_path, monkeypatch):
    token = "123456789:ABCdefGHIjklMNOpqrsTUVwxyz123456789"
    ruta_logs = tmp_path / "logs"
    monkeypatch.setattr(config, "_log_configured", False)
    monkeypatch.setattr(config, "LOG_DIR", str(ruta_logs))
    monkeypatch.setattr(config, "TOKEN", token)

    root = logging.getLogger()
    manejadores_previos = list(root.handlers)
    nivel_previo = root.level
    for handler in manejadores_previos:
        root.removeHandler(handler)
    try:
        config.configurar_logging()
        logging.getLogger("seguridad").info("Token: %s", token)
        for handler in root.handlers:
            handler.flush()
        contenido = (ruta_logs / "bot.log").read_text(encoding="utf-8")
    finally:
        for handler in list(root.handlers):
            root.removeHandler(handler)
            handler.close()
        root.setLevel(nivel_previo)
        for handler in manejadores_previos:
            root.addHandler(handler)
        monkeypatch.setattr(config, "_log_configured", False)

    assert token not in contenido
    assert "Token: ***" in contenido


def test_formatter_oculta_token_en_traceback(tmp_path, monkeypatch):
    token = "123456789:ABCdefGHIjklMNOpqrsTUVwxyz123456789"
    ruta_logs = tmp_path / "logs"
    monkeypatch.setattr(config, "_log_configured", False)
    monkeypatch.setattr(config, "LOG_DIR", str(ruta_logs))
    monkeypatch.setattr(config, "TOKEN", token)

    root = logging.getLogger()
    manejadores_previos = list(root.handlers)
    nivel_previo = root.level
    for handler in manejadores_previos:
        root.removeHandler(handler)
    try:
        config.configurar_logging()
        try:
            raise RuntimeError(f"Fallo con https://api.telegram.org/bot{token}/getUpdates")
        except RuntimeError:
            logging.getLogger("seguridad").exception("Error de red")
        for handler in root.handlers:
            handler.flush()
        contenido = (ruta_logs / "bot.log").read_text(encoding="utf-8")
    finally:
        for handler in list(root.handlers):
            root.removeHandler(handler)
            handler.close()
        root.setLevel(nivel_previo)
        for handler in manejadores_previos:
            root.addHandler(handler)
        monkeypatch.setattr(config, "_log_configured", False)

    assert token not in contenido
    assert "***" in contenido


def test_formatter_no_altera_sin_token_o_con_placeholder():
    for token in ("", "PON_AQUI_TU_TOKEN"):
        formatter = config._OcultarTokenFormatter("%(levelname)s - %(message)s", token=token)
        registro = logging.LogRecord(
            "bot",
            logging.INFO,
            __file__,
            1,
            "Mensaje con %s",
            ("valor",),
            None,
        )

        assert formatter.format(registro) == "INFO - Mensaje con valor"
