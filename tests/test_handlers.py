import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from aiogram.types import Message, User, Chat

def make_message(text, user_id=123, username="testuser"):
    message = MagicMock(spec=Message)
    message.text = text
    message.from_user = MagicMock(spec=User)
    message.from_user.id = user_id
    message.from_user.username = username
    message.from_user.full_name = "Test User"
    message.chat = MagicMock(spec=Chat)
    message.chat.id = user_id
    message.bot = AsyncMock()
    message.answer = AsyncMock(return_value=MagicMock(edit_text=AsyncMock()))
    return message

@pytest.mark.asyncio
async def test_start_command():
    from handlers.common import cmd_start
    message = make_message("/start")
    with patch("handlers.common.upsert_user", new_callable=AsyncMock):
        await cmd_start(message)
    message.answer.assert_called_once()

@pytest.mark.asyncio
async def test_reset_command():
    from handlers.common import cmd_reset, dialog_history
    message = make_message("/reset")
    dialog_history[123] = [{"role": "user", "content": "test"}]
    await cmd_reset(message)
    assert dialog_history.get(123) == []

@pytest.mark.asyncio
async def test_rate_limiter_blocks():
    from utils.rate_limiter import RateLimiter
    limiter = RateLimiter()
    limiter.USER_LIMIT = 3
    for i in range(3):
        allowed, _ = limiter.is_allowed(999, 999)
        assert allowed == True
    allowed, reason = limiter.is_allowed(999, 999)
    assert allowed == False
