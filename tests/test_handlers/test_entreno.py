import asyncio
import os
from unittest.mock import AsyncMock, MagicMock

import pytest
from PIL import Image
from telegram.error import TimedOut
from telegram.ext import ConversationHandler

from tests.conftest import (
    make_fake_context,
    make_fake_message,
    make_fake_query,
    make_fake_update,
    make_fake_user,
)


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("/entreno 4x8 sentadilla", "4x8 sentadilla"),
        ("/entreno@NoLimitsBot 4x8 sentadilla", "4x8 sentadilla"),
        ("/ENTRENO   4x8 sentadilla  ", "4x8 sentadilla"),
        (
            "/entreno\nCalentamiento: 10 min bici\nPrincipal: 4x8 sentadilla",
            "Calentamiento: 10 min bici\nPrincipal: 4x8 sentadilla",
        ),
        ("/entreno", ""),
        ("/entreno@NoLimitsBot", ""),
    ],
)
def test_extraer_prompt_usa_el_texto_del_mensaje(texto, esperado):
    from src.handlers.entreno import _extraer_prompt

    msg = make_fake_message()
    msg.text = texto
    update = make_fake_update(msg=msg, user=make_fake_user())
    context = make_fake_context()
    context.args = ["ignorado"]

    assert _extraer_prompt(update, context) == esperado


def test_extraer_prompt_cae_a_args_si_no_es_el_comando():
    from src.handlers.entreno import _extraer_prompt

    msg = make_fake_message()
    msg.text = "🤖 Generar entrenamiento"
    update = make_fake_update(msg=msg, user=make_fake_user())
    context = make_fake_context()
    context.args = ["4x8", "sentadilla"]

    assert _extraer_prompt(update, context) == "4x8 sentadilla"


@pytest.mark.parametrize(
    ("relative", "etiqueta"),
    [
        ("pecho__flexiones.png", "pecho__flexiones.png"),
        ("flexiones.png", "pecho/flexiones.png"),
    ],
)
def test_texto_opciones_no_duplica_grupo_del_nombre_de_asset(relative, etiqueta):
    from src.handlers.entreno import _texto_opciones
    from src.services.image_provider import ImageAsset
    from src.services.workout_images import ExerciseImageAssignment

    asset = ImageAsset(
        slug="pecho__flexiones",
        path=relative,
        relative=relative,
        group="pecho",
        extension=".png",
        size=0,
    )
    asignacion = ExerciseImageAssignment(
        key="0:0",
        exercise_name="flexiones",
        asset=asset,
        source="cache",
    )

    texto = _texto_opciones(asignacion, [asset])

    assert f"Imagen actual: {asignacion.label}" in texto
    assert f"0. {etiqueta}" in texto
    assert "pecho/pecho__flexiones.png" not in texto


@pytest.mark.asyncio
async def test_callback_entreno_caducado_avisa_al_usuario():
    from src.handlers.entreno import callback_entreno_caducado

    query = make_fake_query("ent::confirmar")
    update = make_fake_update()
    update.callback_query = query

    await callback_entreno_caducado(update, make_fake_context())

    assert query.answer.await_count == 1
    assert "reiniciar" in query.answer.await_args.args[0].lower()


@pytest.mark.asyncio
async def test_cmd_entreno_sin_prompt_muestra_uso():
    from src.handlers.entreno import cmd_entreno

    msg = make_fake_message()
    update = make_fake_update(msg=msg, user=make_fake_user())
    context = make_fake_context()
    context.args = []

    estado = await cmd_entreno(update, context)

    assert estado == ConversationHandler.END
    assert msg.texts
    assert "/entreno" in msg.texts[0]


@pytest.mark.asyncio
async def test_cmd_entreno_conserva_bloques_en_prompt_multilinea(monkeypatch):
    from src.handlers import entreno as modulo
    from src.handlers.entreno import CONFIRMAR, cmd_entreno

    monkeypatch.setattr(modulo, "resolve_workout_images", lambda workout, **kwargs: [])
    monkeypatch.setattr(modulo, "_enviar_preview", AsyncMock())

    msg = make_fake_message()
    msg.text = "/entreno@NoLimitsBot\nCalentamiento: 10 min bici\nPrincipal: 4x8 sentadilla"
    update = make_fake_update(msg=msg, user=make_fake_user())
    context = make_fake_context()
    context.args = ["Calentamiento:", "10", "min", "bici", "Principal:", "4x8", "sentadilla"]

    estado = await cmd_entreno(update, context)

    workout = context.user_data["entreno_sesiones"][1]["workout"]
    assert estado == CONFIRMAR
    assert [b.name for b in workout.blocks] == ["Calentamiento", "Principal"]
    assert workout.blocks[1].exercises[0].name == "sentadilla"


@pytest.mark.asyncio
async def test_cmd_entreno_previsualiza_y_pide_confirmacion_sin_render_final(tmp_path, monkeypatch):
    from src import config
    from src.handlers.entreno import CONFIRMAR, cmd_entreno

    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path / "assets"))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")
    monkeypatch.setattr(config, "RUTA_LOGO_CLUB", str(tmp_path / "missing.png"))

    msg = make_fake_message()
    update = make_fake_update(msg=msg, user=make_fake_user())
    context = make_fake_context()
    context.args = ["Principal: 4x8 sentadilla descanso 90s"]

    estado = await cmd_entreno(update, context)

    assert estado == CONFIRMAR
    assert any("sentadilla" in texto.lower() for texto in msg.texts)
    assert any("Imágenes asignadas" in texto for texto in msg.texts)
    assert context.bot.send_photo.call_count == 1
    captions = [
        llamada.kwargs.get("caption", "") for llamada in context.bot.send_photo.call_args_list
    ]
    assert any("Previsualización" in caption for caption in captions)
    datos = [boton.callback_data for fila in msg.reply_markup.inline_keyboard for boton in fila]
    assert "ent::confirmar" in datos
    assert "ent::corregir" in datos
    sesion = context.user_data["entreno_sesiones"][1]
    assert [a.key for a in sesion["assignments"]] == ["0:0"]


