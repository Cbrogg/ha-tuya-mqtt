"""Клиент для управления устройствами Tuya через tinytuya."""

import logging
from typing import Any

from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)
from tinytuya import Device, OutletDevice

from .models import DeviceConfig

logger = logging.getLogger(__name__)


class TuyaClientError(Exception):
    """Ошибка клиента Tuya."""

    pass


class TuyaClient:
    """Обертка над tinytuya с поддержкой повторных попыток и обработкой ошибок."""

    def __init__(
        self, device_config: DeviceConfig, timeout: int = 10, max_retries: int = 3
    ):
        """Инициализация клиента."""
        self.config = device_config
        self.timeout = timeout
        self.max_retries = max_retries
        self._device: OutletDevice | Device | None = None
        self._last_status: dict[str, Any] | None = None

    def _create_device(self) -> OutletDevice | Device:
        """Создание устройства tinytuya."""
        try:
            if self.config.category.value in ["pc", "tgq"]:
                device = OutletDevice(
                    dev_id=self.config.id,
                    address=self.config.ip,
                    local_key=self.config.local_key,
                    version=self.config.version.value,
                )
            else:
                device = Device(
                    dev_id=self.config.id,
                    address=self.config.ip,
                    local_key=self.config.local_key,
                    version=self.config.version.value,
                )

            # Устанавливаем таймаут
            device.set_socketTimeout(self.timeout)
            return device

        except Exception as e:
            logger.error(f"Ошибка создания устройства {self.config.id}: {e}")
            raise TuyaClientError(f"Не удалось создать устройство: {e}") from e

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        retry=retry_if_exception_type((ConnectionError, TimeoutError, TuyaClientError)),
    )
    def status(self) -> dict[str, Any]:
        """Получение статуса устройства с повторными попытками."""
        try:
            if not self._device:
                self._device = self._create_device()

            logger.debug(
                f"Запрос статуса устройства {self.config.id} ({self.config.ip})"
            )
            result = self._device.status()

            if not result:
                raise TuyaClientError("Пустой ответ от устройства")

            # Проверяем наличие ошибок
            if "Error" in result and result["Error"]:
                error_msg = result.get("Err", "Неизвестная ошибка")
                raise TuyaClientError(f"Ошибка устройства: {error_msg}")

            # Сохраняем последний статус
            self._last_status = result
            logger.debug(f"Статус получен: {result}")
            return result  # type: ignore

        except Exception as e:
            logger.error(f"Ошибка получения статуса {self.config.id}: {e}")
            # Сбрасываем устройство для следующей попытки
            self._device = None
            raise TuyaClientError(f"Не удалось получить статус: {e}") from e

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        retry=retry_if_exception_type((ConnectionError, TimeoutError, TuyaClientError)),
    )
    def set_value(self, dpid: int, value: Any) -> bool:
        """Установка значения datapoint с повторными попытками."""
        try:
            if not self._device:
                self._device = self._create_device()

            logger.info(
                f"Установка DP {dpid} = {value} для устройства {self.config.id}"
            )

            # Определяем тип значения
            if isinstance(value, bool):
                result = self._device.set_value(dpid, value)
            elif isinstance(value, int | float):
                result = self._device.set_value(dpid, int(value))
            else:
                result = self._device.set_value(dpid, str(value))

            if not result:
                raise TuyaClientError("Не удалось установить значение")

            logger.info(f"Значение DP {dpid} успешно установлено")
            return True

        except Exception as e:
            logger.error(
                f"Ошибка установки значения DP {dpid} для {self.config.id}: {e}"
            )
            # Сбрасываем устройство для следующей попытки
            self._device = None
            raise TuyaClientError(f"Не удалось установить значение: {e}") from e

    def get_dps(self) -> dict[str, Any]:
        """Получение всех datapoint устройства."""
        try:
            status = self.status()
            dps = status.get("dps", {})

            # Преобразуем в более читаемый формат
            result = {}
            for dp_id, value in dps.items():
                dp_id_str = str(dp_id)
                if int(dp_id) in self.config.mapping:
                    mapping = self.config.mapping[int(dp_id)]
                    result[dp_id_str] = {
                        "code": mapping.code,
                        "type": mapping.type.value,
                        "value": value,
                        "unit": mapping.unit,
                        "scale": mapping.scale,
                    }
                else:
                    result[dp_id_str] = {
                        "code": f"dp_{dp_id}",
                        "type": "unknown",
                        "value": value,
                    }

            return result  # type: ignore

        except Exception as e:
            logger.error(f"Ошибка получения DPS для {self.config.id}: {e}")
            raise TuyaClientError(f"Не удалось получить DPS: {e}") from e

    def is_online(self) -> bool:
        """Проверка доступности устройства."""
        try:
            self.status()
            return True
        except TuyaClientError:
            return False

    def close(self) -> None:
        """Закрытие соединения."""
        self._device = None
        logger.debug(f"Соединение с устройством {self.config.id} закрыто")
