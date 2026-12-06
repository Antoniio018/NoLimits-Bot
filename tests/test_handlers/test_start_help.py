import pytest

from src.handlers.start import cmd_help, cmd_start, cmd_text_message
from tests.conftest import make_fake_context, make_fake_message, make_fake_update, make_fake_user


@pytest.mark.asyncio
async def test_start_muestra_solo_generacion_y_admin():
    msg = make_fake_message()
    update = make_fake_update(msg=msg, user=make_fake_user())

    await cmd_start(update, make_fake_context())

    texto = " ".join(msg.texts)
    assert "/entreno" in texto
    assert "/admin" in texto
    assert "/buscar" not in texto
    assert "/etiquetas" not in texto
    assert "/actualizar" not in texto
    assert ".pdf" not in texto.lower()
    assert msg.reply_markup.is_persistent
    etiquetas = [b.text for fila in msg.reply_markup.keyboard for b in fila]
    assert etiquetas == ["🤖 Generar entrenamiento", "❓ Ayuda"]


@pytest.mark.asyncio
async def test_help_oculta_admin_a_usuario_no_admin(monkeypatch):
    from src.handlers import start as start_module

    monkeypatch.setattr(start_module, "usuario_admin", lambda update: False)
    msg = make_fake_message()
    update = make_fake_update(msg=msg, user=make_fake_user())

    await cmd_help(update, make_fake_context())

    texto = " ".join(msg.texts)
    assert "/entreno" in texto
    assert "/admin" not in texto


@pytest.mark.asyncio
async def test_help_muestra_uso_y_plantillas_disponibles(monkeypatch):
    from src.handlers import start as start_module
    from src.services.workout_templates import BloquePlantilla, Plantilla

    monkeypatch.setattr(
        start_module,
        "cargar_plantillas",
        lambda: (
            Plantilla(
                id="principales_core",
                nombre="Principales y core",
                alias=("fuerza completa",),
                bloques=(BloquePlantilla("Principal"),),
            ),
        ),
    )
    msg = make_fake_message()
    update = make_fake_update(msg=msg, user=make_fake_user())

    await cmd_help(update, make_fake_context())

    texto = " ".join(msg.texts)
    assert "Plantilla: <nombre o alias> | <entrenamiento>" in texto
    assert "Principales y core (fuerza completa)" in texto


@pytest.mark.asyncio
async def test_boton_generar_entrenamiento_muestra_uso():
    msg = make_fake_message()
    msg.text = "🤖 Generar entrenamiento"
    update = make_fake_update(msg=msg, user=make_fake_user())
    context = make_fake_context()
    context.args = []

    await cmd_text_message(update, context)

    assert any("/entreno" in texto for texto in msg.texts)


@pytest.mark.asyncio
async def test_texto_no_reconocido_muestra_ayuda():
    msg = make_fake_message()
    msg.text = "texto cualquiera"
    update = make_fake_update(msg=msg, user=make_fake_user())

    await cmd_text_message(update, make_fake_context())

    assert any("/help" in texto for texto in msg.texts)
