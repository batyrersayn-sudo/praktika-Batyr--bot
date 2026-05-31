import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from services.groq_service import GroqService
from services.search_service import format_results
from utils.rate_limiter import RateLimiter

service = GroqService()

@given(st.text(max_size=4096))
def test_needs_search_never_crashes(text):
    result = service.needs_search(text)
    assert isinstance(result, bool)

@given(st.text(max_size=4096))
def test_pick_model_always_valid(text):
    result = service.pick_model(text)
    assert result in [service.model_fast, service.model_smart]

@given(st.lists(st.fixed_dictionaries({"title": st.text(max_size=200), "url": st.text(max_size=200), "snippet": st.text(max_size=500)}), max_size=10))
def test_format_results_never_crashes(results):
    output = format_results(results)
    assert isinstance(output, str)

@given(st.integers(min_value=1, max_value=999999), st.integers(min_value=1, max_value=999999))
def test_rate_limiter_never_crashes(user_id, chat_id):
    limiter = RateLimiter()
    allowed, reason = limiter.is_allowed(user_id, chat_id)
    assert isinstance(allowed, bool)
    assert isinstance(reason, str)
