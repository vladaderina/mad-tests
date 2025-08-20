import pytest
import asyncio
import os
from unittest.mock import AsyncMock, MagicMock, patch
from aiohttp import web, web_request
from datetime import datetime, timezone

@pytest.fixture
def notifier():
    """Фикстура для создания экземпляра AnomalyNotifier."""
    with patch.dict('os.environ', {
        'TELEGRAM_BOT_TOKEN': 'test_token',
        'TELEGRAM_CHAT_ID': 'test_chat_id',
        'PORT': '8000',
        'DEBUG': 'false'
    }):
        from main import AnomalyNotifier
        return AnomalyNotifier()

@pytest.fixture
def mock_http_session():
    """Фикстура для мока HTTP сессии."""
    with patch('aiohttp.ClientSession') as mock_session:
        mock_session.return_value.__aenter__ = AsyncMock()
        mock_session.return_value.__aexit__ = AsyncMock()
        yield mock_session

@pytest.fixture
def mock_logger():
    """Фикстура для мока логгера."""
    with patch('main.logger') as mock_logger:
        yield mock_logger

@pytest.fixture
def frozen_time():
    """Фикстура для заморозки времени."""
    from freezegun import freeze_time
    with freeze_time("2024-01-01 10:00:00"):
        yield

@pytest.fixture(autouse=True)
def cleanup_env():
    """Очистка переменных окружения перед каждым тестом."""
    original_env = os.environ.copy()
    yield
    os.environ.clear()
    os.environ.update(original_env)