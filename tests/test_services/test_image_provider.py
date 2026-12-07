import base64
import io
import logging
import os
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
from PIL import Image

from src import config
from src.services import image_provider
from src.services.image_provider import (
    ImageProviderError,
    archivar_imagen,
    asset_filename,
    buscar_candidatos_imagen,
    es_placeholder,
    invalidar_cache_imagen,
    listar_imagenes,
    normalizar_nombre_asset,
    regenerar_imagen,
    registrar_ejercicio_sin_imagen,
    resolve_exercise_image,
    resolver_ruta_imagen,
    resumen_ejercicios_sin_imagen,
)


def test_normaliza_nombres_y_archivos():
    assert normalizar_nombre_asset("Press banca", "Pecho") == "pecho__press_banca"
    assert normalizar_nombre_asset("  Sled Push! ") == "sled_push"
    assert asset_filename("Press banca", "Pecho") == "pecho__press_banca.png"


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


def test_mock_provider_aisla_placeholders_y_no_los_reporta_como_cache(tmp_path, monkeypatch):
    assets = tmp_path / "assets"
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(assets))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")

    result = resolve_exercise_image("Wall Balls")
    assert result.source == "mock"
    assert os.path.exists(result.path)
    assert os.path.basename(result.path) == "wall_balls.png"
    assert os.path.dirname(result.path) == os.path.join(str(assets), ".placeholders")
    assert es_placeholder(result.path)
    assert listar_imagenes() == []

    result2 = resolve_exercise_image("Wall Balls")
    assert result2.source == "mock"
    assert result2.path == result.path
    assert listar_imagenes() == []


def test_cache_only_missing_raises(tmp_path, monkeypatch):
    assets = tmp_path / "assets"
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(assets))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "cache_only")

    with pytest.raises(Exception) as exc:
        resolve_exercise_image("Burpees")

    assert "cache_only" in str(exc.value).lower() or "caché" in str(exc.value).lower()


def test_ai_provider_sirve_cache_y_genera_imagen(tmp_path, monkeypatch):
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

    png = io.BytesIO()
    Image.new("RGB", (1024, 1024), "blue").save(png, format="PNG")
    encoded = base64.b64encode(png.getvalue()).decode("ascii")

    def fake_post(*args, **kwargs):
        return httpx.Response(
            200,
            json={"data": [{"b64_json": encoded}]},
            request=httpx.Request("POST", "https://ejemplo.invalid"),
        )

    monkeypatch.setattr(image_provider.httpx, "post", fake_post)
    generado = resolve_exercise_image("Burpees")

    assert generado.source == "ai"
    assert os.path.exists(generado.path)


def test_ai_provider_rechaza_respuesta_sin_imagen(tmp_path, monkeypatch):
    assets = tmp_path / "assets"
    assets.mkdir()
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(assets))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "ai")
    monkeypatch.setattr(config, "IMAGE_API_URL", "https://ejemplo.invalid")
    monkeypatch.setattr(config, "IMAGE_API_KEY", "clave")
    monkeypatch.setattr(config, "IMAGE_MODEL", "modelo")

    def fake_post(*args, **kwargs):
        return httpx.Response(
            200,
            json={"data": []},
            request=httpx.Request("POST", "https://ejemplo.invalid"),
        )

    monkeypatch.setattr(image_provider.httpx, "post", fake_post)

    with pytest.raises(ImageProviderError, match="no devolvió ninguna imagen"):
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
    assert all(r.source == "mock" for r in results)
    assert listar_imagenes() == []
    assert os.listdir(os.path.join(assets, ".placeholders")) == ["box_jump.png"]
    assert usos_lock and set(usos_lock) == {"box_jump.png"}


def test_invalidar_cache_imagen_archiva_en_vez_de_borrar(tmp_path, monkeypatch):
    assets = tmp_path / "assets"
    assets.mkdir()
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(assets))

    assert invalidar_cache_imagen("Sled Push") is False

    Image.new("RGB", (10, 10), "white").save(assets / "sled_push.png")
    assert invalidar_cache_imagen("Sled Push") is True
    assert not (assets / "sled_push.png").exists()
    archivadas = list((assets / ".trash").glob("*_sled_push.png"))
    assert len(archivadas) == 1
    assert listar_imagenes() == []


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
    assert [i.relative for i in listar_imagenes(grupo="Pecho")] == ["pecho__press_banca.png"]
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


