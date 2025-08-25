"""Тесты для сканера устройств."""

from unittest.mock import Mock, patch
import tempfile
import os
from pathlib import Path

from tuya_bridge.models import DeviceCategory, ProtocolVersion
from tuya_bridge.scanner import DeviceDiscovery, TuyaNetworkScanner


class TestTuyaNetworkScanner:
    """Тесты для сканера сети Tuya."""

    def test_scanner_initialization(self):
        """Тест инициализации сканера."""
        scanner = TuyaNetworkScanner(max_workers=5, timeout=10)
        assert scanner.max_workers == 5
        assert scanner.timeout == 10
        assert scanner.cache_file == Path.home() / ".tuya_cache.json"

    def test_detect_category_pc(self):
        """Тест определения категории розетки."""
        scanner = TuyaNetworkScanner()
        dps = {"1": True, "19": 100, "20": 2200}
        category = scanner._detect_category(dps)
        assert category == "pc"

    def test_detect_category_tgq(self):
        """Тест определения категории выключателя."""
        scanner = TuyaNetworkScanner()
        dps = {"1": True, "2": False}
        category = scanner._detect_category(dps)
        assert category == "tgq"

    def test_detect_category_light(self):
        """Тест определения категории лампы."""
        scanner = TuyaNetworkScanner()
        dps = {"1": True, "2": 128, "3": 50, "4": 0}
        category = scanner._detect_category(dps)
        assert category == "light"

    def test_detect_category_generic(self):
        """Тест определения универсальной категории."""
        scanner = TuyaNetworkScanner()
        dps = {"10": "unknown", "20": 123}
        category = scanner._detect_category(dps)
        assert category == "generic"

    def test_scan_range_valid(self):
        """Тест сканирования валидного диапазона IP."""
        scanner = TuyaNetworkScanner(max_workers=1, timeout=1)

        with patch.object(scanner, "scan_ips") as mock_scan_ips:
            mock_scan_ips.return_value = []
            result = scanner.scan_ip_range(
                "192.168.1.1", "192.168.1.3", "test_key", ProtocolVersion.V33
            )

            assert result == []
            mock_scan_ips.assert_called_once()

    def test_scan_range_invalid(self):
        """Тест сканирования невалидного диапазона IP."""
        scanner = TuyaNetworkScanner()
        result = scanner.scan_ip_range(
            "invalid", "invalid", "test_key", ProtocolVersion.V33
        )
        assert result == []

    def test_scan_range_reversed(self):
        """Тест сканирования обратного диапазона IP."""
        scanner = TuyaNetworkScanner(max_workers=1, timeout=1)

        with patch.object(scanner, "scan_ips") as mock_scan_ips:
            mock_scan_ips.return_value = []
            result = scanner.scan_ip_range(
                "192.168.1.3", "192.168.1.1", "test_key", ProtocolVersion.V33
            )

            assert result == []
            mock_scan_ips.assert_called_once()

    @patch("tuya_bridge.scanner.ThreadPoolExecutor")
    def test_scan_ips(self, mock_executor):
        """Тест сканирования списка IP адресов."""
        scanner = TuyaNetworkScanner(max_workers=2, timeout=1)

        # Мокаем executor
        mock_executor_instance = Mock()
        mock_executor.return_value.__enter__.return_value = mock_executor_instance

        # Мокаем submit и as_completed
        mock_future1 = Mock()
        mock_future1.result.return_value = {"ip": "192.168.1.1", "dps": {"1": True}}

        mock_future2 = Mock()
        mock_future2.result.return_value = None

        mock_executor_instance.submit.side_effect = [mock_future1, mock_future2]

        with patch("tuya_bridge.scanner.as_completed") as mock_as_completed:
            mock_as_completed.return_value = [mock_future1, mock_future2]

            result = scanner.scan_ips(
                ["192.168.1.1", "192.168.1.2"], "test_key", ProtocolVersion.V33
            )

            assert len(result) == 1
            assert result[0]["ip"] == "192.168.1.1"

    @patch("tuya_bridge.scanner.tinytuya")
    def test_scan_network_fast(self, mock_tinytuya):
        """Тест быстрого сканирования сети."""
        scanner = TuyaNetworkScanner()
        
        # Мокаем tinytuya.scan
        mock_tinytuya.scan.return_value = [
            {"id": "device1", "ip": "192.168.1.100", "name": "Test Device 1"},
            {"id": "device2", "ip": "192.168.1.101", "name": "Test Device 2"}
        ]
        
        # Мокаем тестирование доступности
        with patch.object(scanner, "_test_device_connectivity") as mock_test:
            mock_test.return_value = True
            
            with patch.object(scanner, "_enrich_device_info") as mock_enrich:
                mock_enrich.return_value = {
                    "id": "device1", "ip": "192.168.1.100", "category": "pc"
                }
                
                result = scanner.scan_network_fast("test_key", ProtocolVersion.V33)
                
                assert len(result) == 2  # Оба устройства должны быть обработаны
                mock_tinytuya.scan.assert_called_once()

    @patch("tuya_bridge.scanner.tinytuya")
    def test_scan_network_wizard(self, mock_tinytuya):
        """Тест детального сканирования сети."""
        scanner = TuyaNetworkScanner()
        
        # Мокаем tinytuya.wizard
        mock_tinytuya.wizard.return_value = [
            {"id": "device1", "ip": "192.168.1.100", "name": "Test Device 1"}
        ]
        
        # Мокаем обогащение информации
        with patch.object(scanner, "_enrich_device_info") as mock_enrich:
            mock_enrich.return_value = {
                "id": "device1", "ip": "192.168.1.100", "category": "pc"
            }
            
            result = scanner.scan_network_wizard("test_key", ProtocolVersion.V33)
            
            assert len(result) == 1
            mock_tinytuya.wizard.assert_called_once()

    def test_save_and_load_cache(self):
        """Тест сохранения и загрузки кеша."""
        with tempfile.TemporaryDirectory() as temp_dir:
            # Создаем временный файл кеша
            temp_cache = Path(temp_dir) / "test_cache.json"
            scanner = TuyaNetworkScanner()
            scanner.cache_file = temp_cache
            
            test_devices = [
                {"id": "device1", "ip": "192.168.1.100", "category": "pc"},
                {"id": "device2", "ip": "192.168.1.101", "category": "tgq"}
            ]
            
            # Сохраняем кеш
            scanner.save_to_cache(test_devices)
            assert temp_cache.exists()
            
            # Загружаем кеш
            loaded_devices = scanner.load_from_cache()
            assert len(loaded_devices) == 2
            assert loaded_devices[0]["id"] == "device1"
            assert loaded_devices[1]["id"] == "device2"


