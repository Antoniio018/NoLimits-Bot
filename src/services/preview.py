import asyncio
import hashlib
import io
import logging
import os

from telegram import InputFile
from telegram.ext import ContextTypes

from src import config
from src.utils.telegram import api_call_with_retry

logger = logging.getLogger(__name__)


def _render_pdf(ruta: str, cache_path: str) -> io.BytesIO:
    import pypdfium2

    os.makedirs(config.RUTA_CACHE, exist_ok=True)
    pdf = pypdfium2.PdfDocument(ruta)
    try:
        page = pdf[0]
        bitmap = page.render(scale=1.5)
        buffer = io.BytesIO()
        bitmap.to_pil().save(buffer, format="PNG")
        buffer.seek(0)
    finally:
        pdf.close()

    ruta_tmp = cache_path + ".tmp"
    with open(ruta_tmp, "wb") as f:
        f.write(buffer.getvalue())
    os.replace(ruta_tmp, cache_path)
    buffer.seek(0)
    return buffer


async def _enviar_foto(context: ContextTypes.DEFAULT_TYPE, chat_id: int, buffer: io.BytesIO, caption: str) -> None:
    buffer.seek(0)
    await context.bot.send_photo(
        chat_id=chat_id,
        photo=InputFile(buffer, filename="preview.png"),
        caption=caption,
    )


async def previsualizar_pdf(
    context: ContextTypes.DEFAULT_TYPE,
    chat_id: int,
    ruta: str,
    caption: str,
) -> bool:
    if not os.path.exists(ruta):
        return False

    cache_key = hashlib.md5(ruta.encode()).hexdigest() + ".png"
    cache_path = os.path.join(config.RUTA_CACHE, cache_key)

    if os.path.exists(cache_path):
        try:
            async def _enviar_cached() -> None:
                with open(cache_path, "rb") as f:
                    await context.bot.send_photo(
                        chat_id=chat_id,
                        photo=InputFile(f, filename="preview.png"),
                        caption=caption,
                    )

            await api_call_with_retry(_enviar_cached)
            return True
        except Exception as exc:
            logger.warning("No se pudo enviar preview en caché %s: %s", ruta, exc)
            return False

    try:
        buffer = await asyncio.to_thread(_render_pdf, ruta, cache_path)
    except ImportError:
        logger.warning("No se pudo cargar pypdfium2 para previsualizar PDFs.")
        return False
    except Exception as exc:
        logger.warning("No se pudo generar la previsualización del PDF %s: %s", ruta, exc)
        return False

    try:
        await api_call_with_retry(lambda: _enviar_foto(context, chat_id, buffer, caption))
        return True
    except Exception as exc:
        logger.warning("No se pudo enviar la previsualización del PDF %s: %s", ruta, exc)
        return False
