import pytest
import asyncio
import json
from unittest.mock import AsyncMock, MagicMock, patch
from aiohttp import web, web_request
from datetime import datetime, timezone
from freezegun import freeze_time

class TestAnomalyNotifier:
    """Тесты для класса AnomalyNotifier."""

    def test_init_success(self, notifier):
        """Тест успешной инициализации."""
        assert notifier is not None
        assert notifier.port == 8000
        assert notifier.bot_token == 'test_token'
        assert notifier.chat_id == 'test_chat_id'
        assert notifier.debug is False

    def test_init_missing_required_env(self):
        """Тест инициализации с отсутствующими переменными окружения."""
        with patch.dict('os.environ', {}, clear=True):
            with pytest.raises(ValueError, match="TELEGRAM_BOT_TOKEN must be set"):
                from main import AnomalyNotifier
                AnomalyNotifier()

    def test_init_missing_chat_id(self):
        """Тест инициализации с отсутствующим CHAT_ID."""
        with patch.dict('os.environ', {
            'TELEGRAM_BOT_TOKEN': 'test_token'
        }, clear=True):
            with pytest.raises(ValueError, match="TELEGRAM_CHAT_ID must be set"):
                from main import AnomalyNotifier
                AnomalyNotifier()

    def test_templates_initialized(self, notifier):
        """Тест инициализации шаблонов."""
        assert 'start' in notifier.templates
        assert 'end' in notifier.templates
        assert 'anomaly_type' in notifier.templates['start'].placeholders
        assert 'metric_name' in notifier.templates['start'].placeholders

    @pytest.mark.asyncio
    async def test_handle_healthcheck(self, notifier):
        """Тест healthcheck endpoint."""
        request = MagicMock(spec=web_request.Request)
        response = await notifier.handle_healthcheck(request)
        
        assert response.status == 200
        data = response.json
        assert data['status'] == 'ok'

    @pytest.mark.asyncio
    async def test_handle_anomaly_valid_data_start(self, notifier):
        """Тест обработки валидных данных об аномалии (start)."""
        request = MagicMock(spec=web_request.Request)
        request.json = AsyncMock(return_value={
            'action': 'start',
            'id': 'test-123',
            'anomaly_type': 'spike',
            'metric_name': 'cpu_usage',
            'start_time': '2024-01-01T10:00:00Z',
            'description': 'Test anomaly'
        })

        with patch.object(notifier, '_process_anomaly', AsyncMock()) as mock_process:
            response = await notifier.handle_anomaly(request)
            
            assert response.status == 200
            mock_process.assert_called_once()

    @pytest.mark.asyncio
    async def test_handle_anomaly_valid_data_end(self, notifier):
        """Тест обработки валидных данных об аномалии (end)."""
        request = MagicMock(spec=web_request.Request)
        request.json = AsyncMock(return_value={
            'action': 'end',
            'id': 'test-123',
            'anomaly_type': 'spike',
            'metric_name': 'cpu_usage',
            'start_time': '2024-01-01T10:00:00Z',
            'end_time': '2024-01-01T10:05:00Z'
        })

        with patch.object(notifier, '_process_anomaly', AsyncMock()) as mock_process:
            response = await notifier.handle_anomaly(request)
            
            assert response.status == 200
            mock_process.assert_called_once()

    @pytest.mark.asyncio
    async def test_handle_anomaly_missing_required_fields(self, notifier):
        """Тест обработки данных с отсутствующими обязательными полями."""
        request = MagicMock(spec=web_request.Request)
        request.json = AsyncMock(return_value={
            'action': 'start'
            # missing 'id', 'anomaly_type', 'metric_name'
        })

        response = await notifier.handle_anomaly(request)
        
        assert response.status == 400
        assert 'error' in response.json

    @pytest.mark.asyncio
    async def test_handle_anomaly_invalid_json(self, notifier):
        """Тест обработки невалидного JSON."""
        request = MagicMock(spec=web_request.Request)
        request.json = AsyncMock(side_effect=json.JSONDecodeError("Invalid JSON", "doc", 0))

        response = await notifier.handle_anomaly(request)
        
        assert response.status == 400
        assert 'error' in response.json

    @pytest.mark.asyncio
    async def test_handle_anomaly_unexpected_error(self, notifier):
        """Тест обработки непредвиденной ошибки."""
        request = MagicMock(spec=web_request.Request)
        request.json = AsyncMock(side_effect=Exception("Unexpected error"))

        response = await notifier.handle_anomaly(request)
        
        assert response.status == 500
        assert 'error' in response.json

    def test_format_datetime_utc(self, notifier):
        """Тест форматирования UTC datetime."""
        test_dt = datetime(2024, 1, 1, 10, 0, 0, tzinfo=timezone.utc)
        formatted = notifier._format_datetime(test_dt)
        
        assert '2024' in formatted
        assert '10:00:00' in formatted
        assert 'UTC' in formatted

    def test_format_datetime_string_utc(self, notifier):
        """Тест форматирования строки с UTC временем."""
        formatted = notifier._format_datetime('2024-01-01T10:00:00Z')
        assert '2024' in formatted
        assert '10:00:00' in formatted

    def test_format_datetime_string_with_offset(self, notifier):
        """Тест форматирования строки со смещением."""
        formatted = notifier._format_datetime('2024-01-01T10:00:00+03:00')
        assert '2024' in formatted
        assert '07:00:00' in formatted  # Конвертируется в UTC

    def test_format_datetime_invalid_string(self, notifier):
        """Тест форматирования невалидной строки."""
        formatted = notifier._format_datetime('invalid-date')
        assert formatted == "неверный формат времени"

    def test_format_datetime_none(self, notifier):
        """Тест форматирования None."""
        formatted = notifier._format_datetime(None)
        assert formatted == "не указано"

    def test_prepare_telegram_text_normal(self, notifier):
        """Тест подготовки нормального текста."""
        test_text = "Test message"
        prepared = notifier._prepare_telegram_text(test_text)
        assert prepared == "Test message"

    def test_prepare_telegram_text_with_markdown(self, notifier):
        """Тест подготовки текста с markdown символами."""
        test_text = "Test *message* with _markdown_"
        prepared = notifier._prepare_telegram_text(test_text)
        assert '\\*' in prepared
        assert '\\_' in prepared

    def test_prepare_telegram_text_empty(self, notifier):
        """Тест подготовки пустого текста."""
        prepared = notifier._prepare_telegram_text('')
        assert prepared == ''

    def test_prepare_telegram_text_too_long(self, notifier):
        """Тест подготовки слишком длинного текста."""
        long_text = 'x' * 5000
        prepared = notifier._prepare_telegram_text(long_text)
        assert len(prepared) <= 4096
        assert '... [сообщение сокращено]' in prepared

    @pytest.mark.asyncio
    async def test_send_telegram_message_success(self, notifier, mock_http_session):
        """Тест успешной отправки сообщения в Telegram."""
        mock_response = MagicMock()
        mock_response.status = 200
        mock_response.json = AsyncMock(return_value={'ok': True})
        
        mock_http_session.return_value.post.return_value.__aenter__ = AsyncMock(return_value=mock_response)
        mock_http_session.return_value.post.return_value.__aexit__ = AsyncMock()
        
        success = await notifier._send_telegram_message("Test message")
        assert success is True

    @pytest.mark.asyncio
    async def test_send_telegram_message_failure(self, notifier, mock_http_session):
        """Тест неуспешной отправки сообщения в Telegram."""
        mock_response = MagicMock()
        mock_response.status = 400
        mock_response.json = AsyncMock(return_value={'ok': False, 'description': 'Error'})
        
        mock_http_session.return_value.post.return_value.__aenter__ = AsyncMock(return_value=mock_response)
        mock_http_session.return_value.post.return_value.__aexit__ = AsyncMock()
        
        success = await notifier._send_telegram_message("Test message")
        assert success is False

    @pytest.mark.asyncio
    async def test_send_telegram_message_network_error(self, notifier, mock_http_session):
        """Тест ошибки сети при отправке в Telegram."""
        mock_http_session.return_value.post.side_effect = Exception("Network error")
        
        success = await notifier._send_telegram_message("Test message")
        assert success is False

    @pytest.mark.asyncio
    async def test_process_anomaly_start_success(self, notifier, mock_http_session):
        """Тест успешной обработки аномалии (start)."""
        anomaly_data = {
            'action': 'start',
            'id': 'test-123',
            'anomaly_type': 'spike',
            'metric_name': 'cpu_usage',
            'start_time': '2024-01-01T10:00:00Z',
            'description': 'Test anomaly'
        }

        mock_response = MagicMock()
        mock_response.status = 200
        mock_response.json = AsyncMock(return_value={'ok': True})
        
        mock_http_session.return_value.post.return_value.__aenter__ = AsyncMock(return_value=mock_response)
        mock_http_session.return_value.post.return_value.__aexit__ = AsyncMock()

        await notifier._process_anomaly(anomaly_data)

    @pytest.mark.asyncio
    async def test_process_anomaly_end_success(self, notifier, mock_http_session):
        """Тест успешной обработки аномалии (end)."""
        anomaly_data = {
            'action': 'end',
            'id': 'test-123',
            'anomaly_type': 'spike',
            'metric_name': 'cpu_usage',
            'start_time': '2024-01-01T10:00:00Z',
            'end_time': '2024-01-01T10:05:00Z'
        }

        mock_response = MagicMock()
        mock_response.status = 200
        mock_response.json = AsyncMock(return_value={'ok': True})
        
        mock_http_session.return_value.post.return_value.__aenter__ = AsyncMock(return_value=mock_response)
        mock_http_session.return_value.post.return_value.__aexit__ = AsyncMock()

        await notifier._process_anomaly(anomaly_data)

    @pytest.mark.asyncio
    async def test_process_anomaly_send_failure(self, notifier, mock_http_session):
        """Тест обработки аномалии с ошибкой отправки."""
        anomaly_data = {
            'action': 'start',
            'id': 'test-123',
            'anomaly_type': 'spike',
            'metric_name': 'cpu_usage',
            'start_time': '2024-01-01T10:00:00Z'
        }

        mock_response = MagicMock()
        mock_response.status = 400
        mock_response.json = AsyncMock(return_value={'ok': False})
        
        mock_http_session.return_value.post.return_value.__aenter__ = AsyncMock(return_value=mock_response)
        mock_http_session.return_value.post.return_value.__aexit__ = AsyncMock()

        await notifier._process_anomaly(anomaly_data)

    @pytest.mark.asyncio
    async def test_process_anomaly_invalid_data(self, notifier):
        """Тест обработки невалидных данных аномалии."""
        anomaly_data = {
            'action': 'start',
            'id': 'test-123',
            'anomaly_type': 'spike',
            'metric_name': 'cpu_usage',
            'start_time': 'invalid-date'  # Невалидная дата
        }

        await notifier._process_anomaly(anomaly_data)

    @pytest.mark.asyncio
    async def test_server_lifecycle(self, notifier):
        """Тест жизненного цикла сервера."""
        with patch('aiohttp.web.AppRunner') as mock_runner, \
             patch('aiohttp.web.TCPSite') as mock_site:
            
            mock_runner_instance = AsyncMock()
            mock_runner.return_value = mock_runner_instance
            
            mock_site_instance = AsyncMock()
            mock_site.return_value = mock_site_instance
            
            # Тест запуска
            await notifier.start_server()
            mock_runner_instance.setup.assert_called_once()
            mock_site_instance.start.assert_called_once()
            
            # Тест остановки
            await notifier.stop_server()
            mock_runner_instance.cleanup.assert_called_once()

    def test_validate_config_success(self, notifier):
        """Тест успешной валидации конфигурации."""
        # Должен пройти без исключений
        notifier._validate_config()

    def test_validate_config_missing_token(self):
        """Тест валидации с отсутствующим токеном."""
        with patch.dict('os.environ', {
            'TELEGRAM_CHAT_ID': 'test_chat_id'
        }, clear=True):
            from main import AnomalyNotifier
            with pytest.raises(ValueError, match="TELEGRAM_BOT_TOKEN must be set"):
                notifier = AnomalyNotifier()
                notifier._validate_config()

    def test_validate_config_missing_chat_id(self):
        """Тест валидации с отсутствующим chat_id."""
        with patch.dict('os.environ', {
            'TELEGRAM_BOT_TOKEN': 'test_token'
        }, clear=True):
            from main import AnomalyNotifier
            with pytest.raises(ValueError, match="TELEGRAM_CHAT_ID must be set"):
                notifier = AnomalyNotifier()
                notifier._validate_config()