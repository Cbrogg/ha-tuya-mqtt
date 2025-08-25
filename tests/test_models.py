"""Тесты для моделей данных."""

import pytest
from pydantic import ValidationError

from tuya_bridge.models import (
    BridgeConfig,
    ConfigFile,
    DataPointMapping,
    DataPointType,
    DeviceCategory,
    DeviceConfig,
    ProtocolVersion,
)


class TestProtocolVersion:
    """Тесты для версий протокола."""

    def test_valid_versions(self):
        """Тест валидных версий протокола."""
        assert ProtocolVersion.V31 == "3.1"
        assert ProtocolVersion.V33 == "3.3"
        assert ProtocolVersion.V34 == "3.4"
        assert ProtocolVersion.V35 == "3.5"

    def test_version_creation(self):
        """Тест создания версии протокола."""
        version = ProtocolVersion("3.3")
        assert version == ProtocolVersion.V33


class TestDeviceCategory:
    """Тесты для категорий устройств."""

    def test_valid_categories(self):
        """Тест валидных категорий."""
        assert DeviceCategory.PC == "pc"
        assert DeviceCategory.TGQ == "tgq"
        assert DeviceCategory.LIGHT == "light"
        assert DeviceCategory.COVER == "cover"
        assert DeviceCategory.CLIMATE == "climate"
        assert DeviceCategory.GENERIC == "generic"


class TestDataPointType:
    """Тесты для типов datapoint."""

    def test_valid_types(self):
        """Тест валидных типов."""
        assert DataPointType.BOOL == "bool"
        assert DataPointType.INT == "int"
        assert DataPointType.ENUM == "enum"
        assert DataPointType.JSON == "json"


class TestDataPointMapping:
    """Тесты для маппинга datapoint."""

    def test_valid_mapping(self):
        """Тест валидного маппинга."""
        mapping = DataPointMapping(code="switch_1", type=DataPointType.BOOL)
        assert mapping.code == "switch_1"
        assert mapping.type == DataPointType.BOOL
        assert mapping.unit is None
        assert mapping.scale == 1.0

    def test_mapping_with_optional_fields(self):
        """Тест маппинга с опциональными полями."""
        mapping = DataPointMapping(
            code="cur_power",
            type=DataPointType.INT,
            unit="W",
            scale=1.0,
            min_value=0,
            max_value=1000,
        )
        assert mapping.unit == "W"
        assert mapping.scale == 1.0
        assert mapping.min_value == 0
        assert mapping.max_value == 1000


class TestDeviceConfig:
    """Тесты для конфигурации устройства."""

    def test_valid_device_config(self):
        """Тест валидной конфигурации устройства."""
        config = DeviceConfig(
            id="test_device_123",
            name="Test Device",
            ip="192.168.1.100",
            local_key="test_key_123",
            version=ProtocolVersion.V33,
            category=DeviceCategory.PC,
        )
        assert config.id == "test_device_123"
        assert config.name == "Test Device"
        assert config.ip == "192.168.1.100"
        assert config.local_key == "test_key_123"
        assert config.version == ProtocolVersion.V33
        assert config.category == DeviceCategory.PC
        assert config.mapping == {}

    def test_device_config_with_mapping(self):
        """Тест конфигурации устройства с маппингом."""
        mapping = {1: DataPointMapping(code="switch_1", type=DataPointType.BOOL)}

        config = DeviceConfig(
            id="test_device_456",
            name="Test Device with Mapping",
            ip="192.168.1.101",
            local_key="test_key_456",
            version=ProtocolVersion.V33,
            category=DeviceCategory.TGQ,
            mapping=mapping,
        )

        assert len(config.mapping) == 1
        assert config.mapping[1].code == "switch_1"

    def test_invalid_ip_address(self):
        """Тест невалидного IP адреса."""
        with pytest.raises(ValidationError):
            DeviceConfig(
                id="test_device",
                name="Test Device",
                ip="invalid_ip",
                local_key="test_key",
                version=ProtocolVersion.V33,
                category=DeviceCategory.PC,
            )

    def test_valid_ip_addresses(self):
        """Тест валидных IP адресов."""
        valid_ips = ["192.168.1.1", "10.0.0.1", "172.16.0.1", "127.0.0.1"]

        for ip in valid_ips:
            config = DeviceConfig(
                id="test_device",
                name="Test Device",
                ip=ip,
                local_key="test_key",
                version=ProtocolVersion.V33,
                category=DeviceCategory.PC,
            )
            assert config.ip == ip


class TestBridgeConfig:
    """Тесты для конфигурации моста."""

    def test_default_bridge_config(self):
        """Тест конфигурации моста по умолчанию."""
        config = BridgeConfig()
        assert config.poll_interval_sec == 5
        assert config.reconnect_backoff == [1, 2, 5, 10]
        assert config.default_protocol_version == ProtocolVersion.V33
        assert config.timeout_sec == 10
        assert config.max_retries == 3

    def test_custom_bridge_config(self):
        """Тест пользовательской конфигурации моста."""
        config = BridgeConfig(poll_interval_sec=10, timeout_sec=20, max_retries=5)
        assert config.poll_interval_sec == 10
        assert config.timeout_sec == 20
        assert config.max_retries == 5


class TestConfigFile:
    """Тесты для конфигурационного файла."""

    def test_valid_config_file(self):
        """Тест валидного конфигурационного файла."""
        config = ConfigFile(version="1", bridge=BridgeConfig(), devices=[])
        assert config.version == "1"
        assert isinstance(config.bridge, BridgeConfig)
        assert config.devices == []

    def test_config_file_with_devices(self):
        """Тест конфигурационного файла с устройствами."""
        device = DeviceConfig(
            id="test_device",
            name="Test Device",
            ip="192.168.1.100",
            local_key="test_key",
            version=ProtocolVersion.V33,
            category=DeviceCategory.PC,
        )

        config = ConfigFile(version="1", bridge=BridgeConfig(), devices=[device])

        assert len(config.devices) == 1
        assert config.devices[0].id == "test_device"
