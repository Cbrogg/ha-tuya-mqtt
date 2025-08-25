# Новый сканер Tuya с интеграцией tinytuya

## Обзор

Мы полностью переработали структуру сканера, интегрировав функции `scan` и `wizard` из пакета `tinytuya` для быстрого и эффективного сканирования сети Tuya устройств.

## Основные улучшения

### 1. Интеграция с tinytuya
- **`tinytuya.scan()`** - быстрое обнаружение устройств в сети
- **`tinytuya.wizard()`** - детальное сканирование с полной информацией
- Автоматическое определение доступности устройств
- Обогащение информации об устройствах

### 2. Система кеширования
- Автоматическое сохранение результатов сканирования
- Кеш хранится в `~/.tuya_cache.json`
- Время жизни кеша: 24 часа
- Значительное ускорение повторных операций

### 3. Новые методы сканирования
- **Fast** - быстрое сканирование с `tinytuya.scan()`
- **Wizard** - детальное сканирование с `tinytuya.wizard()`
- **Manual** - ручное сканирование по IP/диапазону

## Использование

### CLI команды

#### Быстрое сканирование
```bash
python -m tuya_bridge scan_fast --local-key YOUR_KEY
```

#### Детальное сканирование
```bash
python -m tuya_bridge scan_wizard --local-key YOUR_KEY
```

#### Универсальное сканирование
```bash
# Автоматический выбор метода
python -m tuya_bridge scan --local-key YOUR_KEY

# Указание метода
python -m tuya_bridge scan --local-key YOUR_KEY --method fast

# Без использования кеша
python -m tuya_bridge scan --local-key YOUR_KEY --no-cache
```

#### Управление кешем
```bash
# Информация о кеше
python -m tuya_bridge cache_info

# Очистка кеша
python -m tuya_bridge cache_clear
```

### Программное использование

```python
from tuya_bridge.scanner import TuyaNetworkScanner, DeviceDiscovery
from tuya_bridge.models import ProtocolVersion

# Создание сканера
scanner = TuyaNetworkScanner(max_workers=20, timeout=3)
discovery = DeviceDiscovery(scanner)

# Быстрое сканирование
devices = discovery.discover_devices(
    local_key="your_key",
    version=ProtocolVersion.V33,
    method="fast",
    use_cache=True
)

# Детальное сканирование
devices = discovery.discover_devices(
    local_key="your_key",
    version=ProtocolVersion.V33,
    method="wizard",
    use_cache=False
)

# Генерация конфигураций
configs = discovery.generate_device_configs(devices)
```

## Архитектура

### TuyaNetworkScanner
Основной класс сканера с методами:
- `scan_network_fast()` - быстрое сканирование
- `scan_network_wizard()` - детальное сканирование
- `scan_ip_range()` - сканирование диапазона IP
- `save_to_cache()` / `load_from_cache()` - управление кешем

### DeviceDiscovery
Класс для обнаружения устройств с методами:
- `discover_devices()` - основной метод обнаружения
- `generate_device_configs()` - генерация конфигураций
- `clear_cache()` / `get_cache_info()` - управление кешем

## Преимущества нового подхода

### Скорость
- **tinytuya.scan()** работает в 10-100 раз быстрее ручного перебора IP
- Кеширование результатов для мгновенного доступа
- Параллельная обработка устройств

### Надежность
- Автоматическое тестирование доступности устройств
- Обработка ошибок и исключений
- Валидация данных устройств

### Функциональность
- Автоматическое определение категорий устройств
- Обогащение информации MAC, Product Key и др.
- Гибкие методы сканирования

## Примеры

### Сканирование домашней сети
```bash
# Быстрое сканирование
python -m tuya_bridge scan_fast --local-key home_key_123

# Результат: обнаружение всех устройств за несколько секунд
```

### Детальный анализ устройства
```bash
# Детальное сканирование
python -m tuya_bridge scan_wizard --local-key home_key_123

# Результат: полная информация о каждом устройстве
```

### Работа с кешем
```bash
# Проверка кеша
python -m tuya_bridge cache_info

# Очистка устаревшего кеша
python -m tuya_bridge cache_clear
```

## Обратная совместимость

Для обеспечения обратной совместимости сохранен алиас:
```python
# Старый код продолжит работать
from tuya_bridge.scanner import NetworkScanner
NetworkScanner = TuyaNetworkScanner
```

## Требования

- `tinytuya>=1.6.0`
- `pydantic>=2.0.0`
- Python 3.8+

## Тестирование

Запуск тестов:
```bash
python -m pytest tests/test_scanner.py -v
```

## Будущие улучшения

- Интеграция с Tuya Cloud API для получения дополнительной информации
- Автоматическое обновление кеша по расписанию
- Поддержка различных типов сетей (WiFi, Zigbee, Bluetooth)
- Экспорт результатов в различные форматы (JSON, YAML, CSV)
