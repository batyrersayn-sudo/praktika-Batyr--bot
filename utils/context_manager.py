# utils/context_manager.py
from __future__ import annotations
 
MAX_TOKENS = 6000   # оставляем запас до 8K лимита модели
RESERVE = 1024      # место для ответа модели
 
 
def estimate_tokens(text: str) -> int:
    """Грубая оценка: ~4 символа = 1 токен (BPE-приближение)."""
    return max(1, len(text) // 4)
 
 
def count_history_tokens(history: list[dict]) -> int:
    """Считает токены всей истории."""
    return sum(estimate_tokens(m.get("content", "")) for m in history)
 
 
def trim_history(history: list[dict], max_tokens: int = MAX_TOKENS - RESERVE) -> list[dict]:
    """
    Обрезает историю с начала пока не влезет в лимит.
    Всегда сохраняет хотя бы последнее сообщение.
    """
    while len(history) > 1 and count_history_tokens(history) > max_tokens:
        history.pop(0)
    return history
 
 
def history_stats(history: list[dict]) -> dict:
    """Возвращает статистику по истории."""
    tokens = count_history_tokens(history)
    return {
        "messages": len(history),
        "tokens_used": tokens,
        "tokens_available": MAX_TOKENS - RESERVE - tokens,
        "limit": MAX_TOKENS,
    }