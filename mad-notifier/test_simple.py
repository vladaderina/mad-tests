import pytest
from unittest.mock import MagicMock, AsyncMock, patch
from main import AnomalyNotifier


class TestSimpleAnomalyNotifier:
    """Простые тесты для AnomalyNotifier"""

    def test_init_with_mocked_env(self):
        """Тест 1: Проверка инициализации с мокнутыми переменными окружения"""
        with patch.dict('os.environ', {
            'TELEGRAM_BOT_TOKEN': 'test_token',
            'TELEGRAM_CHAT_ID': 'test_chat_id'
        }):
            notifier = AnomalyNotifier()
            
            assert notifier is not None
            assert notifier.bot_token == 'test_token'
            assert notifier.chat_id == 'test_chat_id'

    def test_format_datetime_simple(self):
        """Тест 2: Проверка форматирования даты"""
        with patch.dict('os.environ', {
            'TELEGRAM_BOT_TOKEN': 'test_token',
            'TELEGRAM_CHAT_ID': 'test_chat_id'
        }):
            notifier = AnomalyNotifier()
            
            result = notifier._format_datetime(None)
            assert result == "не указано"
            
            from datetime import datetime
            test_date = datetime(2023, 12, 15, 10, 30, 45)
            result = notifier._format_datetime(test_date)
            assert "2023" in result
            assert "10:30:45" in result

    @pytest.mark.asyncio
    async def test_healthcheck_simple(self):
        """Тест 3: Проверка healthcheck endpoint"""
        with patch.dict('os.environ', {
            'TELEGRAM_BOT_TOKEN': 'test_token',
            'TELEGRAM_CHAT_ID': 'test_chat_id'
        }):
            notifier = AnomalyNotifier()
            
            mock_request = MagicMock()
            
            response = await notifier.handle_healthcheck(mock_request)
            
            assert response.status == 200