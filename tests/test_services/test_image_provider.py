import os
from concurrent.futures import ThreadPoolExecutor

from PIL import Image

from src import config
from src.services.image_provider import (
    exercise_filename,
    normalize_exercise_name,
    resolve_exercise_image,
)


def test_normalize_exercise_name():
    assert normalize_exercise_name("  Sled Push  ") == "sled_push"
    assert normalize_exercise_name("Wall Balls!") == "wall_balls"
    assert exercise_filename("Sled Push") == "sled_push.png"


def test_resolve_uses_local_cache_first(tmp_path, monkeypatch):
    assets = tmp_path / "assets"
    assets.mkdir()
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(assets))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")

    cached = assets / "sled_push.png"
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

    try:
        resolve_exercise_image("Burpees")
        assert False, "Expected error"
    except Exception as exc:
        assert "cache_only" in str(exc).lower() or "caché" in str(exc).lower()


def test_concurrent_mock_generation_creates_single_file(tmp_path, monkeypatch):
    assets = tmp_path / "assets"
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(assets))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")

    with ThreadPoolExecutor(max_workers=4) as ex:
        results = list(ex.map(lambda _: resolve_exercise_image("Box Jump"), range(6)))

    assert all(os.path.exists(r.path) for r in results)
    files = [p for p in os.listdir(assets) if p.endswith(".png")]
    assert files == ["box_jump.png"]
