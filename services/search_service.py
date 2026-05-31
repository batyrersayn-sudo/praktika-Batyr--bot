import logging
import time
from duckduckgo_search import DDGS

logger = logging.getLogger(__name__)

# Простой кэш в памяти: {query: (result, timestamp)}
search_cache = {}
CACHE_TTL = 3600  # 1 час

def get_cached(query: str):
    if query in search_cache:
        result, timestamp = search_cache[query]
        if time.time() - timestamp < CACHE_TTL:
            logger.info(f"Кэш HIT: {query}")
            return result
        else:
            del search_cache[query]
    return None

def set_cache(query: str, result: list):
    search_cache[query] = (result, time.time())
    logger.info(f"Кэш SET: {query}")

def search_web(query: str, max_results: int = 4) -> list:
    """Поиск в сети через DDGS с кэшированием результатов"""
    # Очищаем запрос от лишних символов
    clean_query = query.strip("?.,! ")
    if not clean_query:
        return []

    cached = get_cached(clean_query)
    if cached:
        return cached

    try:
        logger.info(f"Запуск веб-поиска DDGS для: {clean_query}")
        with DDGS() as ddgs:
            results = list(ddgs.text(clean_query, max_results=max_results))
            
            formatted = []
            for r in results:
                # Безопасно вытягиваем данные (ссылка в DDGS может быть как в 'href', так и в 'url')
                url = r.get("href") or r.get("url") or ""
                formatted.append({
                    "title": r.get("title", ""),
                    "url": url,
                    "snippet": r.get("body", "")
                })
                
            set_cache(clean_query, formatted)
            return formatted
    except Exception as e:
        logger.error(f"Ошибка при работе DuckDuckGo Search: {e}")
        return []

def format_results(results: list) -> str:
    """Форматирование списка результатов в единую строку для контекста ИИ"""
    if not results:
        return "Ничего не найдено по данному запросу."
    
    text = "АКТУАЛЬНЫЕ ДАННЫЕ ИЗ СЕТИ:\n"
    for r in results:
        text += f"- {r['snippet']} (Источник: {r['url']})\n"
    return text.strip()