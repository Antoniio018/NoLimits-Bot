import os
from concurrent.futures import ThreadPoolExecutor

import pytest
from PIL import Image

from src import config
from src.services import image_provider
from src.services.image_provider import (
    asset_filename,
    buscar_candidatos_imagen,
    ImageProviderError,
    exercise_filename,
    invalidar_cache_imagen,
    listar_imagenes,
    normalizar_nombre_asset,
    normalize_exercise_name,
    regenerar_imagen,
    resolver_ruta_imagen,
    resolve_exercise_image,
)


def test_normaliza_nombres_y_archivos():
    assert normalize_exercise_name("  Sled Push  ") == "sled_push"
    assert normalize_exercise_name("Wall Balls!") == "wall_balls"
    assert normalizar_nombre_asset("Press banca", "Pecho") == "pecho__press_banca"
    assert normalizar_nombre_asset("  Sled Push! ") == "sled_push"
    assert asset_filename("Press banca", "Pecho") == "pecho__press_banca.png"
    assert exercise_filename("Sled Push") == "sled_push.png"
    assert exercise_filename("Press banca", "Pecho") == "pecho__press_banca.png"


def test_resolve_uses_local_cache_before_provider(tmp_path, monkeypatch):
    assets = tmp_path / "assets"
    assets.mkdir()
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(assets))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")
    monkeypatch.setattr(
        image_provider,
        "get_image_provider",
        lambda mode=None: pytest.fail("El proveedor no debió invocarse"),
    )

    cached = assets / "pecho__sled_push.png"
    Image.new("RGB", (10, 10), "white").save(cached)

    result = resolve_exercise_image("Sled Push")

    assert result.source == "cache"
    assert os.path.abspath(result.path) == os.path.abspath(str(cached))


def test_mock_provider_generates_and_caches(tmp_path, monkeypatch):
    assets = tmp_path / "assets"
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(assets))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")

    result = resolve_exercise_image("Wall Balls")
    assert result.source == "mock"
    assert os.path.exists(result.path)
    assert os.path.basename(result.path) == "wall_balls.png"

    result2 = resolve_exercise_image("Wall Balls")
    assert result2.source == "cache"


def test_cache_only_missing_raises(tmp_path, monkeypatch):
    assets = tmp_path / "assets"
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(assets))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "cache_only")

    with pytest.raises(Exception) as exc:
        resolve_exercise_image("Burpees")

    assert "cache_only" in str(exc.value).lower() or "caché" in str(exc.value).lower()


def test_ai_provider_sirve_cache_y_rechaza_generacion(tmp_path, monkeypatch):
    assets = tmp_path / "assets"
    assets.mkdir()
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(assets))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "ai")
    monkeypatch.setattr(config, "IMAGE_API_URL", "https://ejemplo.invalid")
    monkeypatch.setattr(config, "IMAGE_API_KEY", "clave-oculta")
    monkeypatch.setattr(config, "IMAGE_MODEL", "modelo")
    cached = assets / "pecho__sled_push.png"
    Image.new("RGB", (10, 10), "white").save(cached)

    assert resolve_exercise_image("Sled Push").source == "cache"

    with pytest.raises(ImageProviderError, match="no tiene proveedor integrado"):
        resolve_exercise_image("Burpees")


def test_concurrent_mock_generation_creates_single_file(tmp_path, monkeypatch):
    assets = tmp_path / "assets"
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(assets))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")

    real_lock_for = image_provider._lock_for
    usos_lock: list[str] = []

    def lock_for(path):
        usos_lock.append(os.path.basename(path))
        return real_lock_for(path)

    monkeypatch.setattr(image_provider, "_lock_for", lock_for)

    with ThreadPoolExecutor(max_workers=4) as ex:
        results = list(ex.map(lambda _: resolve_exercise_image("Box Jump"), range(6)))

    assert all(os.path.exists(r.path) for r in results)
    assert [p for p in os.listdir(assets) if p.endswith(".png")] == ["box_jump.png"]
    assert usos_lock and set(usos_lock) == {"box_jump.png"}


def test_invalidar_cache_imagen(tmp_path, monkeypatch):
    assets = tmp_path / "assets"
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(assets))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")

    assert invalidar_cache_imagen("Sled Push") is False

    resolve_exercise_image("Sled Push")
    assert (assets / "sled_push.png").exists()
    assert invalidar_cache_imagen("Sled Push") is True
    assert not (assets / "sled_push.png").exists()


def test_resuelve_grupo_en_carpeta_plana(tmp_path, monkeypatch):
    assets = tmp_path / "assets"
    assets.mkdir()
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(assets))

    imagen = assets / "pecho__press_banca.png"
    Image.new("RGB", (10, 10), "white").save(imagen)

    con_grupo = resolver_ruta_imagen("Pecho Press Banca")
    assert con_grupo is not None
    assert con_grupo.path == str(imagen)
    assert con_grupo.group == "pecho"
    assert con_grupo.exercise_slug == "press_banca"

    sin_grupo = resolver_ruta_imagen("Press Banca")
    assert sin_grupo is not None
    assert sin_grupo.path == str(imagen)


