"""Тесты для CLI интерфейса."""

from unittest.mock import Mock, patch

import pytest
from click.testing import CliRunner

from tuya_bridge.cli import main


class TestCLI:
    """Тесты для CLI интерфейса."""

    @pytest.fixture
    def runner(self):
        """Фикстура для CLI runner."""
        return CliRunner()

    def test_main_help(self, runner):
        """Тест справки главной команды."""
        result = runner.invoke(main, ["--help"])
        assert result.exit_code == 0
        assert "Tuya Local MQTT Bridge" in result.output
        assert "CLI для управления устройствами Tuya" in result.output

    def test_main_version(self, runner):
        """Тест версии."""
        result = runner.invoke(main, ["--version"])
        assert result.exit_code == 0
        assert "0.1.0" in result.output

    def test_main_verbose(self, runner):
        """Тест подробного вывода."""
        result = runner.invoke(main, ["--verbose", "--help"])
        assert result.exit_code == 0
        assert "Tuya Local MQTT Bridge" in result.output


class TestScanCommand:
    """Тесты для команды scan."""

    @pytest.fixture
    def runner(self):
        """Фикстура для CLI runner."""
        return CliRunner()

    def test_scan_no_ip_or_range(self, runner):
        """Тест scan без указания IP или диапазона."""
        result = runner.invoke(main, ["scan", "--local-key", "test_key"])
        assert result.exit_code == 1
        assert "Ошибка: Укажите --ip или --range" in result.output

    def test_scan_single_ip(self, runner):
        """Тест scan с одним IP."""
        with patch("tuya_bridge.cli.NetworkScanner") as mock_scanner_class:
            with patch("tuya_bridge.cli.DeviceDiscovery") as mock_discovery_class:
                # Мокаем сканер и discovery
                mock_scanner = Mock()
                mock_discovery = Mock()
                mock_scanner_class.return_value = mock_scanner
                mock_discovery_class.return_value = mock_discovery

                # Мокаем результат
                mock_discovery.discover_devices.return_value = [
                    {
                        "ip": "192.168.1.100",
                        "category": "pc",
                        "version": "3.3",
                        "dps": {"1": True, "19": 100},
                    }
                ]

                result = runner.invoke(
                    main,
                    [
                        "scan",
                        "--ip",
                        "192.168.1.100",
                        "--local-key",
                        "test_key",
                        "--version",
                        "3.3",
                    ],
                )

                assert result.exit_code == 0
                assert "Найдено устройств: 1" in result.output
                assert "192.168.1.100" in result.output

    def test_scan_ip_range(self, runner):
        """Тест scan с диапазоном IP."""
        with patch("tuya_bridge.cli.NetworkScanner") as mock_scanner_class:
            with patch("tuya_bridge.cli.DeviceDiscovery") as mock_discovery_class:
                # Мокаем сканер и discovery
                mock_scanner = Mock()
                mock_discovery = Mock()
                mock_scanner_class.return_value = mock_scanner
                mock_discovery_class.return_value = mock_discovery

                # Мокаем результат
                mock_discovery.discover_devices.return_value = [
                    {
                        "ip": "192.168.1.100",
                        "category": "pc",
                        "version": "3.3",
                        "dps": {"1": True},
                    },
                    {
                        "ip": "192.168.1.101",
                        "category": "tgq",
                        "version": "3.3",
                        "dps": {"1": False, "2": True},
                    },
                ]

                result = runner.invoke(
                    main,
                    [
                        "scan",
                        "--range",
                        "192.168.1.100-192.168.1.101",
                        "--local-key",
                        "test_key",
                        "--version",
                        "3.3",
                    ],
                )

                assert result.exit_code == 0
                assert "Найдено устройств: 2" in result.output
                assert "192.168.1.100" in result.output
                assert "192.168.1.101" in result.output

    def test_scan_no_devices_found(self, runner):
        """Тест scan без найденных устройств."""
        with patch("tuya_bridge.cli.NetworkScanner") as mock_scanner_class:
            with patch("tuya_bridge.cli.DeviceDiscovery") as mock_discovery_class:
                # Мокаем сканер и discovery
                mock_scanner = Mock()
                mock_discovery = Mock()
                mock_scanner_class.return_value = mock_scanner
                mock_discovery_class.return_value = mock_discovery

                # Мокаем пустой результат
                mock_discovery.discover_devices.return_value = []

                result = runner.invoke(
                    main,
                    [
                        "scan",
                        "--ip",
                        "192.168.1.100",
                        "--local-key",
                        "test_key",
                        "--version",
                        "3.3",
                    ],
                )

                assert result.exit_code == 0
                assert "Устройства не найдены" in result.output