@pytest.mark.asyncio
async def test_flujo_corregir_sustituye_y_confirma_con_rutas_finales(tmp_path, monkeypatch):
    from src import config
    from src.handlers.entreno import (
        BUSCAR_ALTERNATIVAS,
        CONFIRMAR,
        ELEGIR_EJERCICIO,
        cmd_entreno,
        confirmar_entreno,
        elegir_alternativa,
        elegir_ejercicio,
        pedir_corregir,
    )

    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path / "assets"))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "cache_only")
    monkeypatch.setattr(config, "RUTA_LOGO_CLUB", str(tmp_path / "missing.png"))
    os.makedirs(tmp_path / "assets", exist_ok=True)
    Image.new("RGB", (12, 12)).save(tmp_path / "assets" / "pecho__press_banca.png")
    Image.new("RGB", (12, 12)).save(tmp_path / "assets" / "pecho__press_inclinado.png")

    msg = make_fake_message()
    update = make_fake_update(msg=msg, user=make_fake_user())
    context = make_fake_context()
    context.args = ["Principal: 3x10 press banca"]
    await cmd_entreno(update, context)

    query_corregir = make_fake_query("ent::corregir", msg=msg)
    update_corregir = make_fake_update(
        msg=msg, user=make_fake_user(), callback_query=query_corregir
    )
    assert await pedir_corregir(update_corregir, context) == ELEGIR_EJERCICIO
    datos = [b.callback_data for fila in msg.reply_markup.inline_keyboard for b in fila]
    assert "ent::ej::0" in datos

    query_ejercicio = make_fake_query("ent::ej::0", msg=msg)
    update_ejercicio = make_fake_update(
        msg=msg, user=make_fake_user(), callback_query=query_ejercicio
    )
    assert await elegir_ejercicio(update_ejercicio, context) == BUSCAR_ALTERNATIVAS
    sesion = context.user_data["entreno_sesiones"][1]
    indice = next(
        i for i, op in enumerate(sesion["opciones"]) if op.relative == "pecho__press_inclinado.png"
    )

    query_alternativa = make_fake_query(f"ent::alt::{indice}", msg=msg)
    update_alternativa = make_fake_update(
        msg=msg, user=make_fake_user(), callback_query=query_alternativa
    )
    assert await elegir_alternativa(update_alternativa, context) == CONFIRMAR
    assert sesion["assignments"][0].asset.relative == "pecho__press_inclinado.png"
    assert sesion["objetivo"] is None

    render = MagicMock(return_value=b"PNG")
    monkeypatch.setattr(
        "src.handlers.entreno.render_workout_pages",
        lambda _workout, _paths: [render(_workout, _paths)],
    )
    query_confirmar = make_fake_query("ent::confirmar", msg=msg)
    update_confirmar = make_fake_update(
        msg=msg, user=make_fake_user(), callback_query=query_confirmar
    )

    estado = await confirmar_entreno(update_confirmar, context)

    assert estado == ConversationHandler.END
    render.assert_called_once()
    rutas = render.call_args.args[1]
    assert rutas["0:0"].endswith("pecho__press_inclinado.png")
    finales = [
        llamada
        for llamada in context.bot.send_photo.call_args_list
        if str(llamada.kwargs.get("caption", "")).startswith("Ficha visual")
    ]
    assert len(finales) == 1
    documentos = [
        llamada
        for llamada in context.bot.send_document.call_args_list
        if str(llamada.kwargs.get("caption", "")).startswith("Ficha sin compresión")
    ]
    assert len(documentos) == 1
    assert documentos[0].kwargs["filename"] == "ficha.png"
    assert "entreno_sesiones" not in context.user_data


@pytest.mark.asyncio
async def test_confirmar_fallo_mantiene_sesion_y_reintento_usa_buffer_nuevo(tmp_path, monkeypatch):
    from src import config
    from src.handlers.entreno import (
        CONFIRMAR,
        cmd_entreno,
        confirmar_entreno,
        reintentar_envio,
    )

    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path / "assets"))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")
    monkeypatch.setattr(config, "RUTA_LOGO_CLUB", str(tmp_path / "missing.png"))
    monkeypatch.setattr("src.utils.telegram.asyncio.sleep", AsyncMock())
    monkeypatch.setattr(
        "src.handlers.entreno.render_workout_pages",
        MagicMock(return_value=[b"PNG"]),
    )

    msg = make_fake_message()
    update = make_fake_update(msg=msg, user=make_fake_user())
    context = make_fake_context()
    context.args = ["Principal: 4x8 sentadilla"]
    await cmd_entreno(update, context)
    context.bot.send_photo.side_effect = [TimedOut(), TimedOut(), TimedOut(), MagicMock()]

    query = make_fake_query("ent::confirmar", msg=msg)
    update_confirmar = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query)
    estado = await confirmar_entreno(update_confirmar, context)

    assert estado == CONFIRMAR
    assert context.user_data["entreno_sesiones"][1]["envio_fallido"] is True
    datos = [b.callback_data for fila in msg.reply_markup.inline_keyboard for b in fila]
    assert "ent::reintentar" in datos

    query_reintento = make_fake_query("ent::reintentar", msg=msg)
    update_reintento = make_fake_update(
        msg=msg, user=make_fake_user(), callback_query=query_reintento
    )
    estado = await reintentar_envio(update_reintento, context)

    assert estado == ConversationHandler.END
    finales = [
        llamada
        for llamada in context.bot.send_photo.call_args_list
        if str(llamada.kwargs.get("caption", "")).startswith("Ficha visual")
    ]
    assert len(finales) == 4
    assert finales[0].kwargs["photo"] is not finales[-1].kwargs["photo"]
    assert "entreno_sesiones" not in context.user_data


