"""Сканер устройств Tuya в локальной сети."""

import ipaddress
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any

from .client import TuyaClient, TuyaClientError
from .models import DeviceCategory, DeviceConfig, ProtocolVersion

logger = logging.getLogger(__name__)


class NetworkScanner:
    """Сканер сети для поиска устройств Tuya."""

    def __init__(self, max_workers: int = 10, timeout: int = 5):
        """Инициализация сканера."""
        self.max_workers = max_workers
        self.timeout = timeout

    def scan_ip(
        self, ip: str, local_key: str, version: ProtocolVersion
    ) -> dict[str, Any] | None:
        """Сканирование конкретного IP адреса."""
        try:
            logger.debug(f"Сканирование IP: {ip}")

            # Создаем временный клиент для сканирования
            temp_config = DeviceConfig(
                id="temp_scan",
                name="Scan Device",
                ip=ip,
                local_key=local_key,
                version=version,
                category=DeviceCategory.GENERIC,
            )

            client = TuyaClient(temp_config, timeout=self.timeout)

            # Пытаемся получить статус
            status = client.status()

            if status and "dps" in status:
                # Извлекаем информацию об устройстве
                device_info = {
                    "ip": ip,
                    "local_key": local_key,
                    "version": version.value,
                    "dps": status.get("dps", {}),
                    "status": status,
                }

                # Пытаемся определить категорию по DPS
                category = self._detect_category(status.get("dps", {}))
                device_info["category"] = category

                logger.info(f"Найдено устройство на {ip}: {category}")
                return device_info

        except TuyaClientError as e:
            logger.debug(f"IP {ip} не отвечает: {e}")
        except Exception as e:
            logger.debug(f"Ошибка сканирования {ip}: {e}")
        finally:
            try:
                client.close()
            except Exception:
                pass

        return None

    def _detect_category(self, dps: dict[str, Any]) -> str:
        """Определение категории устройства по datapoint."""
        dp_keys = {str(k) for k in dps.keys()}

        # Розетка - обычно имеет DP 1 (switch) и 19 (power)
        if "1" in dp_keys and "19" in dp_keys:
            return "pc"

        # Выключатель - обычно имеет DP 1, 2 (switch_1, switch_2)
        if "1" in dp_keys and "2" in dp_keys and len(dp_keys) <= 3:
            return "tgq"

        # Лампа - может иметь DP 1 (switch) и 2 (brightness)
        if "1" in dp_keys and "2" in dp_keys and len(dp_keys) >= 4:
            return "light"

        # По умолчанию - универсальное
        return "generic"

    def scan_range(
        self, start_ip: str, end_ip: str, local_key: str, version: ProtocolVersion
    ) -> list[dict[str, Any]]:
        """Сканирование диапазона IP адресов."""
        try:
            start = ipaddress.IPv4Address(start_ip)
            end = ipaddress.IPv4Address(end_ip)

            if start > end:
                start, end = end, start

            ip_range = [
                str(ipaddress.IPv4Address(ip)) for ip in range(int(start), int(end) + 1)
            ]

            logger.info(
                f"Сканирование диапазона {start_ip} - {end_ip} ({len(ip_range)} IP)"
            )

            return self.scan_ips(ip_range, local_key, version)

        except ValueError as e:
            logger.error(f"Некорректный диапазон IP: {e}")
            return []

    def scan_ips(
        self, ips: list[str], local_key: str, version: ProtocolVersion
    ) -> list[dict[str, Any]]:
        """Сканирование списка IP адресов."""
        devices = []

        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            # Создаем задачи для сканирования
            future_to_ip = {
                executor.submit(self.scan_ip, ip, local_key, version): ip for ip in ips
            }

            # Обрабатываем результаты по мере готовности
            for future in as_completed(future_to_ip):
                ip = future_to_ip[future]
                try:
                    result = future.result()
                    if result:
                        devices.append(result)
                except Exception as e:
                    logger.error(f"Ошибка сканирования {ip}: {e}")

        logger.info(f"Сканирование завершено. Найдено устройств: {len(devices)}")
        return devices

    def scan_single_ip(
        self, ip: str, local_key: str, version: ProtocolVersion
    ) -> dict[str, Any] | None:
        """Сканирование одного IP адреса."""
        return self.scan_ip(ip, local_key, version)


class DeviceDiscovery:
    """Обнаружение устройств Tuya."""

    def __init__(self, scanner: NetworkScanner):
        """Инициализация."""
        self.scanner = scanner

    def discover_devices(
        self,
        local_key: str,
        version: ProtocolVersion,
        ip_range: str | None = None,
        single_ip: str | None = None,
    ) -> list[dict[str, Any]]:
        """Обнаружение устройств."""
        if single_ip:
            logger.info(f"Обнаружение устройства на IP: {single_ip}")
            result = self.scanner.scan_single_ip(single_ip, local_key, version)
            return [result] if result else []

        elif ip_range:
            if "-" in ip_range:
                start, end = ip_range.split("-", 1)
                return self.scanner.scan_range(
                    start.strip(), end.strip(), local_key, version
                )
            else:
                # Одиночный IP
                result = self.scanner.scan_single_ip(ip_range, local_key, version)
                return [result] if result else []

        else:
            logger.warning("Не указан IP или диапазон для сканирования")
            return []

    def generate_device_configs(
        self, discovered_devices: list[dict[str, Any]]
    ) -> list[DeviceConfig]:
        """Генерация конфигураций устройств из обнаруженных."""
        configs = []

        for device in discovered_devices:
            try:
                # Создаем базовую конфигурацию
                config = DeviceConfig(
                    id=f"discovered_{device['ip'].replace('.', '_')}",
                    name=f"Устройство {device['ip']}",
                    ip=device["ip"],
                    local_key=device["local_key"],
                    version=ProtocolVersion(device["version"]),
                    category=DeviceCategory(device["category"]),
                )

                # Добавляем базовый маппинг для switch
                if "1" in device["dps"]:
                    from .models import DataPointMapping, DataPointType

                    config.mapping[1] = DataPointMapping(
                        code="switch_1", 
                        type=DataPointType.BOOL,
                        unit=None,
                        scale=1.0,
                        min_value=None,
                        max_value=None,
                        enum_values=None,
                    )

                configs.append(config)

            except Exception as e:
                logger.error(f"Ошибка создания конфигурации для {device['ip']}: {e}")

        return configs