class TestGetCommand:
    """Тесты для команды get."""

    @pytest.fixture
    def runner(self):
        """Фикстура для CLI runner."""
        return CliRunner()

    def test_get_success(self, runner):
        """Тест успешного получения статуса."""
        with patch("tuya_bridge.cli.TuyaClient") as mock_client_class:
            # Мокаем клиент
            mock_client = Mock()
            mock_client_class.return_value = mock_client

            # Мокаем статус
            mock_client.status.return_value = {
                "dps": {"1": True, "19": 100},
                "version": "1.0",
                "category": "pc",
            }

            result = runner.invoke(
                main,
                [
                    "get",
                    "--id",
                    "test_device",
                    "--ip",
                    "192.168.1.100",
                    "--local-key",
                    "test_key",
                    "--version",
                    "3.3",
                ],
            )

            assert result.exit_code == 0
            assert "Статус получен успешно!" in result.output
            assert "test_device" in result.output
            assert "192.168.1.100" in result.output

    def test_get_client_error(self, runner):
        """Тест ошибки клиента."""
        with patch("tuya_bridge.cli.TuyaClient") as mock_client_class:
            # Мокаем клиент с ошибкой
            mock_client = Mock()
            mock_client_class.return_value = mock_client

            from tuya_bridge.client import TuyaClientError

            mock_client.status.side_effect = TuyaClientError("Connection failed")

            result = runner.invoke(
                main,
                [
                    "get",
                    "--id",
                    "test_device",
                    "--ip",
                    "192.168.1.100",
                    "--local-key",
                    "test_key",
                    "--version",
                    "3.3",
                ],
            )

            assert result.exit_code == 1
            assert "Ошибка клиента: Connection failed" in result.output


class TestSetCommand:
    """Тесты для команды set."""

    @pytest.fixture
    def runner(self):
        """Фикстура для CLI runner."""
        return CliRunner()

    def test_set_bool_value(self, runner):
        """Тест установки булевого значения."""
        with patch("tuya_bridge.cli.TuyaClient") as mock_client_class:
            # Мокаем клиент
            mock_client = Mock()
            mock_client_class.return_value = mock_client

            # Мокаем успешную установку
            mock_client.set_value.return_value = True
            mock_client.status.return_value = {"dps": {"1": True}}

            result = runner.invoke(
                main,
                [
                    "set",
                    "--id",
                    "test_device",
                    "--ip",
                    "192.168.1.100",
                    "--local-key",
                    "test_key",
                    "--version",
                    "3.3",
                    "--dpid",
                    "1",
                    "--value",
                    "true",
                ],
            )

            assert result.exit_code == 0
            assert "Значение успешно установлено!" in result.output
            mock_client.set_value.assert_called_once_with(1, True)

    def test_set_int_value(self, runner):
        """Тест установки целого значения."""
        with patch("tuya_bridge.cli.TuyaClient") as mock_client_class:
            # Мокаем клиент
            mock_client = Mock()
            mock_client_class.return_value = mock_client

            # Мокаем успешную установку
            mock_client.set_value.return_value = True
            mock_client.status.return_value = {"dps": {"2": 128}}

            result = runner.invoke(
                main,
                [
                    "set",
                    "--id",
                    "test_device",
                    "--ip",
                    "192.168.1.100",
                    "--local-key",
                    "test_key",
                    "--version",
                    "3.3",
                    "--dpid",
                    "2",
                    "--value",
                    "128",
                ],
            )

            assert result.exit_code == 0
            assert "Значение успешно установлено!" in result.output
            mock_client.set_value.assert_called_once_with(2, 128)

    def test_set_float_value(self, runner):
        """Тест установки дробного значения."""
        with patch("tuya_bridge.cli.TuyaClient") as mock_client_class:
            # Мокаем клиент
            mock_client = Mock()
            mock_client_class.return_value = mock_client

            # Мокаем успешную установку
            mock_client.set_value.return_value = True
            mock_client.status.return_value = {"dps": {"3": 50}}

            result = runner.invoke(
                main,
                [
                    "set",
                    "--id",
                    "test_device",
                    "--ip",
                    "192.168.1.100",
                    "--local-key",
                    "test_key",
                    "--version",
                    "3.3",
                    "--dpid",
                    "3",
                    "--value",
                    "50.5",
                ],
            )

            assert result.exit_code == 0
            assert "Значение успешно установлено!" in result.output
            mock_client.set_value.assert_called_once_with(3, 50.5)

    def test_set_string_value(self, runner):
        """Тест установки строкового значения."""
        with patch("tuya_bridge.cli.TuyaClient") as mock_client_class:
            # Мокаем клиент
            mock_client = Mock()
            mock_client_class.return_value = mock_client

            # Мокаем успешную установку
            mock_client.set_value.return_value = True
            mock_client.status.return_value = {"dps": {"4": "test_value"}}

            result = runner.invoke(
                main,
                [
                    "set",
                    "--id",
                    "test_device",
                    "--ip",
                    "192.168.1.100",
                    "--local-key",
                    "test_key",
                    "--version",
                    "3.3",
                    "--dpid",
                    "4",
                    "--value",
                    "test_value",
                ],
            )

            assert result.exit_code == 0
            assert "Значение успешно установлено!" in result.output
            mock_client.set_value.assert_called_once_with(4, "test_value")

    def test_set_invalid_value(self, runner):
        """Тест установки невалидного значения."""
        result = runner.invoke(
            main,
            [
                "set",
                "--id",
                "test_device",
                "--ip",
                "192.168.1.100",
                "--local-key",
                "test_key",
                "--version",
                "3.3",
                "--dpid",
                "1",
                "--value",
                "invalid_value",
            ],
        )

        assert result.exit_code == 0  # Click не валидирует значения
        assert "Преобразованное значение: invalid_value" in result.output

    def test_set_client_error(self, runner):
        """Тест ошибки клиента при установке."""
        with patch("tuya_bridge.cli.TuyaClient") as mock_client_class:
            # Мокаем клиент с ошибкой
            mock_client = Mock()
            mock_client_class.return_value = mock_client

            from tuya_bridge.client import TuyaClientError

            mock_client.set_value.side_effect = TuyaClientError("Set failed")

            result = runner.invoke(
                main,
                [
                    "set",
                    "--id",
                    "test_device",
                    "--ip",
                    "192.168.1.100",
                    "--local-key",
                    "test_key",
                    "--version",
                    "3.3",
                    "--dpid",
                    "1",
                    "--value",
                    "true",
                ],
            )

            assert result.exit_code == 1
            assert "Ошибка клиента: Set failed" in result.output