@pytest.mark.asyncio
async def test_doble_confirmacion_envia_una_sola_ficha(tmp_path, monkeypatch):
    from src import config
    from src.handlers.entreno import cmd_entreno, confirmar_entreno

    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path / "assets"))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")
    monkeypatch.setattr(config, "RUTA_LOGO_CLUB", str(tmp_path / "missing.png"))
    monkeypatch.setattr(
        "src.handlers.entreno.render_workout_pages",
        MagicMock(return_value=[b"PNG"]),
    )

    msg = make_fake_message()
    update = make_fake_update(msg=msg, user=make_fake_user())
    context = make_fake_context()
    context.args = ["Principal: 4x8 sentadilla"]
    await cmd_entreno(update, context)
    context.bot.send_photo.reset_mock()
    context.bot.send_document.reset_mock()

    query1 = make_fake_query("ent::confirmar", msg=msg)
    query2 = make_fake_query("ent::confirmar", msg=msg)
    update1 = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query1)
    update2 = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query2)

    estados = await asyncio.gather(
        confirmar_entreno(update1, context),
        confirmar_entreno(update2, context),
    )

    assert estados.count(ConversationHandler.END) >= 1
    assert context.bot.send_photo.await_count == 1
    assert context.bot.send_document.await_count == 1


@pytest.mark.asyncio
async def test_envio_final_reintenta_foto_y_documento_con_buffers_nuevos(tmp_path, monkeypatch):
    from src import config
    from src.handlers.entreno import cmd_entreno, confirmar_entreno

    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path / "assets"))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")
    monkeypatch.setattr(config, "RUTA_LOGO_CLUB", str(tmp_path / "missing.png"))
    monkeypatch.setattr("src.utils.telegram.asyncio.sleep", AsyncMock())
    monkeypatch.setattr(
        "src.handlers.entreno.render_workout_pages",
        MagicMock(return_value=[b"PNG"]),
    )

    msg = make_fake_message()
    update = make_fake_update(msg=msg, user=make_fake_user())
    context = make_fake_context()
    context.args = ["Principal: 4x8 sentadilla"]
    await cmd_entreno(update, context)
    context.bot.send_photo.reset_mock()
    context.bot.send_document.reset_mock()
    context.bot.send_photo.side_effect = [TimedOut(), MagicMock()]
    context.bot.send_document.side_effect = [TimedOut(), MagicMock()]

    query = make_fake_query("ent::confirmar", msg=msg)
    update_confirmar = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query)
    estado = await confirmar_entreno(update_confirmar, context)

    assert estado == ConversationHandler.END
    fotos = [llamada.kwargs["photo"] for llamada in context.bot.send_photo.call_args_list]
    documentos = [
        llamada.kwargs["document"] for llamada in context.bot.send_document.call_args_list
    ]
    assert len(fotos) == 2
    assert len(documentos) == 2
    assert fotos[0] is not fotos[1]
    assert documentos[0] is not documentos[1]
    assert all(
        llamada.kwargs["filename"] == "ficha.png"
        for llamada in context.bot.send_document.call_args_list
    )


@pytest.mark.asyncio
async def test_indice_obsoleto_no_descarta_la_sesion(tmp_path, monkeypatch):
    from src import config
    from src.handlers.entreno import BUSCAR_ALTERNATIVAS, cmd_entreno, elegir_alternativa

    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path / "assets"))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")
    monkeypatch.setattr(config, "RUTA_LOGO_CLUB", str(tmp_path / "missing.png"))

    msg = make_fake_message()
    update = make_fake_update(msg=msg, user=make_fake_user())
    context = make_fake_context()
    context.args = ["Principal: 4x8 sentadilla"]
    await cmd_entreno(update, context)
    sesion = context.user_data["entreno_sesiones"][1]
    sesion["objetivo"] = "0:0"
    sesion["opciones"] = []

    query = make_fake_query("ent::alt::99", msg=msg)
    update_invalida = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query)

    estado = await elegir_alternativa(update_invalida, context)

    assert estado == BUSCAR_ALTERNATIVAS
    assert query.answered
    assert context.user_data["entreno_sesiones"][1] is sesion


@pytest.mark.asyncio
async def test_cancelarytimeout_limpian_el_estado(tmp_path, monkeypatch):
    from src import config
    from src.handlers.entreno import cancelar_entreno, cmd_entreno, timeout_entreno

    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path / "assets"))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")
    monkeypatch.setattr(config, "RUTA_LOGO_CLUB", str(tmp_path / "missing.png"))

    msg = make_fake_message()
    context = make_fake_context()
    context.args = ["Principal: 4x8 sentadilla"]

    await cmd_entreno(make_fake_update(msg=msg, user=make_fake_user()), context)
    query_cancelar = make_fake_query("ent::cancelar", msg=msg)
    update_cancelar = make_fake_update(
        msg=msg, user=make_fake_user(), callback_query=query_cancelar
    )
    assert await cancelar_entreno(update_cancelar, context) == ConversationHandler.END
    assert "entreno_sesiones" not in context.user_data

    await cmd_entreno(make_fake_update(msg=msg, user=make_fake_user()), context)
    query_timeout = make_fake_query("ent::confirmar", msg=msg)
    update_timeout = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query_timeout)
    assert await timeout_entreno(update_timeout, context) == ConversationHandler.END
    assert "entreno_sesiones" not in context.user_data


@pytest.mark.asyncio
async def test_timeout_entreno_sin_callback_avisa(tmp_path, monkeypatch):
    from src import config
    from src.handlers.entreno import cmd_entreno, timeout_entreno

    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path / "assets"))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")
    monkeypatch.setattr(config, "RUTA_LOGO_CLUB", str(tmp_path / "missing.png"))

    msg = make_fake_message()
    context = make_fake_context()
    context.args = ["Principal: 4x8 sentadilla"]
    update = make_fake_update(msg=msg, user=make_fake_user())
    await cmd_entreno(update, context)

    estado = await timeout_entreno(update, context)

    assert estado == ConversationHandler.END
    assert "entreno_sesiones" not in context.user_data
    assert any("caducó" in texto for texto in msg.texts)


