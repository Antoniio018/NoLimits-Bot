from PIL import ImageFont

from src import config
from src.utils.fonts import load_font


def test_load_font_cachea_misma_instancia():
    load_font.cache_clear()

    primera = load_font(24)
    segunda = load_font(24)

    assert primera is segunda


def test_load_font_funciona_sin_fuentes_del_sistema(monkeypatch):
    load_font.cache_clear()
    monkeypatch.setattr(config, "RUTA_FUENTE_CLUB", "ruta/inexistente.ttf")

    original_truetype = ImageFont.truetype

    def truetype_sin_sistema(candidate, *args, **kwargs):
        if str(candidate).endswith("DejaVuSans.ttf") and "assets" in str(candidate):
            return original_truetype(candidate, *args, **kwargs)
        raise OSError("fuente no disponible")

    monkeypatch.setattr(ImageFont, "truetype", truetype_sin_sistema)

    fuente = load_font(32)

    assert fuente is not None
    assert fuente.getbbox("Texto")
