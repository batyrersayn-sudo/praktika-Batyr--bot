import os
import logging
import tempfile
from groq import AsyncGroq
import config

logger = logging.getLogger(__name__)

async def transcribe_voice(file_path: str) -> str:
    """Транскрибируем голосовое сообщение через Groq Whisper"""
    try:
        # Конвертируем ogg в wav через ffmpeg
        wav_path = file_path.replace(".ogg", ".wav")
        os.system(f'ffmpeg -i "{file_path}" "{wav_path}" -y -loglevel quiet')

        client = AsyncGroq(api_key=config.GROQ_API_KEY)

        with open(wav_path, "rb") as f:
            transcription = await client.audio.transcriptions.create(
                file=("audio.wav", f),
                model="whisper-large-v3",
                language="ru"
            )

        # Удаляем временные файлы
        os.remove(file_path)
        os.remove(wav_path)

        return transcription.text

    except Exception as e:
        logger.error(f"Whisper ошибка: {e}")
        return f"Ошибка распознавания: {e}"