@pytest.mark.asyncio
async def test_paginacion_de_ejercicios_en_correccion():
    from src.handlers.entreno import (
        ELEGIR_EJERCICIO,
        VERSION_SESION,
        cambiar_pagina_ejercicios,
        pedir_corregir,
    )
    from src.models.workout import Workout
    from src.services.workout_images import ExerciseImageAssignment

    assignments = [
        ExerciseImageAssignment(
            key=f"0:{indice}",
            exercise_name=f"ejercicio {indice}",
            asset=None,
            source="sin imagen",
        )
        for indice in range(12)
    ]
    msg = make_fake_message()
    context = make_fake_context()
    context.user_data["entreno_sesiones"] = {
        1: {
            "_version": VERSION_SESION,
            "workout": Workout(title="Prueba", source_prompt="prueba"),
            "assignments": assignments,
            "opciones": [],
            "objetivo": None,
            "envio_fallido": False,
            "pagina_ejercicios": 0,
        }
    }

    query = make_fake_query("ent::corregir", msg)
    update = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query)
    assert await pedir_corregir(update, context) == ELEGIR_EJERCICIO

    datos = [b.callback_data for fila in msg.reply_markup.inline_keyboard for b in fila]
    assert "ent::ej::0" in datos
    assert "ent::ej::7" in datos
    assert "ent::ej::8" not in datos
    assert "ent::pag::1" in datos

    query_pagina = make_fake_query("ent::pag::1", msg)
    update_pagina = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query_pagina)
    assert await cambiar_pagina_ejercicios(update_pagina, context) == ELEGIR_EJERCICIO

    assert context.user_data["entreno_sesiones"][1]["pagina_ejercicios"] == 1
    datos = [b.callback_data for fila in msg.reply_markup.inline_keyboard for b in fila]
    assert "ent::ej::8" in datos
    assert "ent::ej::11" in datos
    assert "ent::ej::7" not in datos
    assert "ent::pag::0" in datos


def test_teclado_confirmacion_resalta_coincidencias_aproximadas():
    from src.handlers.entreno import _teclado_confirmacion
    from src.services.workout_images import ExerciseImageAssignment

    sesion = {
        "envio_fallido": False,
        "assignments": [
            ExerciseImageAssignment(
                key="0:0",
                exercise_name="press banca",
                asset=None,
                source="cache",
                match="aproximada",
                confidence=87.0,
            )
        ],
    }
    teclado = _teclado_confirmacion(sesion)
    textos = [boton.text for fila in teclado.inline_keyboard for boton in fila]

    assert "Confirmar coincidencias aproximadas" in textos


@pytest.mark.parametrize(
    ("match", "source", "esperado"),
    [
        ("sin imagen", "mock", "Confirmar sin imagen real"),
        ("aproximada", "cache", "Confirmar coincidencias aproximadas"),
        ("exacta", "cache", "Confirmar y montar"),
    ],
)
def test_teclado_confirmacion_distingue_marcadores_y_aproximadas(match, source, esperado):
    from src.handlers.entreno import _teclado_confirmacion
    from src.services.workout_images import ExerciseImageAssignment

    sesion = {
        "envio_fallido": False,
        "assignments": [ExerciseImageAssignment("0:0", "sentadilla", None, source, match=match)],
    }
    textos = [b.text for fila in _teclado_confirmacion(sesion).inline_keyboard for b in fila]

    assert esperado in textos


def test_teclado_confirmacion_combina_aproximadas_y_marcadores():
    from src.handlers.entreno import _teclado_confirmacion
    from src.services.workout_images import ExerciseImageAssignment

    sesion = {
        "envio_fallido": False,
        "assignments": [
            ExerciseImageAssignment("0:0", "a", None, "cache", match="aproximada"),
            ExerciseImageAssignment("0:1", "b", None, "mock", match="sin imagen"),
        ],
    }
    textos = [b.text for fila in _teclado_confirmacion(sesion).inline_keyboard for b in fila]

    assert "Confirmar aproximadas y sin imagen" in textos


@pytest.mark.asyncio
async def test_cmd_entreno_avisa_de_marcadores_antes_de_confirmar(tmp_path, monkeypatch):
    from src import config
    from src.handlers.entreno import cmd_entreno

    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path / "assets"))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")
    monkeypatch.setattr(config, "RUTA_LOGO_CLUB", str(tmp_path / "missing.png"))

    msg = make_fake_message()
    update = make_fake_update(msg=msg, user=make_fake_user())
    context = make_fake_context()
    context.args = ["Principal: 4x8 sentadilla"]

    await cmd_entreno(update, context)

    assert any("Sin imagen real (1)" in texto for texto in msg.texts)
    botones = [b.text for fila in msg.reply_markup.inline_keyboard for b in fila]
    assert "Confirmar sin imagen real" in botones


@pytest.mark.asyncio
async def test_reentrada_reemplaza_la_sesion_anterior(tmp_path, monkeypatch):
    from src import config
    from src.handlers.entreno import cmd_entreno

    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path / "assets"))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")
    monkeypatch.setattr(config, "RUTA_LOGO_CLUB", str(tmp_path / "missing.png"))

    msg = make_fake_message()
    context = make_fake_context()
    update = make_fake_update(msg=msg, user=make_fake_user())
    context.args = ["Principal: 4x8 sentadilla"]
    await cmd_entreno(update, context)
    context.args = ["Principal: 4x8 sentadilla; 3x10 press banca"]
    await cmd_entreno(update, context)

    sesiones = context.user_data["entreno_sesiones"]
    assert list(sesiones) == [1]
    assert [a.key for a in sesiones[1]["assignments"]] == ["0:0", "0:1"]


def test_teclado_ejercicios_recorta_etiquetas_largas():
    from src.handlers.entreno import LIMITE_ETIQUETA_BOTON, _teclado_ejercicios
    from src.services.workout_images import ExerciseImageAssignment

    assignments = [
        ExerciseImageAssignment(
            key="0:0",
            exercise_name="x" * 200,
            asset=None,
            source="sin imagen",
        )
    ]

    boton = _teclado_ejercicios(assignments).inline_keyboard[0][0]

    assert len(boton.text) <= LIMITE_ETIQUETA_BOTON
    assert boton.text.endswith("…")
    assert boton.callback_data == "ent::ej::0"


