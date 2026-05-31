import os
import config
import replicate
import logging

os.environ["REPLICATE_API_TOKEN"] = config.REPLICATE_API_TOKEN

logger = logging.getLogger(__name__)

async def generate_image(prompt: str) -> str:
    import urllib.parse
    encoded = urllib.parse.quote(prompt)
    return f"https://image.pollinations.ai/prompt/{encoded}?width=1024&height=1024&nologo=true"
async def analyze_image(image_url: str) -> str:
    try:
        import config
        from groq import AsyncGroq
        client = AsyncGroq(api_key=config.GROQ_API_KEY)
        response = await client.chat.completions.create(
            model="meta-llama/llama-4-scout-17b-16e-instruct",
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "image_url", "image_url": {"url": image_url}},
                        {"type": "text", "text": "Опиши что на этом изображении на русском языке."}
                    ]
                }
            ]
        )
        return response.choices[0].message.content
    except Exception as e:
        logger.error(f"Ошибка анализа: {e}")
        return "Не удалось проанализировать изображение."