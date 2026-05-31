from groq import AsyncGroq
from duckduckgo_search import DDGS
import config
import logging
import wikipediaapi
from datetime import datetime

logger = logging.getLogger(__name__)

# Настройка мультиязычной Wikipedia с рабочим User-Agent
wiki_ru = wikipediaapi.Wikipedia(language='ru', user_agent='BatyrAI/1.0')
wiki_kk = wikipediaapi.Wikipedia(language='kk', user_agent='BatyrAI/1.0')

# Ключевые слова для определения простых фраз (чтобы не гонять поиск зря)
SIMPLE_KEYWORDS = ["привет", "пока", "спасибо", "ок", "окей", "да", "нет", "помоги", "здравствуй", "салам"]


class GroqService:
    def __init__(self):
        self.client = AsyncGroq(api_key=config.GROQ_API_KEY)
        self.model_smart = config.GROQ_MODEL
        self.model_fast = config.GROQ_MODEL_FAST

    def pick_model(self, text: str) -> str:
        if not text:
            return self.model_fast
        text_lower = text.lower()
        # Если запрос слишком короткий или это простое приветствие — используем быструю модель
        if len(text.strip()) < 20 or any(w in text_lower for w in SIMPLE_KEYWORDS):
            logger.info(f"Роутер: быстрая модель ({self.model_fast})")
            return self.model_fast
        logger.info(f"Роутер: умная модель ({self.model_smart})")
        return self.model_smart

    def needs_search(self, text: str) -> bool:
        if not text:
            return False
        text_lower = text.lower().strip()
        # Если это базовое приветствие/короткий текст, то интернет-поиск не нужен
        if len(text_lower) < 10 or any(w in text_lower for w in SIMPLE_KEYWORDS):
            return False
        # Для всех остальных содержательных вопросов принудительно включаем поиск данных
        return True

    def search_wikipedia(self, query: str) -> str:
        try:
            search_query = query.lower()
            # Очищаем входящий вопрос от мусорных фраз для точного совпадения в Википедии
            for w in ["кто такой", "кто такая", "где родился", "где он родился",
                      "где она родилась", "расскажи про", "расскажи о",
                      "откуда он", "откуда она", "биография", "что такое", "а именно"]:
                search_query = search_query.replace(w, "").strip()
            
            search_query = search_query.strip("?.,! ")

            # 1. Проверяем русскую Википедию напрямую по заголовку статьи
            page = wiki_ru.page(search_query.title())
            if page.exists() and len(page.summary) > 100:
                logger.info(f"Wikipedia RU нашёл статью: {page.title}")
                return f"ДАННЫЕ ИЗ WIKIPEDIA:\n{page.summary[:2000]}"

            # 2. Проверяем казахскую Википедию
            page_kk = wiki_kk.page(search_query.title())
            if page_kk.exists() and len(page_kk.summary) > 100:
                logger.info(f"Wikipedia KK нашёл статью: {page_kk.title}")
                return f"ДАННЫЕ ИЗ WIKIPEDIA (каз):\n{page_kk.summary[:2000]}"

            return ""
        except Exception as e:
            logger.error(f"Ошибка при поиске в Wikipedia API: {e}")
            return ""

    def search_internet(self, query: str) -> str:
        try:
            # Передаем в DDGS исключительно чистый запрос пользователя, без хвостов Ильяса
            clean_query = query.strip("?.,! ")
            
            logger.info(f"Запуск DDGS поиска с чистым запросом: {clean_query}")
            with DDGS() as ddgs:
                results = list(ddgs.text(clean_query, max_results=4))
                if not results:
                    return ""
                
                context = "АКТУАЛЬНЫЕ ДАННЫЕ ИЗ СЕТИ (DDGS):\n"
                for r in results:
                    context += f"- {r.get('body', '')}\n"
                return context
        except Exception as e:
            logger.error(f"Ошибка DDGS поиска: {e}")
            return ""

    def get_system_prompt(self) -> str:
        now = datetime.now()
        days_ru = ["понедельник", "вторник", "среда", "четверг", "пятница", "суббота", "воскресенье"]
        months_ru = ["января", "февраля", "марта", "апреля", "мая", "июня",
                     "июля", "августа", "сентября", "октября", "ноября", "декабря"]
        day_name = days_ru[now.weekday()]
        month_name = months_ru[now.month - 1]
        date_str = f"{now.day} {month_name} {now.year} года, {day_name}"
        
        return (
            f"Ты — ИИ-ассистент Batyr AI. Отвечаешь чётко, по делу, без лишней воды. "
            f"Сегодня {date_str}. Текущий год — {now.year}. "
            f"MCP означает Model Context Protocol — протокол для подключения инструментов к ИИ. "
            f"ПРАВИЛА — строго соблюдай:\n"
            f"1. Если тебе предоставлены данные из интернета или Wikipedia — используй ТОЛЬКО их, не добавляй ничего от себя.\n"
            f"2. Никогда не выдумывай даты, места рождения, имена, законы или годы событий.\n"
            f"3. Если информации в предоставленном тексте нет — честно скажи 'У меня нет точных данных по этому вопросу'.\n"
            f"4. Для Казахстана и казахских деятелей — опирайся исключительно на факты из предоставленного текста.\n"
            f"5. Отвечай строго на языке заданного вопроса (русский, казахский или английский).\n"
            f"6. На медицинские вопросы не ставь диагноз — рекомендуй обратиться к профильному врачу.\n"
            f"7. Лучше ответить 'не знаю', чем сгенерировать выдуманный факт.\n"
            f"8. Казахское ханство основано в 1465 году ханами Кереем и Жанибеком — это исторический факт.\n"
            f"9. Не путай разные страны, организации, законы и исторические периоды между собой."
        )

    async def get_response_stream(self, user_message: str, history: list = []):
        web_info = ""

        # Автоматический запуск поиска для обычных содержательных сообщений (без слэша)
        if self.needs_search(user_message):
            # Сначала пытаемся найти точную выжимку из Википедии
            web_info = self.search_wikipedia(user_message)
            # Если Википедия ничего не выдала — задействуем DDGS
            if not web_info:
                web_info = self.search_internet(user_message)

        # Упаковываем найденные данные в жесткие рамки контекста (Контекстный инжиниринг)
        user_content = user_message if user_message else ""
        if web_info:
            user_content = (
                f"=== ФАКТИЧЕСКИЕ ДАННЫЕ ИЗ ИНТЕРНЕТА ===\n"
                f"{web_info}\n"
                f"=== КОНЕЦ ПРЕДОСТАВЛЕННЫХ ДАННЫХ ===\n\n"
                f"ИНСТРУКЦИЯ ДЛЯ ОТВЕТА:\n"
                f"Ответь на вопрос пользователя, используя ТОЛЬКО предоставленные выше фактические данные. "
                f"Если в блоке данных нет прямого ответа на вопрос, или текста недостаточно, "
                f"ты ОБЯЗАН ответить строго фразой: 'У меня нет точных данных по этому вопросу'. "
                f"Тебе категорически запрещено выдумывать факты, даты, биографии или дополнять ответ своими догадками.\n\n"
                f"Вопрос пользователя: {user_message}"
            )

        messages = [{"role": "system", "content": self.get_system_prompt()}]
        messages.extend(history)
        messages.append({"role": "user", "content": user_content})

        primary_model = self.pick_model(user_message)
        fallback_model = self.model_fast if primary_model == self.model_smart else self.model_smart

        for model in [primary_model, fallback_model]:
            try:
                logger.info(f"Пробуем модель: {model}")
                stream = await self.client.chat.completions.create(
                    model=model,
                    messages=messages,
                    temperature=0.0,  # Жесткий детерминизм — никаких фантазий со стороны LLM
                    stream=True
                )
                async for chunk in stream:
                    delta = chunk.choices[0].delta.content
                    if delta:
                        yield delta
                return
            except Exception as e:
                logger.warning(f"Модель {model} недоступна или выдала ошибку: {e}. Переключаемся...")
                continue

        yield "Ошибка: все модели Groq сейчас недоступны. Попробуйте повторить запрос позже."

    async def get_response(self, user_message: str, history: list = []) -> str:
        result = ""
        async for chunk in self.get_response_stream(user_message, history):
            result += chunk
        return result