@pytest.mark.asyncio
async def test_cmd_entreno_rechaza_prompt_demasiado_largo():
    from src.handlers.entreno import LIMITE_PROMPT, cmd_entreno

    msg = make_fake_message()
    update = make_fake_update(msg=msg, user=make_fake_user())
    context = make_fake_context()
    context.args = ["x" * (LIMITE_PROMPT + 1)]

    estado = await cmd_entreno(update, context)

    assert estado == ConversationHandler.END
    assert any(str(LIMITE_PROMPT) in texto for texto in msg.texts)
    assert "entreno_sesiones" not in context.user_data


@pytest.mark.asyncio
async def test_cmd_entreno_rechaza_demasiados_bloques(monkeypatch):
    from src.handlers import entreno as modulo
    from src.models.workout import Workout, WorkoutBlock

    def parse(_prompt):
        return Workout(
            title="Prueba",
            source_prompt="muchos bloques",
            blocks=[WorkoutBlock(name=f"Bloque {i}") for i in range(modulo.LIMITE_BLOQUES + 1)],
        )

    def no_resolver(_workout):
        raise AssertionError("No debió resolver imágenes")

    monkeypatch.setattr(modulo, "parse_workout_prompt", parse)
    monkeypatch.setattr(modulo, "resolve_workout_images", no_resolver)

    msg = make_fake_message()
    update = make_fake_update(msg=msg, user=make_fake_user())
    context = make_fake_context()
    context.args = ["Principal: 4x8 sentadilla"]

    estado = await modulo.cmd_entreno(update, context)

    assert estado == ConversationHandler.END
    assert any("demasiados bloques" in texto for texto in msg.texts)


@pytest.mark.asyncio
async def test_cmd_entreno_rechaza_demasiados_ejercicios(monkeypatch):
    from src.handlers import entreno as modulo
    from src.models.workout import Exercise, Workout, WorkoutBlock

    def parse(_prompt):
        exercises = [Exercise(name=f"ejercicio {i}") for i in range(modulo.LIMITE_EJERCICIOS + 1)]
        return Workout(
            title="Prueba",
            source_prompt="muchos ejercicios",
            blocks=[WorkoutBlock(name="Principal", exercises=exercises)],
        )

    def no_resolver(_workout):
        raise AssertionError("No debió resolver imágenes")

    monkeypatch.setattr(modulo, "parse_workout_prompt", parse)
    monkeypatch.setattr(modulo, "resolve_workout_images", no_resolver)

    msg = make_fake_message()
    update = make_fake_update(msg=msg, user=make_fake_user())
    context = make_fake_context()
    context.args = ["Principal: 4x8 sentadilla"]

    estado = await modulo.cmd_entreno(update, context)

    assert estado == ConversationHandler.END
    assert any("demasiados bloques" in texto for texto in msg.texts)


@pytest.mark.asyncio
async def test_recibir_busqueda_rechaza_texto_demasiado_largo():
    from src.handlers.entreno import (
        BUSCAR_ALTERNATIVAS,
        LIMITE_BUSQUEDA,
        VERSION_SESION,
        recibir_busqueda,
    )
    from src.models.workout import Workout
    from src.services.workout_images import ExerciseImageAssignment

    msg = make_fake_message()
    msg.text = "x" * (LIMITE_BUSQUEDA + 1)
    update = make_fake_update(msg=msg, user=make_fake_user())
    context = make_fake_context()
    context.user_data["entreno_sesiones"] = {
        1: {
            "_version": VERSION_SESION,
            "workout": Workout(title="Prueba", source_prompt="prueba"),
            "assignments": [ExerciseImageAssignment("0:0", "sentadilla", None, "sin imagen")],
            "opciones": [],
            "objetivo": "0:0",
            "envio_fallido": False,
            "pagina_ejercicios": 0,
        }
    }

    estado = await recibir_busqueda(update, context)

    assert estado == BUSCAR_ALTERNATIVAS
    assert any(str(LIMITE_BUSQUEDA) in texto for texto in msg.texts)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("texto_boton", "texto_esperado"),
    [
        ("❓ Ayuda", "Acciones disponibles"),
        ("🤖 Generar entrenamiento", "Uso: /entreno"),
    ],
)
async def test_botones_teclado_no_disparan_busqueda_y_conservan_sesion(
    texto_boton,
    texto_esperado,
    monkeypatch,
):
    import src.handlers.entreno as modulo
    from src.handlers.entreno import (
        BUSCAR_ALTERNATIVAS,
        VERSION_SESION,
        recibir_busqueda,
    )
    from src.models.workout import Workout
    from src.services.workout_images import ExerciseImageAssignment

    buscar = MagicMock(side_effect=AssertionError("no debe buscar alternativas"))
    monkeypatch.setattr(modulo, "buscar_alternativas", buscar)

    msg = make_fake_message()
    msg.text = texto_boton
    update = make_fake_update(msg=msg, user=make_fake_user())
    context = make_fake_context()
    asignacion = ExerciseImageAssignment("0:0", "sentadilla", None, "sin imagen")
    sesion = {
        "_version": VERSION_SESION,
        "workout": Workout(title="Prueba", source_prompt="prueba"),
        "assignments": [asignacion],
        "opciones": [],
        "objetivo": "0:0",
        "envio_fallido": False,
        "pagina_ejercicios": 0,
    }
    context.user_data["entreno_sesiones"] = {1: sesion}

    estado = await recibir_busqueda(update, context)

    assert estado == BUSCAR_ALTERNATIVAS
    buscar.assert_not_called()
    assert context.user_data["entreno_sesiones"][1] is sesion
    assert context.user_data["entreno_sesiones"][1]["assignments"][0] is asignacion
    assert any(texto_esperado in texto for texto in msg.texts)


