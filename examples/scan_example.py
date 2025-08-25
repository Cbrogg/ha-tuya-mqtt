#!/usr/bin/env python3
"""Пример использования нового сканера Tuya с tinytuya."""

import logging
from tuya_bridge.scanner import TuyaNetworkScanner, DeviceDiscovery
from tuya_bridge.models import ProtocolVersion

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

def main():
    """Основная функция примера."""
    print("=== Пример использования нового сканера Tuya ===\n")
    
    # Создаем сканер
    scanner = TuyaNetworkScanner(max_workers=20, timeout=3)
    discovery = DeviceDiscovery(scanner)
    
    # Локальный ключ (замените на свой)
    local_key = "your_local_key_here"
    
    print("1. Быстрое сканирование сети с tinytuya.scan()")
    print("-" * 50)
    
    try:
        devices = discovery.discover_devices(
            local_key=local_key,
            version=ProtocolVersion.V33,
            method="fast",
            use_cache=True
        )
        
        if devices:
            print(f"Найдено устройств: {len(devices)}")
            for device in devices:
                print(f"  - {device.get('name', 'Unknown')} ({device['ip']}) - {device['category']}")
        else:
            print("Устройства не найдены")
            
    except Exception as e:
        print(f"Ошибка быстрого сканирования: {e}")
    
    print("\n2. Детальное сканирование с tinytuya.wizard()")
    print("-" * 50)
    
    try:
        devices = discovery.discover_devices(
            local_key=local_key,
            version=ProtocolVersion.V33,
            method="wizard",
            use_cache=False  # Принудительно пересканируем
        )
        
        if devices:
            print(f"Найдено устройств: {len(devices)}")
            for device in devices:
                print(f"  - {device.get('name', 'Unknown')} ({device['ip']}) - {device['category']}")
                if device.get('mac'):
                    print(f"    MAC: {device['mac']}")
                if device.get('product_key'):
                    print(f"    Product Key: {device['product_key']}")
        else:
            print("Устройства не найдены")
            
    except Exception as e:
        print(f"Ошибка детального сканирования: {e}")
    
    print("\n3. Информация о кеше")
    print("-" * 50)
    
    cache_info = discovery.get_cache_info()
    if cache_info["exists"]:
        print(f"Кеш существует, возраст: {cache_info['age_hours']:.1f} часов")
        print(f"Количество устройств в кеше: {cache_info['device_count']}")
    else:
        print("Кеш не найден")
    
    print("\n4. Генерация конфигураций устройств")
    print("-" * 50)
    
    try:
        # Получаем устройства из кеша или сканируем заново
        devices = discovery.discover_devices(
            local_key=local_key,
            version=ProtocolVersion.V33,
            method="fast",
            use_cache=True
        )
        
        if devices:
            configs = discovery.generate_device_configs(devices)
            print(f"Сгенерировано конфигураций: {len(configs)}")
            
            for config in configs:
                print(f"  - {config.name} ({config.ip}) - {config.category.value}")
                print(f"    ID: {config.id}")
                print(f"    Datapoints: {len(config.mapping)}")
                
        else:
            print("Нет устройств для генерации конфигураций")
            
    except Exception as e:
        print(f"Ошибка генерации конфигураций: {e}")

if __name__ == "__main__":
    main()