def test_resolucion_aproximada_registra_consulta_y_candidato(tmp_path, monkeypatch, caplog):
    assets = tmp_path / "assets"
    assets.mkdir()
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(assets))
    monkeypatch.setattr(config, "IMAGE_FUZZY_MIN_SCORE", 85.0)
    Image.new("RGB", (10, 10), "white").save(assets / "press_banca.png")

    with caplog.at_level(logging.INFO, logger="src.services.image_provider"):
        coincidencia = image_provider.resolver_coincidencia_imagen("press banch")

    assert coincidencia is not None
    assert coincidencia.match == "aproximada"
    assert "Resolución aproximada" in caplog.text
    assert "press banch" in caplog.text
    assert "press_banca.png" in caplog.text


def test_coincidencia_parcial_reduce_confianza_segun_partes_resueltas(tmp_path, monkeypatch):
    assets = tmp_path / "assets"
    assets.mkdir()
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(assets))
    monkeypatch.setattr(config, "IMAGE_FUZZY_MIN_SCORE", 100.0)
    Image.new("RGB", (10, 10), "white").save(assets / "flexiones.png")

    coincidencia = image_provider.resolver_coincidencia_imagen("flexiones y abdominales")

    assert coincidencia is not None
    assert coincidencia.asset.relative == "flexiones.png"
    assert coincidencia.match == "aproximada"
    assert coincidencia.confidence == 50.0


@pytest.mark.parametrize(
    ("consulta", "esperados", "coincidencia_esperada"),
    [
        (
            "biceps polea",
            {
                "biceps__curl_cable_barra_recta_polea_baja.png",
                "biceps__curl_cable_polea_alta.png",
                "biceps__curl_cable_polea_baja.png",
                "biceps__curl_cuerda_polea.png",
            },
            "aproximada",
        ),
        (
            "biceps polea alias",
            {
                "biceps__curl_cable_barra_recta_polea_baja.png",
                "biceps__curl_cable_polea_alta.png",
                "biceps__curl_cable_polea_baja.png",
                "biceps__curl_cuerda_polea.png",
            },
            "aproximada",
        ),
        (
            "concentrado biceps",
            {"biceps__curl_concentrado_mancuernas.png"},
            "aproximada",
        ),
        (
            "curl concentrado",
            {"biceps__curl_concentrado_mancuernas.png"},
            "aproximada",
        ),
        (
            "predicador",
            {"biceps__curl_predicador_barra_z.png"},
            "alias",
        ),
        ("sentadilla", None, None),
        (
            "curl",
            {
                "biceps__curl_barra_z.png",
                "biceps__curl_cable_barra_recta_polea_baja.png",
                "biceps__curl_cable_polea_alta.png",
                "biceps__curl_cable_polea_baja.png",
                "biceps__curl_concentrado_mancuernas.png",
                "biceps__curl_cuerda_polea.png",
                "biceps__curl_inclinado_mancuernas.png",
                "biceps__curl_predicador_barra_z.png",
            },
            "aproximada",
        ),
    ],
)
def test_consultas_biceps_resuelven_con_cobertura_completa(
    tmp_path, monkeypatch, consulta, esperados, coincidencia_esperada
):
    assets = tmp_path / "assets"
    assets.mkdir()
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(assets))
    monkeypatch.setattr(config, "IMAGE_FUZZY_MIN_SCORE", 85.0)
    aliases = tmp_path / "aliases.json"
    aliases.write_text(
        '{"predicador": "biceps__curl_predicador_barra_z", "biceps polea alias": "biceps polea"}',
        encoding="utf-8",
    )
    monkeypatch.setattr(config, "RUTA_ALIASES_IMAGENES", str(aliases))

    nombres = [
        "biceps__curl_barra_z.png",
        "biceps__curl_cable_barra_recta_polea_baja.png",
        "biceps__curl_cable_polea_alta.png",
        "biceps__curl_cable_polea_baja.png",
        "biceps__curl_concentrado_mancuernas.png",
        "biceps__curl_cuerda_polea.png",
        "biceps__curl_inclinado_mancuernas.png",
        "biceps__curl_predicador_barra_z.png",
    ]
    for nombre in nombres:
        Image.new("RGB", (10, 10), "white").save(assets / nombre)

    coincidencia = image_provider.resolver_coincidencia_imagen(consulta)

    if esperados is None:
        assert coincidencia is None
        return
    assert coincidencia is not None
    assert coincidencia.asset.relative in esperados
    assert coincidencia.match == coincidencia_esperada