@pytest.mark.asyncio
async def test_solicitar_busqueda_pide_texto_libre():
    from src.handlers.entreno import (
        BUSCAR_ALTERNATIVAS,
        LIMITE_BUSQUEDA,
        VERSION_SESION,
        solicitar_busqueda,
    )
    from src.models.workout import Workout
    from src.services.workout_images import ExerciseImageAssignment

    msg = make_fake_message()
    query = make_fake_query("ent::buscar", msg)
    update = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query)
    context = make_fake_context()
    context.user_data["entreno_sesiones"] = {
        1: {
            "_version": VERSION_SESION,
            "workout": Workout(title="Prueba", source_prompt="prueba"),
            "assignments": [ExerciseImageAssignment("0:0", "sentadilla", None, "sin imagen")],
            "opciones": [],
            "objetivo": "0:0",
            "envio_fallido": False,
            "pagina_ejercicios": 0,
        }
    }

    estado = await solicitar_busqueda(update, context)

    assert estado == BUSCAR_ALTERNATIVAS
    assert query.answered
    assert str(LIMITE_BUSQUEDA) in query.answer.await_args.args[0]


@pytest.mark.asyncio
async def test_volver_desde_alternativas_retorna_al_listado():
    from src.handlers.entreno import ELEGIR_EJERCICIO, VERSION_SESION, volver
    from src.models.workout import Workout
    from src.services.workout_images import ExerciseImageAssignment

    msg = make_fake_message()
    query = make_fake_query("ent::volver", msg)
    update = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query)
    context = make_fake_context()
    context.user_data["entreno_sesiones"] = {
        1: {
            "_version": VERSION_SESION,
            "workout": Workout(title="Prueba", source_prompt="prueba"),
            "assignments": [ExerciseImageAssignment("0:0", "sentadilla", None, "sin imagen")],
            "opciones": [],
            "objetivo": "0:0",
            "envio_fallido": False,
            "pagina_ejercicios": 0,
        }
    }

    estado = await volver(update, context)

    assert estado == ELEGIR_EJERCICIO
    assert "Elige el ejercicio" in msg.texts[-1]
    assert context.user_data["entreno_sesiones"][1]["objetivo"] is None


@pytest.mark.asyncio
async def test_editar_o_responder_fragmenta_texto_largo():
    from src.handlers.entreno import _editar_o_responder
    from src.utils.telegram import dividir_texto

    texto = "\n".join(f"Línea {indice}" for indice in range(500))
    partes = dividir_texto(texto, limite=400)
    assert len(partes) > 1

    msg = make_fake_message()
    query = make_fake_query("ent::confirmar", msg)
    update = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query)

    await _editar_o_responder(update, texto, query=query)

    assert len(msg.texts) >= 2


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "prefijos",
    [
        "Plantilla: p+c | Título: Martes",
        "Título: Martes | Plantilla: p+c",
    ],
)
async def test_cmd_entreno_aplica_plantilla_por_alias_y_extrae_titulo(monkeypatch, prefijos):
    from src.handlers import entreno as modulo
    from src.handlers.entreno import CONFIRMAR, cmd_entreno
    from src.services.workout_templates import BloquePlantilla, Plantilla

    plantilla = Plantilla(
        id="principales_core",
        nombre="Principales y core",
        alias=("p+c",),
        bloques=(
            BloquePlantilla("Principal"),
            BloquePlantilla("Core"),
        ),
    )
    monkeypatch.setattr(modulo, "cargar_plantillas", lambda: (plantilla,))
    monkeypatch.setattr(modulo, "resolve_workout_images", lambda workout, **kwargs: [])
    monkeypatch.setattr(modulo, "_enviar_preview", AsyncMock())

    msg = make_fake_message()
    msg.text = f"/entreno {prefijos} | 3x10 sentadilla y 4x8 zancadas"
    update = make_fake_update(msg=msg, user=make_fake_user())
    context = make_fake_context()
    context.args = []

    estado = await cmd_entreno(update, context)

    workout = context.user_data["entreno_sesiones"][1]["workout"]
    assert estado == CONFIRMAR
    assert workout.title == "Martes"
    assert [bloque.name for bloque in workout.blocks] == ["Principal", "Core"]
    assert [ejercicio.name for bloque in workout.blocks for ejercicio in bloque.exercises] == [
        "sentadilla",
        "zancadas",
    ]


@pytest.mark.asyncio
async def test_cmd_entreno_plantilla_inexistente_no_genera_ficha(monkeypatch):
    from src.handlers import entreno as modulo
    from src.handlers.entreno import cmd_entreno
    from src.services.workout_templates import BloquePlantilla, Plantilla

    plantilla = Plantilla(
        id="fuerza",
        nombre="Fuerza",
        alias=("fuerza base",),
        bloques=(BloquePlantilla("Principal"),),
    )
    resolver = MagicMock(side_effect=AssertionError("no debe resolver imágenes"))
    monkeypatch.setattr(modulo, "cargar_plantillas", lambda: (plantilla,))
    monkeypatch.setattr(modulo, "resolve_workout_images", resolver)

    msg = make_fake_message()
    msg.text = "/entreno Plantilla: inexistente | 3x10 sentadilla"
    update = make_fake_update(msg=msg, user=make_fake_user())
    context = make_fake_context()
    context.args = []

    estado = await cmd_entreno(update, context)

    assert estado == ConversationHandler.END
    assert any("Fuerza" in texto for texto in msg.texts)
    resolver.assert_not_called()


@pytest.mark.asyncio
async def test_cmd_entreno_sin_prefijo_conserva_parseo_actual(monkeypatch):
    from src.handlers import entreno as modulo
    from src.handlers.entreno import CONFIRMAR, cmd_entreno

    cargar = MagicMock(side_effect=AssertionError("no debe cargar plantillas"))
    monkeypatch.setattr(modulo, "cargar_plantillas", cargar)
    monkeypatch.setattr(modulo, "resolve_workout_images", lambda workout, **kwargs: [])
    monkeypatch.setattr(modulo, "_enviar_preview", AsyncMock())
    msg = make_fake_message()
    msg.text = "/entreno Principal: 3x10 sentadilla"
    update = make_fake_update(msg=msg, user=make_fake_user())
    context = make_fake_context()
    context.args = []

    estado = await cmd_entreno(update, context)

    workout = context.user_data["entreno_sesiones"][1]["workout"]
    assert estado == CONFIRMAR
    assert workout.title == "Entrenamiento generado"
    assert workout.blocks[0].name == "Principal"
    assert workout.blocks[0].exercises[0].name == "sentadilla"
    cargar.assert_not_called()


