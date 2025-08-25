"""Модели данных для конфигурации устройств Tuya."""

from enum import Enum

from pydantic import BaseModel, Field, field_validator


class ProtocolVersion(str, Enum):
    """Поддерживаемые версии протокола Tuya."""

    V31 = "3.1"
    V33 = "3.3"
    V34 = "3.4"
    V35 = "3.5"


class DeviceCategory(str, Enum):
    """Категории устройств Tuya."""

    PC = "pc"  # Розетка
    TGQ = "tgq"  # Выключатель
    LIGHT = "light"  # Лампа
    COVER = "cover"  # Жалюзи
    CLIMATE = "climate"  # Климат-контроль
    GENERIC = "generic"  # Универсальное


class DataPointType(str, Enum):
    """Типы datapoint."""

    BOOL = "bool"
    INT = "int"
    ENUM = "enum"
    JSON = "json"


class DataPointMapping(BaseModel):
    """Маппинг datapoint."""

    code: str = Field(..., description="Символьный код DP")
    type: DataPointType = Field(..., description="Тип данных")
    unit: str | None = Field(None, description="Единица измерения")
    scale: float | None = Field(1.0, description="Масштаб для числовых значений")
    min_value: int | float | None = Field(None, description="Минимальное значение")
    max_value: int | float | None = Field(None, description="Максимальное значение")
    enum_values: dict[str, str] | None = Field(
        None, description="Маппинг enum значений"
    )


class DeviceConfig(BaseModel):
    """Конфигурация устройства Tuya."""

    id: str = Field(..., description="Уникальный ID устройства")
    name: str = Field(..., description="Человекочитаемое имя")
    ip: str = Field(..., description="IP адрес устройства")
    local_key: str = Field(..., description="Локальный ключ шифрования")
    version: ProtocolVersion = Field(..., description="Версия протокола")
    category: DeviceCategory = Field(..., description="Категория устройства")
    mapping: dict[int, DataPointMapping] = Field(
        default_factory=dict, description="Маппинг DPID -> DataPointMapping"
    )

    @field_validator("ip")
    @classmethod
    def validate_ip(cls, v: str) -> str:
        """Валидация IP адреса."""
        import ipaddress

        try:
            ipaddress.ip_address(v)
            return v
        except ValueError:
            raise ValueError(f"Некорректный IP адрес: {v}") from None


class BridgeConfig(BaseModel):
    """Конфигурация моста."""

    version: str = Field("1", description="Версия конфигурации")
    poll_interval_sec: int = Field(
        5, description="Интервал опроса устройств в секундах"
    )
    reconnect_backoff: list[int] = Field(
        [1, 2, 5, 10], description="Задержки для повторного подключения"
    )
    default_protocol_version: ProtocolVersion = Field(
        ProtocolVersion.V33, description="Версия протокола по умолчанию"
    )
    timeout_sec: int = Field(10, description="Таймаут операций в секундах")
    max_retries: int = Field(3, description="Максимальное количество повторов")


class ConfigFile(BaseModel):
    """Конфигурационный файл."""

    version: str = Field("1", description="Версия конфигурации")
    bridge: BridgeConfig = Field(
        default_factory=lambda: BridgeConfig(
            version="1",
            poll_interval_sec=5,
            reconnect_backoff=[1, 2, 5, 10],
            default_protocol_version=ProtocolVersion.V33,
            timeout_sec=10,
            max_retries=3,
        )
    )
    devices: list[DeviceConfig] = Field(
        default_factory=list, description="Список устройств"
    )
