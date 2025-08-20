import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from aiohttp import web, web_request, test_utils
from datetime import datetime, timezone

class TestIntegration:
    """Интеграционные тесты."""

    @pytest.mark.asyncio
    async def test_full_anomaly_processing_flow(self):
        """Тест полного цикла обработки аномалии."""
        with patch.dict('os.environ', {
            'TELEGRAM_BOT_TOKEN': 'test_token',
            'TELEGRAM_CHAT_ID': 'test_chat_id',
            'PORT': '8000'
        }):
            from main import AnomalyNotifier
            notifier = AnomalyNotifier()

            # Мок HTTP сессии для Telegram
            mock_response = MagicMock()
            mock_response.status = 200
            mock_response.json = AsyncMock(return_value={'ok': True})
            
            with patch('aiohttp.ClientSession') as mock_session:
                mock_session.return_value.__aenter__ = AsyncMock()
                mock_session.return_value.__aexit__ = AsyncMock()
                mock_session.return_value.post.return_value.__aenter__ = AsyncMock(return_value=mock_response)
                mock_session.return_value.post.return_value.__aexit__ = AsyncMock()

                # Создаем тестовый клиент
                client = test_utils.TestClient(notifier.app)
                await client.start_server()

                # Отправляем запрос
                anomaly_data = {
                    'action': 'start',
                    'id': 'test-123',
                    'anomaly_type': 'spike',
                    'metric_name': 'cpu_usage',
                    'start_time': '2024-01-01T10:00:00Z',
                    'description': 'Test anomaly'
                }

                resp = await client.post('/api/v1/anomalies', json=anomaly_data)
                
                assert resp.status == 200
                data = await resp.json()
                assert data['status'] == 'success'

                await client.close()

    @pytest.mark.asyncio
    async def test_healthcheck_endpoint(self):
        """Тест healthcheck endpoint через HTTP."""
        with patch.dict('os.environ', {
            'TELEGRAM_BOT_TOKEN': 'test_token',
            'TELEGRAM_CHAT_ID': 'test_chat_id',
            'PORT': '8000'
        }):
            from main import AnomalyNotifier
            notifier = AnomalyNotifier()

            client = test_utils.TestClient(notifier.app)
            await client.start_server()

            resp = await client.get('/health')
            
            assert resp.status == 200
            data = await resp.json()
            assert data['status'] == 'ok'

            await client.close()