def test_alias_se_comprueba_una_sola_vez_dentro_del_ttl(tmp_path, monkeypatch):
    aliases = tmp_path / "aliases.json"
    aliases.write_text('{"abc": "def"}', encoding="utf-8")
    monkeypatch.setattr(config, "RUTA_ALIASES_IMAGENES", str(aliases))
    real_stat = os.stat
    llamadas = []

    def contar(path, *args, **kwargs):
        if str(path) == str(aliases):
            llamadas.append(path)
        return real_stat(path, *args, **kwargs)

    monkeypatch.setattr(image_provider.os, "stat", contar)

    for _ in range(50):
        assert image_provider._cargar_alias()["abc"] == "def"

    assert len(llamadas) == 1


def test_tokens_con_alias_se_cachean_y_siguen_a_los_alias(tmp_path, monkeypatch):
    aliases = tmp_path / "aliases.json"
    aliases.write_text('{"foo": "bar"}', encoding="utf-8")
    monkeypatch.setattr(config, "RUTA_ALIASES_IMAGENES", str(aliases))
    monkeypatch.setattr(image_provider, "_ALIAS_TTL_SEGUNDOS", 0.0)

    primero = image_provider._tokens_con_alias("foo_x")
    assert primero == {"bar", "x"}
    assert image_provider._tokens_con_alias("foo_x") is primero

    aliases.write_text('{"foo": "baz"}', encoding="utf-8")
    mtime = os.stat(aliases).st_mtime_ns + 10**9
    os.utime(aliases, ns=(mtime, mtime))

    assert image_provider._tokens_con_alias("foo_x") == {"baz", "x"}


def test_invalidar_cache_imagen_solo_exacto(tmp_path, monkeypatch):
    assets = tmp_path / "assets"
    assets.mkdir()
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(assets))

    Image.new("RGB", (10, 10), "white").save(assets / "press_banca.png")

    assert invalidar_cache_imagen("press banch") is False
    assert (assets / "press_banca.png").exists()
    assert invalidar_cache_imagen("press banca") is True
    assert not (assets / "press_banca.png").exists()


def test_regenerar_imagen_no_sobrescribe_una_imagen_real(tmp_path, monkeypatch):
    assets = tmp_path / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(assets))

    original = assets / "pecho__press_banca.png"
    Image.new("RGB", (10, 10), "green").save(original)
    contenido = original.read_bytes()

    with pytest.raises(ImageProviderError, match="no es un placeholder"):
        regenerar_imagen("Pecho Press Banca")

    assert original.read_bytes() == contenido
    assert not (assets / ".trash").exists()


def test_regenerar_imagen_actualiza_placeholder_aislado(tmp_path, monkeypatch):
    assets = tmp_path / "assets"
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(assets))

    primero = resolve_exercise_image("Pecho Press Banca")
    assert primero.source == "mock"
    assert es_placeholder(primero.path)

    resultado = regenerar_imagen("Pecho Press Banca")

    assert resultado.path == primero.path
    assert resultado.source == "mock"
    assert es_placeholder(resultado.path)
    assert listar_imagenes() == []


def test_regenerar_imagen_retira_placeholder_antiguo_de_la_raiz(tmp_path, monkeypatch):
    assets = tmp_path / "assets"
    assets.mkdir()
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(assets))

    legado = assets / "pecho__press_banca.png"
    image_provider._atomic_save(Image.new("RGB", (10, 10), "white"), str(legado), placeholder=True)

    resultado = regenerar_imagen("Pecho Press Banca")

    assert os.path.dirname(resultado.path) == os.path.join(str(assets), ".placeholders")
    assert es_placeholder(resultado.path)
    assert not legado.exists()
    assert listar_imagenes() == []
    assert len(list((assets / ".trash").glob("*_pecho__press_banca.png"))) == 1


def test_archivar_imagen_mueve_a_carpeta_oculta(tmp_path, monkeypatch):
    assets = tmp_path / "assets"
    assets.mkdir()
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(assets))
    original = assets / "sentadilla.png"
    Image.new("RGB", (10, 10), "white").save(original)

    destino = archivar_imagen(str(original))

    assert not original.exists()
    assert os.path.exists(destino)
    assert os.path.dirname(destino) == str(assets / ".trash")
    assert listar_imagenes() == []