def test_listar_imagenes_filtra_por_grupo_y_ignora_webp(tmp_path, monkeypatch):
    assets = tmp_path / "assets"
    assets.mkdir()
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(assets))

    Image.new("RGB", (10, 10), "white").save(assets / "pecho__press_banca.png")
    Image.new("RGB", (10, 10), "white").save(assets / "espalda__remo.png")
    Image.new("RGB", (10, 10), "white").save(assets / "sentadilla.png")
    Image.new("RGB", (10, 10), "white").save(assets / "bici.webp")
    archivo = assets / "webp"
    archivo.mkdir()
    Image.new("RGB", (10, 10), "white").save(archivo / "espalda__remo.webp")
    legacy = assets / "pecho"
    legacy.mkdir()
    Image.new("RGB", (10, 10), "white").save(legacy / "antiguo.png")

    imagenes = listar_imagenes()
    assert [i.relative for i in imagenes] == [
        "espalda__remo.png",
        "pecho__press_banca.png",
        "sentadilla.png",
    ]
    assert all(i.extension == ".png" for i in imagenes)
    assert [i.relative for i in listar_imagenes(grupo="Pecho")] == [
        "pecho__press_banca.png"
    ]
    assert all("/" not in i.relative for i in imagenes)


def test_busca_por_palabras_clave_y_fuzzy(tmp_path, monkeypatch):
    assets = tmp_path / "assets"
    assets.mkdir()
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(assets))

    Image.new("RGB", (10, 10), "white").save(assets / "pecho__press_banca.png")
    Image.new("RGB", (10, 10), "white").save(assets / "press_banca.png")

    por_keywords = resolver_ruta_imagen("banca pecho press")
    assert por_keywords is not None
    assert os.path.basename(por_keywords.path) == "pecho__press_banca.png"

    candidatos = buscar_candidatos_imagen("press banca", limite=3)
    assert [i.relative for i in candidatos] == [
        "press_banca.png",
        "pecho__press_banca.png",
    ]

    por_fuzzy = resolver_ruta_imagen("press banch")
    assert por_fuzzy is not None
    assert os.path.basename(por_fuzzy.path) == "press_banca.png"


def test_invalidar_cache_imagen_solo_exacto(tmp_path, monkeypatch):
    assets = tmp_path / "assets"
    assets.mkdir()
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(assets))

    Image.new("RGB", (10, 10), "white").save(assets / "press_banca.png")

    assert invalidar_cache_imagen("press banch") is False
    assert (assets / "press_banca.png").exists()
    assert invalidar_cache_imagen("press banca") is True
    assert not (assets / "press_banca.png").exists()


def test_regenerar_imagen_mantiene_nombre_plano(tmp_path, monkeypatch):
    assets = tmp_path / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(assets))

    original = assets / "pecho__press_banca.png"
    original.write_bytes(b"viejo")

    resultado = regenerar_imagen("Pecho Press Banca")

    assert resultado.path == str(original)
    assert resultado.source == "mock"
    assert original.exists()
    assert original.read_bytes() != b"viejo"
    assert not list(assets.glob("*.webp"))


def test_regenerar_imagen_fallida_conserva_la_original(tmp_path, monkeypatch):
    assets = tmp_path / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(assets))

    original = assets / "pecho__press_banca.png"
    original.write_bytes(b"viejo")

    def fallar(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(image_provider, "generate_mock_exercise_image", fallar)

    with pytest.raises(RuntimeError, match="boom"):
        regenerar_imagen("Pecho Press Banca")

    assert original.read_bytes() == b"viejo"


def test_atomic_save_limpia_temporal_si_falla(tmp_path):
    destino = tmp_path / "destino.png"

    class ImagenQueFalla:
        def save(self, ruta, format=None):
            with open(ruta, "wb") as archivo:
                archivo.write(b"parcial")
            raise RuntimeError("boom")

    with pytest.raises(RuntimeError, match="boom"):
        image_provider._atomic_save(ImagenQueFalla(), str(destino))

    assert not destino.exists()
    assert not list(tmp_path.glob("*.tmp"))


def test_listar_imagenes_ignora_entradas_inaccesibles(tmp_path, monkeypatch):
    from contextlib import nullcontext

    assets = tmp_path / "assets"
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(assets))

    class EntradaInaccesible:
        name = "roto.png"
        path = str(assets / "roto.png")

        def is_file(self):
            raise OSError("boom")

    monkeypatch.setattr(
        image_provider.os,
        "scandir",
        lambda root: nullcontext([EntradaInaccesible()]),
    )

    assert listar_imagenes() == []
