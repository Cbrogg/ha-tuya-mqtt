"""Сканер устройств Tuya в локальной сети с интеграцией tinytuya."""

import ipaddress
import logging
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import tinytuya

from .client import TuyaClient, TuyaClientError
from .models import DeviceCategory, DeviceConfig, ProtocolVersion

logger = logging.getLogger(__name__)


class TuyaNetworkScanner:
    """Быстрый сканер сети Tuya с использованием tinytuya."""

    def __init__(self, max_workers: int = 20, timeout: int = 3):
        """Инициализация сканера."""
        self.max_workers = max_workers
        self.timeout = timeout
        self.cache_file = Path.home() / ".tuya_cache.json"
        self.devices_cache: Dict[str, Any] = {}

    def scan_network_fast(self, local_key: str, version: ProtocolVersion = ProtocolVersion.V33) -> List[Dict[str, Any]]:
        """Быстрое сканирование сети с использованием tinytuya.scan()."""
        logger.info("Запуск быстрого сканирования сети с tinytuya...")
        
        try:
            # Используем tinytuya.scan() для быстрого обнаружения
            devices = tinytuya.scan()
            
            if not devices:
                logger.warning("tinytuya.scan() не вернул устройств")
                return []
            
            logger.info(f"tinytuya.scan() обнаружил {len(devices)} устройств")
            
            # Фильтруем и обогащаем информацию об устройствах
            enriched_devices = []
            
            for device_info in devices:
                try:
                    # Проверяем доступность устройства
                    if self._test_device_connectivity(device_info, local_key, version):
                        enriched_device = self._enrich_device_info(device_info, local_key, version)
                        if enriched_device:
                            enriched_devices.append(enriched_device)
                            
                except Exception as e:
                    logger.debug(f"Ошибка обработки устройства {device_info.get('id', 'unknown')}: {e}")
                    continue
            
            logger.info(f"Успешно обработано {len(enriched_devices)} устройств")
            return enriched_devices
            
        except Exception as e:
            logger.error(f"Ошибка tinytuya.scan(): {e}")
            return []

    def scan_network_wizard(self, local_key: str, version: ProtocolVersion = ProtocolVersion.V33) -> List[Dict[str, Any]]:
        """Сканирование сети с использованием tinytuya.wizard()."""
        logger.info("Запуск сканирования сети с tinytuya.wizard()...")
        
        try:
            # Используем tinytuya.wizard() для детального сканирования
            devices = tinytuya.wizard()
            
            if not devices:
                logger.warning("tinytuya.wizard() не вернул устройств")
                return []
            
            logger.info(f"tinytuya.wizard() обнаружил {len(devices)} устройств")
            
            # Обрабатываем результаты wizard
            enriched_devices = []
            
            for device_info in devices:
                try:
                    enriched_device = self._enrich_device_info(device_info, local_key, version)
                    if enriched_device:
                        enriched_devices.append(enriched_device)
                        
                except Exception as e:
                    logger.debug(f"Ошибка обработки устройства {device_info.get('id', 'unknown')}: {e}")
                    continue
            
            logger.info(f"Успешно обработано {len(enriched_devices)} устройств")
            return enriched_devices
            
        except Exception as e:
            logger.error(f"Ошибка tinytuya.wizard(): {e}")
            return []

    def scan_ip_range(self, start_ip: str, end_ip: str, local_key: str, version: ProtocolVersion) -> List[Dict[str, Any]]:
        """Сканирование диапазона IP адресов."""
        try:
            start = ipaddress.IPv4Address(start_ip)
            end = ipaddress.IPv4Address(end_ip)

            if start > end:
                start, end = end, start

            ip_range = [
                str(ipaddress.IPv4Address(ip)) for ip in range(int(start), int(end) + 1)
            ]

            logger.info(f"Сканирование диапазона {start_ip} - {end_ip} ({len(ip_range)} IP)")

            return self.scan_ips(ip_range, local_key, version)

        except ValueError as e:
            logger.error(f"Некорректный диапазон IP: {e}")
            return []

    def scan_ips(self, ips: List[str], local_key: str, version: ProtocolVersion) -> List[Dict[str, Any]]:
        """Сканирование списка IP адресов."""
        devices = []

        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            # Создаем задачи для сканирования
            future_to_ip = {
                executor.submit(self._scan_single_ip, ip, local_key, version): ip for ip in ips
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

    def _scan_single_ip(self, ip: str, local_key: str, version: ProtocolVersion) -> Optional[Dict[str, Any]]:
        """Сканирование одного IP адреса."""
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

    def _test_device_connectivity(self, device_info: Dict[str, Any], local_key: str, version: ProtocolVersion) -> bool:
        """Тестирование доступности устройства."""
        try:
            ip = device_info.get('ip')
            if not ip:
                return False
                
            # Создаем временный клиент для тестирования
            temp_config = DeviceConfig(
                id="temp_test",
                name="Test Device",
                ip=ip,
                local_key=local_key,
                version=version,
                category=DeviceCategory.GENERIC,
            )

            client = TuyaClient(temp_config, timeout=self.timeout)
            
            # Пытаемся получить статус
            status = client.status()
            client.close()
            
            return status is not None and "dps" in status
            
        except Exception as e:
            logger.debug(f"Ошибка тестирования доступности {device_info.get('ip', 'unknown')}: {e}")
            return False

    def _enrich_device_info(self, device_info: Dict[str, Any], local_key: str, version: ProtocolVersion) -> Optional[Dict[str, Any]]:
        """Обогащение информации об устройстве."""
        try:
            ip = device_info.get('ip')
            if not ip:
                return None
                
            # Получаем детальную информацию об устройстве
            temp_config = DeviceConfig(
                id=device_info.get('id', f"device_{ip.replace('.', '_')}"),
                name=device_info.get('name', f"Device {ip}"),
                ip=ip,
                local_key=local_key,
                version=version,
                category=DeviceCategory.GENERIC,
            )

            client = TuyaClient(temp_config, timeout=self.timeout)
            
            # Получаем статус
            status = client.status()
            client.close()
            
            if not status or "dps" not in status:
                return None
                
            # Определяем категорию
            category = self._detect_category(status.get("dps", {}))
            
            # Создаем обогащенную информацию
            enriched_info = {
                "id": device_info.get('id', f"device_{ip.replace('.', '_')}"),
                "name": device_info.get('name', f"Device {ip}"),
                "ip": ip,
                "local_key": local_key,
                "version": version.value,
                "category": category,
                "dps": status.get("dps", {}),
                "status": status,
                "gw_id": device_info.get('gw_id'),
                "mac": device_info.get('mac'),
                "product_key": device_info.get('product_key'),
                "product_name": device_info.get('product_name'),
            }
            
            return enriched_info
            
        except Exception as e:
            logger.debug(f"Ошибка обогащения информации для {device_info.get('ip', 'unknown')}: {e}")
            return None

    def _detect_category(self, dps: Dict[str, Any]) -> str:
        """Определение категории устройства по datapoint."""
        dp_keys = {str(k) for k in dps.keys()}

        # Розетка - обычно имеет DP 1 (switch) и 19 (power)
        if "1" in dp_keys and "19" in dp_keys:
            return "pc"

        # Выключатель - обычно имеет DP 1, 2 (switch_1, switch_2) и мало других DP
        if "1" in dp_keys and "2" in dp_keys and len(dp_keys) <= 3:
            return "tgq"

        # Лампа - имеет DP 1 (switch), 2 (brightness) и обычно больше 3 DP
        if "1" in dp_keys and "2" in dp_keys and len(dp_keys) > 3:
            return "light"

        # По умолчанию - универсальное
        return "generic"

    def save_to_cache(self, devices: List[Dict[str, Any]]) -> None:
        """Сохранение устройств в кеш."""
        try:
            import json
            
            cache_data = {
                "timestamp": time.time(),
                "devices": devices
            }
            
            with open(self.cache_file, 'w', encoding='utf-8') as f:
                json.dump(cache_data, f, indent=2, ensure_ascii=False)
                
            logger.info(f"Кеш сохранен в {self.cache_file}")
            
        except Exception as e:
            logger.error(f"Ошибка сохранения кеша: {e}")

    def load_from_cache(self) -> List[Dict[str, Any]]:
        """Загрузка устройств из кеша."""
        try:
            if not self.cache_file.exists():
                return []
                
            import json
            
            with open(self.cache_file, 'r', encoding='utf-8') as f:
                cache_data = json.load(f)
                
            # Проверяем актуальность кеша (24 часа)
            cache_age = time.time() - cache_data.get("timestamp", 0)
            if cache_age > 86400:  # 24 часа
                logger.info("Кеш устарел, будет пересоздан")
                return []
                
            devices = cache_data.get("devices", [])
            logger.info(f"Загружено {len(devices)} устройств из кеша")
            return devices
            
        except Exception as e:
            logger.error(f"Ошибка загрузки кеша: {e}")
            return []


class DeviceDiscovery:
    """Обнаружение устройств Tuya с кешированием."""

    def __init__(self, scanner: TuyaNetworkScanner):
        """Инициализация."""
        self.scanner = scanner

    def discover_devices(
        self,
        local_key: str,
        version: ProtocolVersion = ProtocolVersion.V33,
        method: str = "fast",
        use_cache: bool = True,
        ip_range: Optional[str] = None,
        single_ip: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Обнаружение устройств."""
        
        # Проверяем кеш
        if use_cache:
            cached_devices = self.scanner.load_from_cache()
            if cached_devices:
                logger.info("Используем устройства из кеша")
                return cached_devices
        
        # Сканируем сеть
        if single_ip:
            logger.info(f"Обнаружение устройства на IP: {single_ip}")
            result = self.scanner._scan_single_ip(single_ip, local_key, version)
            devices = [result] if result else []
            
        elif ip_range:
            if "-" in ip_range:
                start, end = ip_range.split("-", 1)
                devices = self.scanner.scan_ip_range(
                    start.strip(), end.strip(), local_key, version
                )
            else:
                # Одиночный IP
                result = self.scanner._scan_single_ip(ip_range, local_key, version)
                devices = [result] if result else []
                
        else:
            # Автоматическое сканирование
            if method == "fast":
                devices = self.scanner.scan_network_fast(local_key, version)
            elif method == "wizard":
                devices = self.scanner.scan_network_wizard(local_key, version)
            else:
                devices = self.scanner.scan_network_fast(local_key, version)
        
        # Сохраняем в кеш
        if devices and use_cache:
            self.scanner.save_to_cache(devices)
            
        return devices

    def generate_device_configs(
        self, discovered_devices: List[Dict[str, Any]]
    ) -> List[DeviceConfig]:
        """Генерация конфигураций устройств из обнаруженных."""
        configs = []

        for device in discovered_devices:
            try:
                # Создаем базовую конфигурацию
                config = DeviceConfig(
                    id=device.get("id", f"device_{device['ip'].replace('.', '_')}"),
                    name=device.get("name", f"Устройство {device['ip']}"),
                    ip=device["ip"],
                    local_key=device["local_key"],
                    version=ProtocolVersion(device["version"]),
                    category=DeviceCategory(device["category"]),
                )

                # Добавляем базовый маппинг для switch
                if "1" in device.get("dps", {}):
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

    def clear_cache(self) -> None:
        """Очистка кеша."""
        try:
            if self.scanner.cache_file.exists():
                self.scanner.cache_file.unlink()
                logger.info("Кеш очищен")
        except Exception as e:
            logger.error(f"Ошибка очистки кеша: {e}")

    def get_cache_info(self) -> Dict[str, Any]:
        """Получение информации о кеше."""
        try:
            if not self.scanner.cache_file.exists():
                return {"exists": False, "age": None, "device_count": 0}
                
            import json
            
            with open(self.scanner.cache_file, 'r', encoding='utf-8') as f:
                cache_data = json.load(f)
                
            cache_age = time.time() - cache_data.get("timestamp", 0)
            device_count = len(cache_data.get("devices", []))
            
            return {
                "exists": True,
                "age": cache_age,
                "age_hours": cache_age / 3600,
                "device_count": device_count,
                "timestamp": cache_data.get("timestamp")
            }
            
        except Exception as e:
            logger.error(f"Ошибка получения информации о кеше: {e}")
            return {"exists": False, "age": None, "device_count": 0}


# Обратная совместимость
NetworkScanner = TuyaNetworkScanner