class TestDeviceDiscovery:
    """Тесты для обнаружения устройств."""

    def test_discovery_initialization(self):
        """Тест инициализации обнаружения."""
        scanner = TuyaNetworkScanner()
        discovery = DeviceDiscovery(scanner)
        assert discovery.scanner == scanner

    def test_discover_devices_single_ip(self):
        """Тест обнаружения устройств по одному IP."""
        scanner = Mock()
        discovery = DeviceDiscovery(scanner)

        # Мокаем кеш как пустой
        scanner.load_from_cache.return_value = []
        
        mock_device = {"ip": "192.168.1.100", "dps": {"1": True}}
        scanner._scan_single_ip.return_value = mock_device

        result = discovery.discover_devices(
            "test_key", ProtocolVersion.V33, single_ip="192.168.1.100"
        )

        assert len(result) == 1
        assert result[0] == mock_device
        scanner._scan_single_ip.assert_called_once_with(
            "192.168.1.100", "test_key", ProtocolVersion.V33
        )

    def test_discover_devices_ip_range(self):
        """Тест обнаружения устройств по диапазону IP."""
        scanner = Mock()
        discovery = DeviceDiscovery(scanner)

        # Мокаем кеш как пустой
        scanner.load_from_cache.return_value = []

        mock_devices = [
            {"ip": "192.168.1.100", "dps": {"1": True}},
            {"ip": "192.168.1.101", "dps": {"1": False}},
        ]
        scanner.scan_ip_range.return_value = mock_devices

        result = discovery.discover_devices(
            "test_key", ProtocolVersion.V33, ip_range="192.168.1.100-192.168.1.101"
        )

        assert result == mock_devices
        scanner.scan_ip_range.assert_called_once()

    def test_discover_devices_single_ip_in_range(self):
        """Тест обнаружения устройств по одному IP в диапазоне."""
        scanner = Mock()
        discovery = DeviceDiscovery(scanner)

        # Мокаем кеш как пустой
        scanner.load_from_cache.return_value = []

        mock_device = {"ip": "192.168.1.100", "dps": {"1": True}}
        scanner._scan_single_ip.return_value = mock_device

        result = discovery.discover_devices(
            "test_key", ProtocolVersion.V33, ip_range="192.168.1.100"
        )

        assert len(result) == 1
        assert result[0] == mock_device
        scanner._scan_single_ip.assert_called_once_with(
            "192.168.1.100", "test_key", ProtocolVersion.V33
        )

    def test_discover_devices_fast_method(self):
        """Тест обнаружения устройств методом fast."""
        scanner = Mock()
        discovery = DeviceDiscovery(scanner)

        # Мокаем кеш как пустой
        scanner.load_from_cache.return_value = []

        mock_devices = [{"ip": "192.168.1.100", "dps": {"1": True}}]
        scanner.scan_network_fast.return_value = mock_devices

        result = discovery.discover_devices(
            "test_key", ProtocolVersion.V33, method="fast"
        )

        assert result == mock_devices
        scanner.scan_network_fast.assert_called_once()

    def test_discover_devices_wizard_method(self):
        """Тест обнаружения устройств методом wizard."""
        scanner = Mock()
        discovery = DeviceDiscovery(scanner)

        # Мокаем кеш как пустой
        scanner.load_from_cache.return_value = []

        mock_devices = [{"ip": "192.168.1.100", "dps": {"1": True}}]
        scanner.scan_network_wizard.return_value = mock_devices

        result = discovery.discover_devices(
            "test_key", ProtocolVersion.V33, method="wizard"
        )

        assert result == mock_devices
        scanner.scan_network_wizard.assert_called_once()

    def test_discover_devices_with_cache(self):
        """Тест обнаружения устройств с использованием кеша."""
        scanner = Mock()
        discovery = DeviceDiscovery(scanner)

        cached_devices = [{"ip": "192.168.1.100", "dps": {"1": True}}]
        scanner.load_from_cache.return_value = cached_devices

        result = discovery.discover_devices(
            "test_key", ProtocolVersion.V33, use_cache=True
        )

        assert result == cached_devices
        scanner.load_from_cache.assert_called_once()

    def test_generate_device_configs(self):
        """Тест генерации конфигураций устройств."""
        scanner = Mock()
        discovery = DeviceDiscovery(scanner)

        discovered_devices = [
            {
                "id": "device1",
                "ip": "192.168.1.100",
                "local_key": "test_key_1",
                "version": "3.3",
                "category": "pc",
                "dps": {"1": True, "19": 100},
            },
            {
                "id": "device2",
                "ip": "192.168.1.101",
                "local_key": "test_key_2",
                "version": "3.3",
                "category": "tgq",
                "dps": {"1": True, "2": False},
            },
        ]

        configs = discovery.generate_device_configs(discovered_devices)

        assert len(configs) == 2

        # Проверяем первое устройство
        assert configs[0].id == "device1"
        assert configs[0].ip == "192.168.1.100"
        assert configs[0].category == DeviceCategory.PC
        assert configs[0].mapping[1].code == "switch_1"

        # Проверяем второе устройство
        assert configs[1].id == "device2"
        assert configs[1].ip == "192.168.1.101"
        assert configs[1].category == DeviceCategory.TGQ
        assert configs[1].mapping[1].code == "switch_1"

    def test_generate_device_configs_with_error(self):
        """Тест генерации конфигураций с ошибкой."""
        scanner = Mock()
        discovery = DeviceDiscovery(scanner)

        discovered_devices = [
            {
                "ip": "192.168.1.100",
                "local_key": "test_key_1",
                "version": "3.3",
                "category": "pc",
                "dps": {"1": True},
            },
            {
                "ip": "invalid_ip",  # Невалидный IP
                "local_key": "test_key_2",
                "version": "3.3",
                "category": "tgq",
                "dps": {"1": True},
            },
        ]

        configs = discovery.generate_device_configs(discovered_devices)

        # Должно быть создано только одно устройство
        assert len(configs) == 1
        assert configs[0].ip == "192.168.1.100"

    def test_clear_cache(self):
        """Тест очистки кеша."""
        scanner = Mock()
        discovery = DeviceDiscovery(scanner)
        
        # Мокаем существование файла
        scanner.cache_file.exists.return_value = True
        
        discovery.clear_cache()
        scanner.cache_file.unlink.assert_called_once()

    def test_get_cache_info(self):
        """Тест получения информации о кеше."""
        scanner = Mock()
        discovery = DeviceDiscovery(scanner)
        
        # Мокаем существование файла и его содержимое
        scanner.cache_file.exists.return_value = True
        
        with patch("builtins.open", create=True) as mock_open:
            mock_open.return_value.__enter__.return_value.read.return_value = '{"timestamp": 1000000, "devices": [{"id": "device1"}]}'
            
            cache_info = discovery.get_cache_info()
            
            assert cache_info["exists"] is True
            assert cache_info["device_count"] == 1


# Обратная совместимость
TestNetworkScanner = TestTuyaNetworkScanner