def test_es_placeholder_distingue_png_real_y_archivo_invalido(tmp_path):
    real = tmp_path / "real.png"
    placeholder = tmp_path / "placeholder.png"
    roto = tmp_path / "roto.png"
    Image.new("RGB", (10, 10), "white").save(real)
    image_provider._atomic_save(
        Image.new("RGB", (10, 10), "white"), str(placeholder), placeholder=True
    )
    roto.write_bytes(b"no es un png")

    assert es_placeholder(str(real)) is False
    assert es_placeholder(str(placeholder)) is True
    assert es_placeholder(str(roto)) is False
    assert es_placeholder(str(tmp_path / "no-existe.png")) is False


def test_registra_y_resume_ejercicios_sin_imagen(tmp_path, monkeypatch):
    monkeypatch.setattr(
        config,
        "RUTA_EJERCICIOS_SIN_IMAGEN",
        str(tmp_path / "data" / "ejercicios_sin_imagen.jsonl"),
    )
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path / "assets"))
    registrar_ejercicio_sin_imagen(
        "sentadilla búlgara", grupo="piernas", contexto="entreno", usuario=123
    )
    registrar_ejercicio_sin_imagen(
        "sentadilla búlgara", grupo="piernas", contexto="corrección", usuario=123
    )
    registrar_ejercicio_sin_imagen("press banca", contexto="entreno")

    total, items = resumen_ejercicios_sin_imagen(limite=10)
    archivo = tmp_path / "data" / "ejercicios_sin_imagen.jsonl"

    assert total == 2
    assert archivo.exists()
    assert len(archivo.read_text(encoding="utf-8").splitlines()) == 3
    bulgara = next(item for item in items if item["ejercicio"] == "sentadilla búlgara")
    assert bulgara["grupo"] == "piernas"
    assert bulgara["veces"] == 2


def test_resumen_descarta_ejercicios_que_ya_tienen_imagen(tmp_path, monkeypatch):
    assets = tmp_path / "assets"
    assets.mkdir()
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(assets))
    monkeypatch.setattr(config, "IMAGE_FUZZY_MIN_SCORE", 85.0)
    registrar_ejercicio_sin_imagen("press banca")
    registrar_ejercicio_sin_imagen("sentadilla búlgara")
    registrar_ejercicio_sin_imagen("press banch")

    Image.new("RGB", (10, 10), "white").save(assets / "pecho__press_banca.png")
    image_provider.invalidar_indice_listado()
    total, items = resumen_ejercicios_sin_imagen(limite=10)

    assert total == 2
    assert {item["ejercicio"] for item in items} == {
        "sentadilla búlgara",
        "press banch",
    }


def test_registro_sin_imagen_se_compacta_al_superar_el_limite(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path / "assets"))
    monkeypatch.setattr(image_provider, "_MAX_BYTES_REGISTRO", 200)

    for _ in range(10):
        registrar_ejercicio_sin_imagen("sentadilla búlgara", usuario=1)

    total, items = resumen_ejercicios_sin_imagen(limite=10)
    lineas = (
        (tmp_path / "data" / "ejercicios_sin_imagen.jsonl").read_text(encoding="utf-8").splitlines()
    )

    assert total == 1
    assert items[0]["veces"] == 10
    assert len(lineas) <= 2


def test_resolve_exercise_image_registra_ausencia_real(tmp_path, monkeypatch):
    assets = tmp_path / "assets"
    registro = tmp_path / "data" / "ejercicios_sin_imagen.jsonl"
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(assets))
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_SIN_IMAGEN", str(registro))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")

    resolve_exercise_image("Ejercicio inventado", contexto="test", usuario=99)

    lineas = registro.read_text(encoding="utf-8").splitlines()
    assert len(lineas) == 1
    assert "Ejercicio inventado" in lineas[0]
    assert '"usuario": "99"' in lineas[0]


def test_regenerar_imagen_fallida_conserva_el_placeholder(tmp_path, monkeypatch):
    assets = tmp_path / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(assets))

    original = assets / "pecho__press_banca.png"
    image_provider._atomic_save(
        Image.new("RGB", (10, 10), "white"), str(original), placeholder=True
    )
    contenido = original.read_bytes()

    def fallar(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(image_provider, "generate_mock_exercise_image", fallar)

    with pytest.raises(RuntimeError, match="boom"):
        regenerar_imagen("Pecho Press Banca")

    assert original.read_bytes() == contenido
    assert es_placeholder(str(original))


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
