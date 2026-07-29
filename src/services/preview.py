import hashlib
import io
import logging
import os

from telegram import InputFile
from telegram.ext import ContextTypes

from src import config
from src.utils.telegram import api_call_with_retry

logger = logging.getLogger(__name__)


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
            with open(cache_path, "rb") as f:
                await api_call_with_retry(
                    lambda: context.bot.send_photo(
                        chat_id=chat_id,
                        photo=InputFile(f, filename="preview.png"),
                        caption=caption,
                    )
                )
            return True
        except Exception as exc:
            logger.warning("No se pudo enviar preview en caché %s: %s", ruta, exc)
            return False

    try:
        import pypdfium2
    except Exception as exc:
        logger.warning("No se pudo cargar pypdfium2 para previsualizar PDFs: %s", exc)
        return False

    try:
        pdf = pypdfium2.PdfDocument(ruta)
        page = pdf[0]
        bitmap = page.render(scale=1.5)
        pil_image = bitmap.to_pil()

        os.makedirs(config.RUTA_CACHE, exist_ok=True)

        buffer = io.BytesIO()
        pil_image.save(buffer, format="PNG")
        buffer.seek(0)

        with open(cache_path, "wb") as f:
            f.write(buffer.getvalue())

        buffer.seek(0)
        pdf.close()

        await api_call_with_retry(
            lambda: context.bot.send_photo(
                chat_id=chat_id,
                photo=InputFile(buffer, filename="preview.png"),
                caption=caption,
            )
        )
        return True
    except Exception as exc:
        logger.warning("No se pudo generar o enviar la previsualización del PDF %s: %s", ruta, exc)
        return False
