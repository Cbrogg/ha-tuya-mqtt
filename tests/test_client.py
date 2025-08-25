"""Тесты для клиента Tuya."""

from unittest.mock import Mock, patch

import pytest

from tuya_bridge.client import TuyaClient, TuyaClientError
from tuya_bridge.models import DeviceCategory, DeviceConfig, ProtocolVersion


class TestTuyaClient:
    """Тесты для клиента Tuya."""

    def test_client_initialization(self):
        """Тест инициализации клиента."""
        device_config = DeviceConfig(
            id="test_device",
            name="Test Device",
            ip="192.168.1.100",
            local_key="test_key",
            version=ProtocolVersion.V33,
            category=DeviceCategory.PC,
        )

        client = TuyaClient(device_config, timeout=15, max_retries=5)

        assert client.config == device_config
        assert client.timeout == 15
        assert client.max_retries == 5
        assert client._device is None
        assert client._last_status is None

    @patch("tuya_bridge.client.OutletDevice")
    def test_create_device_outlet(self, mock_outlet_class):
        """Тест создания устройства типа OutletDevice."""
        device_config = DeviceConfig(
            id="test_device",
            name="Test Device",
            ip="192.168.1.100",
            local_key="test_key",
            version=ProtocolVersion.V33,
            category=DeviceCategory.PC,
        )

        mock_device = Mock()
        mock_outlet_class.return_value = mock_device

        client = TuyaClient(device_config)
        result = client._create_device()

        assert result == mock_device
        mock_outlet_class.assert_called_once_with(
            dev_id="test_device",
            address="192.168.1.100",
            local_key="test_key",
            version="3.3",
        )
        mock_device.set_socketTimeout.assert_called_once_with(10)

    @patch("tuya_bridge.client.Device")
    def test_create_device_generic(self, mock_generic_class):
        """Тест создания устройства типа GenericDevice."""
        device_config = DeviceConfig(
            id="test_device",
            name="Test Device",
            ip="192.168.1.100",
            local_key="test_key",
            version=ProtocolVersion.V33,
            category=DeviceCategory.LIGHT,
        )

        mock_device = Mock()
        mock_generic_class.return_value = mock_device

        client = TuyaClient(device_config)
        result = client._create_device()

        assert result == mock_device
        mock_generic_class.assert_called_once_with(
            dev_id="test_device",
            address="192.168.1.100",
            local_key="test_key",
            version="3.3",
        )
        mock_device.set_socketTimeout.assert_called_once_with(10)

    @patch("tuya_bridge.client.OutletDevice")
    def test_create_device_error(self, mock_outlet_class):
        """Тест ошибки создания устройства."""
        device_config = DeviceConfig(
            id="test_device",
            name="Test Device",
            ip="192.168.1.100",
            local_key="test_key",
            version=ProtocolVersion.V33,
            category=DeviceCategory.PC,
        )

        mock_outlet_class.side_effect = Exception("Connection failed")

        client = TuyaClient(device_config)

        with pytest.raises(TuyaClientError, match="Не удалось создать устройство"):
            client._create_device()

    @patch.object(TuyaClient, "_create_device")
    def test_status_success(self, mock_create_device):
        """Тест успешного получения статуса."""
        device_config = DeviceConfig(
            id="test_device",
            name="Test Device",
            ip="192.168.1.100",
            local_key="test_key",
            version=ProtocolVersion.V33,
            category=DeviceCategory.PC,
        )

        mock_device = Mock()
        mock_device.status.return_value = {
            "dps": {"1": True, "19": 100},
            "version": "1.0",
        }
        mock_create_device.return_value = mock_device

        client = TuyaClient(device_config)
        result = client.status()

        assert result["dps"]["1"] is True
        assert result["dps"]["19"] == 100
        assert result["version"] == "1.0"
        assert client._last_status == result
        mock_device.status.assert_called_once()

    @patch.object(TuyaClient, "_create_device")
    def test_status_empty_response(self, mock_create_device):
        """Тест пустого ответа от устройства."""
        device_config = DeviceConfig(
            id="test_device",
            name="Test Device",
            ip="192.168.1.100",
            local_key="test_key",
            version=ProtocolVersion.V33,
            category=DeviceCategory.PC,
        )

        mock_device = Mock()
        mock_device.status.return_value = None
        mock_create_device.return_value = mock_device

        client = TuyaClient(device_config)

        from tenacity import RetryError

        with pytest.raises(RetryError):
            client.status()

    @patch.object(TuyaClient, "_create_device")
    def test_status_device_error(self, mock_create_device):
        """Тест ошибки устройства."""
        device_config = DeviceConfig(
            id="test_device",
            name="Test Device",
            ip="192.168.1.100",
            local_key="test_key",
            version=ProtocolVersion.V33,
            category=DeviceCategory.PC,
        )

        mock_device = Mock()
        mock_device.status.return_value = {
            "Error": True,
            "Err": "Device not responding",
        }
        mock_create_device.return_value = mock_device

        client = TuyaClient(device_config)

        from tenacity import RetryError

        with pytest.raises(RetryError):
            client.status()

    @patch.object(TuyaClient, "_create_device")
    def test_status_exception(self, mock_create_device):
        """Тест исключения при получении статуса."""
        device_config = DeviceConfig(
            id="test_device",
            name="Test Device",
            ip="192.168.1.100",
            local_key="test_key",
            version=ProtocolVersion.V33,
            category=DeviceCategory.PC,
        )

        mock_device = Mock()
        mock_device.status.side_effect = Exception("Network error")
        mock_create_device.return_value = mock_device

        client = TuyaClient(device_config)

        from tenacity import RetryError

        with pytest.raises(RetryError):
            client.status()

        # Устройство должно быть сброшено
        assert client._device is None

    @patch.object(TuyaClient, "_create_device")
    def test_set_value_bool(self, mock_create_device):
        """Тест установки булевого значения."""
        device_config = DeviceConfig(
            id="test_device",
            name="Test Device",
            ip="192.168.1.100",
            local_key="test_key",
            version=ProtocolVersion.V33,
            category=DeviceCategory.PC,
        )

        mock_device = Mock()
        mock_device.set_value.return_value = True
        mock_create_device.return_value = mock_device

        client = TuyaClient(device_config)
        result = client.set_value(1, True)

        assert result is True
        mock_device.set_value.assert_called_once_with(1, True)

    @patch.object(TuyaClient, "_create_device")
    def test_set_value_int(self, mock_create_device):
        """Тест установки целого значения."""
        device_config = DeviceConfig(
            id="test_device",
            name="Test Device",
            ip="192.168.1.100",
            local_key="test_key",
            version=ProtocolVersion.V33,
            category=DeviceCategory.PC,
        )

        mock_device = Mock()
        mock_device.set_value.return_value = True
        mock_create_device.return_value = mock_device

        client = TuyaClient(device_config)
        result = client.set_value(2, 128)

        assert result is True
        mock_device.set_value.assert_called_once_with(2, 128)

    @patch.object(TuyaClient, "_create_device")
    def test_set_value_float(self, mock_create_device):
        """Тест установки дробного значения."""
        device_config = DeviceConfig(
            id="test_device",
            name="Test Device",
            ip="192.168.1.100",
            local_key="test_key",
            version=ProtocolVersion.V33,
            category=DeviceCategory.PC,
        )

        mock_device = Mock()
        mock_device.set_value.return_value = True
        mock_create_device.return_value = mock_device

        client = TuyaClient(device_config)
        result = client.set_value(3, 50.5)

        assert result is True
        mock_device.set_value.assert_called_once_with(3, 50)

    @patch.object(TuyaClient, "_create_device")
    def test_set_value_string(self, mock_create_device):
        """Тест установки строкового значения."""
        device_config = DeviceConfig(
            id="test_device",
            name="Test Device",
            ip="192.168.1.100",
            local_key="test_key",
            version=ProtocolVersion.V33,
            category=DeviceCategory.PC,
        )

        mock_device = Mock()
        mock_device.set_value.return_value = True
        mock_create_device.return_value = mock_device

        client = TuyaClient(device_config)
        result = client.set_value(4, "test_value")

        assert result is True
        mock_device.set_value.assert_called_once_with(4, "test_value")

    @patch.object(TuyaClient, "_create_device")
    def test_set_value_failure(self, mock_create_device):
        """Тест неудачной установки значения."""
        device_config = DeviceConfig(
            id="test_device",
            name="Test Device",
            ip="192.168.1.100",
            local_key="test_key",
            version=ProtocolVersion.V33,
            category=DeviceCategory.PC,
        )

        mock_device = Mock()
        mock_device.set_value.return_value = False
        mock_create_device.return_value = mock_device

        client = TuyaClient(device_config)

        from tenacity import RetryError

        with pytest.raises(RetryError):
            client.set_value(1, True)

    @patch.object(TuyaClient, "_create_device")
    def test_set_value_exception(self, mock_create_device):
        """Тест исключения при установке значения."""
        device_config = DeviceConfig(
            id="test_device",
            name="Test Device",
            ip="192.168.1.100",
            local_key="test_key",
            version=ProtocolVersion.V33,
            category=DeviceCategory.PC,
        )

        mock_device = Mock()
        mock_device.set_value.side_effect = Exception("Network error")
        mock_create_device.return_value = mock_device

        client = TuyaClient(device_config)

        from tenacity import RetryError

        with pytest.raises(RetryError):
            client.set_value(1, True)

        # Устройство должно быть сброшено
        assert client._device is None

    @patch.object(TuyaClient, "status")
    def test_get_dps_success(self, mock_status):
        """Тест успешного получения DPS."""
        device_config = DeviceConfig(
            id="test_device",
            name="Test Device",
            ip="192.168.1.100",
            local_key="test_key",
            version=ProtocolVersion.V33,
            category=DeviceCategory.PC,
        )

        mock_status.return_value = {"dps": {"1": True, "19": 100, "20": 2200}}

        client = TuyaClient(device_config)
        result = client.get_dps()

        assert "1" in result
        assert "19" in result
        assert "20" in result
        assert result["1"]["value"] is True
        assert result["19"]["value"] == 100
        assert result["20"]["value"] == 2200

    @patch.object(TuyaClient, "status")
    def test_get_dps_with_mapping(self, mock_status):
        """Тест получения DPS с маппингом."""
        device_config = DeviceConfig(
            id="test_device",
            name="Test Device",
            ip="192.168.1.100",
            local_key="test_key",
            version=ProtocolVersion.V33,
            category=DeviceCategory.PC,
        )

        # Добавляем маппинг
        from tuya_bridge.models import DataPointMapping, DataPointType

        device_config.mapping[1] = DataPointMapping(
            code="switch_1", type=DataPointType.BOOL
        )
        device_config.mapping[19] = DataPointMapping(
            code="cur_power", type=DataPointType.INT, unit="W"
        )

        mock_status.return_value = {"dps": {"1": True, "19": 100}}

        client = TuyaClient(device_config)
        result = client.get_dps()

        assert result["1"]["code"] == "switch_1"
        assert result["1"]["type"] == "bool"
        assert result["19"]["code"] == "cur_power"
        assert result["19"]["type"] == "int"
        assert result["19"]["unit"] == "W"

    @patch.object(TuyaClient, "status")
    def test_get_dps_exception(self, mock_status):
        """Тест исключения при получении DPS."""
        device_config = DeviceConfig(
            id="test_device",
            name="Test Device",
            ip="192.168.1.100",
            local_key="test_key",
            version=ProtocolVersion.V33,
            category=DeviceCategory.PC,
        )

        mock_status.side_effect = Exception("Status error")

        client = TuyaClient(device_config)

        with pytest.raises(TuyaClientError, match="Не удалось получить DPS"):
            client.get_dps()

    @patch.object(TuyaClient, "status")
    def test_is_online_true(self, mock_status):
        """Тест проверки онлайн статуса - устройство доступно."""
        device_config = DeviceConfig(
            id="test_device",
            name="Test Device",
            ip="192.168.1.100",
            local_key="test_key",
            version=ProtocolVersion.V33,
            category=DeviceCategory.PC,
        )

        mock_status.return_value = {"dps": {"1": True}}

        client = TuyaClient(device_config)
        result = client.is_online()

        assert result is True

    @patch.object(TuyaClient, "status")
    def test_is_online_false(self, mock_status):
        """Тест проверки онлайн статуса - устройство недоступно."""
        device_config = DeviceConfig(
            id="test_device",
            name="Test Device",
            ip="192.168.1.100",
            local_key="test_key",
            version=ProtocolVersion.V33,
            category=DeviceCategory.PC,
        )

        mock_status.side_effect = TuyaClientError("Connection failed")

        client = TuyaClient(device_config)
        result = client.is_online()

        assert result is False

    def test_close(self):
        """Тест закрытия соединения."""
        device_config = DeviceConfig(
            id="test_device",
            name="Test Device",
            ip="192.168.1.100",
            local_key="test_key",
            version=ProtocolVersion.V33,
            category=DeviceCategory.PC,
        )

        client = TuyaClient(device_config)
        client._device = Mock()  # Имитируем созданное устройство

        client.close()

        assert client._device is None


class TestTuyaClientError:
    """Тесты для ошибок клиента Tuya."""

    def test_error_creation(self):
        """Тест создания ошибки."""
        error = TuyaClientError("Test error message")
        assert str(error) == "Test error message"

    def test_error_inheritance(self):
        """Тест наследования ошибки."""
        error = TuyaClientError("Test error")
        assert isinstance(error, Exception)