@pytest.mark.asyncio
async def test_limite_de_ejercicios_se_aplica_despues_de_la_plantilla(monkeypatch):
    from src.handlers import entreno as modulo
    from src.handlers.entreno import LIMITE_EJERCICIOS, cmd_entreno
    from src.services.workout_templates import BloquePlantilla, Plantilla

    plantilla = Plantilla(
        id="fuerza",
        nombre="Fuerza",
        alias=(),
        bloques=(
            BloquePlantilla("Principal"),
            BloquePlantilla("Accesorio"),
        ),
    )
    resolver = MagicMock(side_effect=AssertionError("no debe resolver imágenes"))
    monkeypatch.setattr(modulo, "cargar_plantillas", lambda: (plantilla,))
    monkeypatch.setattr(modulo, "resolve_workout_images", resolver)
    ejercicios = " y ".join(f"3x10 ejercicio {indice}" for indice in range(LIMITE_EJERCICIOS + 1))
    msg = make_fake_message()
    msg.text = f"/entreno Plantilla: Fuerza | {ejercicios}"
    update = make_fake_update(msg=msg, user=make_fake_user())
    context = make_fake_context()
    context.args = []

    estado = await cmd_entreno(update, context)

    assert estado == ConversationHandler.END
    assert any("demasiados bloques o ejercicios" in texto for texto in msg.texts)
    resolver.assert_not_called()


@pytest.mark.asyncio
async def test_reintento_omite_paginas_ya_enviadas(tmp_path, monkeypatch):
    from src import config
    from src.handlers.entreno import (
        CONFIRMAR,
        cmd_entreno,
        confirmar_entreno,
        reintentar_envio,
    )

    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path / "assets"))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")
    monkeypatch.setattr(config, "RUTA_LOGO_CLUB", str(tmp_path / "missing.png"))
    monkeypatch.setattr("src.utils.telegram.asyncio.sleep", AsyncMock())
    monkeypatch.setattr(
        "src.handlers.entreno.render_workout_pages",
        MagicMock(return_value=[b"P1", b"P2", b"P3", b"P4"]),
    )

    msg = make_fake_message()
    context = make_fake_context()
    context.args = ["Principal: 4x8 sentadilla"]
    await cmd_entreno(make_fake_update(msg=msg, user=make_fake_user()), context)
    sesion = context.user_data["entreno_sesiones"][1]

    context.bot.send_photo.side_effect = [
        MagicMock(),
        MagicMock(),
        TimedOut(),
        TimedOut(),
        TimedOut(),
    ]
    context.bot.send_document.side_effect = [MagicMock(), MagicMock()]

    query = make_fake_query("ent::confirmar", msg=msg)
    estado = await confirmar_entreno(
        make_fake_update(msg=msg, user=make_fake_user(), callback_query=query), context
    )

    assert estado == CONFIRMAR
    assert sesion["enviado"] == ["1:foto", "1:doc", "2:foto", "2:doc"]

    context.bot.send_photo.reset_mock()
    context.bot.send_document.reset_mock()
    context.bot.send_photo.side_effect = [MagicMock(), MagicMock()]
    context.bot.send_document.side_effect = [MagicMock(), MagicMock()]

    query_reintento = make_fake_query("ent::reintentar", msg=msg)
    estado = await reintentar_envio(
        make_fake_update(msg=msg, user=make_fake_user(), callback_query=query_reintento), context
    )

    assert estado == ConversationHandler.END
    captions_foto = [
        llamada.kwargs.get("caption", "") for llamada in context.bot.send_photo.call_args_list
    ]
    captions_doc = [
        llamada.kwargs.get("caption", "") for llamada in context.bot.send_document.call_args_list
    ]
    assert len(captions_foto) == 2
    assert "página 3/4" in captions_foto[0]
    assert "página 4/4" in captions_foto[1]
    assert len(captions_doc) == 2
    assert "página 3/4" in captions_doc[0]
    assert "página 4/4" in captions_doc[1]
    assert "entreno_sesiones" not in context.user_data


@pytest.mark.asyncio
async def test_reintento_tras_fallo_en_documento_envia_solo_lo_pendiente(tmp_path, monkeypatch):
    from src import config
    from src.handlers.entreno import CONFIRMAR, cmd_entreno, confirmar_entreno, reintentar_envio

    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path / "assets"))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")
    monkeypatch.setattr(config, "RUTA_LOGO_CLUB", str(tmp_path / "missing.png"))
    monkeypatch.setattr("src.utils.telegram.asyncio.sleep", AsyncMock())
    monkeypatch.setattr(
        "src.handlers.entreno.render_workout_pages",
        MagicMock(return_value=[b"P1", b"P2", b"P3", b"P4"]),
    )

    msg = make_fake_message()
    context = make_fake_context()
    context.args = ["Principal: 4x8 sentadilla"]
    await cmd_entreno(make_fake_update(msg=msg, user=make_fake_user()), context)
    sesion = context.user_data["entreno_sesiones"][1]

    context.bot.send_photo.side_effect = [MagicMock(), MagicMock()]
    context.bot.send_document.side_effect = [
        MagicMock(),
        TimedOut(),
        TimedOut(),
        TimedOut(),
    ]

    query = make_fake_query("ent::confirmar", msg=msg)
    estado = await confirmar_entreno(
        make_fake_update(msg=msg, user=make_fake_user(), callback_query=query), context
    )

    assert estado == CONFIRMAR
    assert sesion["enviado"] == ["1:foto", "1:doc", "2:foto"]

    context.bot.send_photo.reset_mock()
    context.bot.send_document.reset_mock()
    context.bot.send_photo.side_effect = [MagicMock(), MagicMock()]
    context.bot.send_document.side_effect = [MagicMock(), MagicMock(), MagicMock()]

    query_reintento = make_fake_query("ent::reintentar", msg=msg)
    estado = await reintentar_envio(
        make_fake_update(msg=msg, user=make_fake_user(), callback_query=query_reintento), context
    )

    assert estado == ConversationHandler.END
    captions_foto = [
        llamada.kwargs.get("caption", "") for llamada in context.bot.send_photo.call_args_list
    ]
    captions_doc = [
        llamada.kwargs.get("caption", "") for llamada in context.bot.send_document.call_args_list
    ]
    assert len(captions_foto) == 2
    assert "página 3/4" in captions_foto[0]
    assert "página 4/4" in captions_foto[1]
    assert len(captions_doc) == 3
    assert "página 2/4" in captions_doc[0]
    assert "página 3/4" in captions_doc[1]
    assert "página 4/4" in captions_doc[2]
    assert "entreno_sesiones" not in context.user_data


