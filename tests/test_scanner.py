"""Тесты для сканера устройств."""

from unittest.mock import Mock, patch

from tuya_bridge.models import DeviceCategory, ProtocolVersion
from tuya_bridge.scanner import DeviceDiscovery, NetworkScanner


class TestNetworkScanner:
    """Тесты для сканера сети."""

    def test_scanner_initialization(self):
        """Тест инициализации сканера."""
        scanner = NetworkScanner(max_workers=5, timeout=10)
        assert scanner.max_workers == 5
        assert scanner.timeout == 10

    def test_detect_category_pc(self):
        """Тест определения категории розетки."""
        scanner = NetworkScanner()
        dps = {"1": True, "19": 100, "20": 2200}
        category = scanner._detect_category(dps)
        assert category == "pc"

    def test_detect_category_tgq(self):
        """Тест определения категории выключателя."""
        scanner = NetworkScanner()
        dps = {"1": True, "2": False}
        category = scanner._detect_category(dps)
        assert category == "tgq"

    def test_detect_category_light(self):
        """Тест определения категории лампы."""
        scanner = NetworkScanner()
        dps = {"1": True, "2": 128, "3": 50, "4": 0}
        category = scanner._detect_category(dps)
        assert category == "light"

    def test_detect_category_generic(self):
        """Тест определения универсальной категории."""
        scanner = NetworkScanner()
        dps = {"10": "unknown", "20": 123}
        category = scanner._detect_category(dps)
        assert category == "generic"

    def test_scan_range_valid(self):
        """Тест сканирования валидного диапазона IP."""
        scanner = NetworkScanner(max_workers=1, timeout=1)

        with patch.object(scanner, "scan_ips") as mock_scan_ips:
            mock_scan_ips.return_value = []
            result = scanner.scan_range(
                "192.168.1.1", "192.168.1.3", "test_key", ProtocolVersion.V33
            )

            assert result == []
            mock_scan_ips.assert_called_once()

    def test_scan_range_invalid(self):
        """Тест сканирования невалидного диапазона IP."""
        scanner = NetworkScanner()
        result = scanner.scan_range(
            "invalid", "invalid", "test_key", ProtocolVersion.V33
        )
        assert result == []

    def test_scan_range_reversed(self):
        """Тест сканирования обратного диапазона IP."""
        scanner = NetworkScanner(max_workers=1, timeout=1)

        with patch.object(scanner, "scan_ips") as mock_scan_ips:
            mock_scan_ips.return_value = []
            result = scanner.scan_range(
                "192.168.1.3", "192.168.1.1", "test_key", ProtocolVersion.V33
            )

            assert result == []
            mock_scan_ips.assert_called_once()

    @patch("tuya_bridge.scanner.ThreadPoolExecutor")
    def test_scan_ips(self, mock_executor):
        """Тест сканирования списка IP адресов."""
        scanner = NetworkScanner(max_workers=2, timeout=1)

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


class TestDeviceDiscovery:
    """Тесты для обнаружения устройств."""

    def test_discovery_initialization(self):
        """Тест инициализации обнаружения."""
        scanner = NetworkScanner()
        discovery = DeviceDiscovery(scanner)
        assert discovery.scanner == scanner

    def test_discover_devices_single_ip(self):
        """Тест обнаружения устройств по одному IP."""
        scanner = Mock()
        discovery = DeviceDiscovery(scanner)

        mock_device = {"ip": "192.168.1.100", "dps": {"1": True}}
        scanner.scan_single_ip.return_value = mock_device

        result = discovery.discover_devices(
            "test_key", ProtocolVersion.V33, single_ip="192.168.1.100"
        )

        assert len(result) == 1
        assert result[0] == mock_device
        scanner.scan_single_ip.assert_called_once_with(
            "192.168.1.100", "test_key", ProtocolVersion.V33
        )

    def test_discover_devices_ip_range(self):
        """Тест обнаружения устройств по диапазону IP."""
        scanner = Mock()
        discovery = DeviceDiscovery(scanner)

        mock_devices = [
            {"ip": "192.168.1.100", "dps": {"1": True}},
            {"ip": "192.168.1.101", "dps": {"1": False}},
        ]
        scanner.scan_range.return_value = mock_devices

        result = discovery.discover_devices(
            "test_key", ProtocolVersion.V33, ip_range="192.168.1.100-192.168.1.101"
        )

        assert len(result) == 2
        assert result == mock_devices
        scanner.scan_range.assert_called_once()

    def test_discover_devices_single_ip_in_range(self):
        """Тест обнаружения устройств по одному IP в диапазоне."""
        scanner = Mock()
        discovery = DeviceDiscovery(scanner)

        mock_device = {"ip": "192.168.1.100", "dps": {"1": True}}
        scanner.scan_single_ip.return_value = mock_device

        result = discovery.discover_devices(
            "test_key", ProtocolVersion.V33, ip_range="192.168.1.100"
        )

        assert len(result) == 1
        assert result[0] == mock_device
        scanner.scan_single_ip.assert_called_once_with(
            "192.168.1.100", "test_key", ProtocolVersion.V33
        )

    def test_discover_devices_no_ip_specified(self):
        """Тест обнаружения устройств без указания IP."""
        scanner = Mock()
        discovery = DeviceDiscovery(scanner)

        result = discovery.discover_devices("test_key", ProtocolVersion.V33)

        assert result == []

    def test_generate_device_configs(self):
        """Тест генерации конфигураций устройств."""
        scanner = Mock()
        discovery = DeviceDiscovery(scanner)

        discovered_devices = [
            {
                "ip": "192.168.1.100",
                "local_key": "test_key_1",
                "version": "3.3",
                "category": "pc",
                "dps": {"1": True, "19": 100},
            },
            {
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
        assert configs[0].id == "discovered_192_168_1_100"
        assert configs[0].ip == "192.168.1.100"
        assert configs[0].category == DeviceCategory.PC
        assert configs[0].mapping[1].code == "switch_1"

        # Проверяем второе устройство
        assert configs[1].id == "discovered_192_168_1_101"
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