class TestTestCommand:
    """Тесты для команды test."""

    @pytest.fixture
    def runner(self):
        """Фикстура для CLI runner."""
        return CliRunner()

    def test_test_success(self, runner):
        """Тест успешного тестирования."""
        with patch("tuya_bridge.cli.TuyaClient") as mock_client_class:
            # Мокаем клиент
            mock_client = Mock()
            mock_client_class.return_value = mock_client

            # Мокаем успешные статусы
            mock_client.status.return_value = {"dps": {"1": True}}

            result = runner.invoke(
                main,
                [
                    "test",
                    "--id",
                    "test_device",
                    "--ip",
                    "192.168.1.100",
                    "--local-key",
                    "test_key",
                    "--version",
                    "3.3",
                    "--count",
                    "10",
                ],
            )

            assert result.exit_code == 0
            assert "Результаты тестирования:" in result.output
            assert "Всего команд: 10" in result.output
            assert "Успешно: 10" in result.output
            assert "Ошибок: 0" in result.output
            assert "Стабильность: Отлично (100.0%)" in result.output

    def test_test_with_errors(self, runner):
        """Тест тестирования с ошибками."""
        with patch("tuya_bridge.cli.TuyaClient") as mock_client_class:
            # Мокаем клиент
            mock_client = Mock()
            mock_client_class.return_value = mock_client

            # Мокаем статусы с ошибками
            def status_with_errors():
                # Первые 8 успешны, последние 2 с ошибкой
                if mock_client.status.call_count <= 8:
                    return {"dps": {"1": True}}
                else:
                    raise Exception("Network error")

            mock_client.status.side_effect = status_with_errors

            result = runner.invoke(
                main,
                [
                    "test",
                    "--id",
                    "test_device",
                    "--ip",
                    "192.168.1.100",
                    "--local-key",
                    "test_key",
                    "--version",
                    "3.3",
                    "--count",
                    "10",
                ],
            )

            assert result.exit_code == 0
            assert "Результаты тестирования:" in result.output
            assert "Всего команд: 10" in result.output
            assert "Успешно: 8" in result.output
            assert "Ошибок: 2" in result.output
            assert "Стабильность: Хорошо (80.0%)" in result.output