@pytest.mark.asyncio
async def test_envio_completo_limpia_la_sesion(tmp_path, monkeypatch):
    from src import config
    from src.handlers.entreno import cmd_entreno, confirmar_entreno

    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path / "assets"))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")
    monkeypatch.setattr(config, "RUTA_LOGO_CLUB", str(tmp_path / "missing.png"))
    monkeypatch.setattr(
        "src.handlers.entreno.render_workout_pages",
        MagicMock(return_value=[b"P1", b"P2"]),
    )

    msg = make_fake_message()
    context = make_fake_context()
    context.args = ["Principal: 4x8 sentadilla"]
    await cmd_entreno(make_fake_update(msg=msg, user=make_fake_user()), context)

    query = make_fake_query("ent::confirmar", msg=msg)
    estado = await confirmar_entreno(
        make_fake_update(msg=msg, user=make_fake_user(), callback_query=query), context
    )

    assert estado == ConversationHandler.END
    assert "entreno_sesiones" not in context.user_data


@pytest.mark.asyncio
async def test_corregir_imagen_tras_fallo_reinicia_el_progreso(tmp_path, monkeypatch):
    from src import config
    from src.handlers.entreno import (
        CONFIRMAR,
        cmd_entreno,
        confirmar_entreno,
        elegir_alternativa,
    )

    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path / "assets"))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")
    monkeypatch.setattr(config, "RUTA_LOGO_CLUB", str(tmp_path / "missing.png"))
    monkeypatch.setattr("src.utils.telegram.asyncio.sleep", AsyncMock())
    monkeypatch.setattr(
        "src.handlers.entreno.render_workout_pages",
        MagicMock(return_value=[b"P1", b"P2", b"P3", b"P4"]),
    )

    msg = make_fake_message()
    context = make_fake_context()
    context.args = ["Principal: 4x8 sentadilla"]
    await cmd_entreno(make_fake_update(msg=msg, user=make_fake_user()), context)
    sesion = context.user_data["entreno_sesiones"][1]

    context.bot.send_photo.side_effect = [
        MagicMock(),
        MagicMock(),
        TimedOut(),
        TimedOut(),
        TimedOut(),
    ]
    context.bot.send_document.side_effect = [MagicMock(), MagicMock()]

    query = make_fake_query("ent::confirmar", msg=msg)
    await confirmar_entreno(
        make_fake_update(msg=msg, user=make_fake_user(), callback_query=query), context
    )
    assert sesion["enviado"] == ["1:foto", "1:doc", "2:foto", "2:doc"]

    context.bot.send_photo.side_effect = None
    context.bot.send_document.side_effect = None
    sesion["objetivo"] = "0:0"
    sesion["opciones"] = [sesion["assignments"][0].asset]
    query_alt = make_fake_query("ent::alt::0", msg=msg)
    estado = await elegir_alternativa(
        make_fake_update(msg=msg, user=make_fake_user(), callback_query=query_alt), context
    )

    assert estado == CONFIRMAR
    assert sesion["enviado"] == []

    context.bot.send_photo.reset_mock()
    context.bot.send_document.reset_mock()
    query_confirmar = make_fake_query("ent::confirmar", msg=msg)
    estado = await confirmar_entreno(
        make_fake_update(msg=msg, user=make_fake_user(), callback_query=query_confirmar), context
    )

    assert estado == ConversationHandler.END
    assert context.bot.send_photo.await_count == 4
    assert context.bot.send_document.await_count == 4


@pytest.mark.asyncio
async def test_fallo_de_envio_indica_paginas_completadas(tmp_path, monkeypatch):
    from src import config
    from src.handlers.entreno import CONFIRMAR, cmd_entreno, confirmar_entreno

    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path / "assets"))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")
    monkeypatch.setattr(config, "RUTA_LOGO_CLUB", str(tmp_path / "missing.png"))
    monkeypatch.setattr("src.utils.telegram.asyncio.sleep", AsyncMock())
    monkeypatch.setattr(
        "src.handlers.entreno.render_workout_pages",
        MagicMock(return_value=[b"P1", b"P2", b"P3", b"P4"]),
    )

    msg = make_fake_message()
    context = make_fake_context()
    context.args = ["Principal: 4x8 sentadilla"]
    await cmd_entreno(make_fake_update(msg=msg, user=make_fake_user()), context)

    context.bot.send_photo.side_effect = [
        MagicMock(),
        MagicMock(),
        TimedOut(),
        TimedOut(),
        TimedOut(),
    ]
    context.bot.send_document.side_effect = [MagicMock(), MagicMock()]

    query = make_fake_query("ent::confirmar", msg=msg)
    estado = await confirmar_entreno(
        make_fake_update(msg=msg, user=make_fake_user(), callback_query=query), context
    )

    assert estado == CONFIRMAR
    texto = " ".join(msg.texts)
    assert "No pude crear o enviar la ficha tras varios intentos." in texto
    assert "2 de 4" in texto
