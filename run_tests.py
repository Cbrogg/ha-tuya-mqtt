#!/usr/bin/env python3
"""Скрипт для запуска тестов Tuya Local MQTT Bridge."""

import os
import subprocess
import sys


def run_command(command, description):
    """Запуск команды с выводом описания."""
    print(f"\n{'='*60}")
    print(f"🚀 {description}")
    print(f"{'='*60}")
    print(f"Команда: {command}")
    print()

    try:
        result = subprocess.run(
            command, shell=True, check=True, capture_output=True, text=True
        )
        print("✅ Успешно!")
        if result.stdout:
            print("Вывод:")
            print(result.stdout)
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Ошибка (код {e.returncode}):")
        if e.stdout:
            print("STDOUT:")
            print(e.stdout)
        if e.stderr:
            print("STDERR:")
            print(e.stderr)
        return False


def main():
    """Основная функция."""
    print("🧪 Запуск тестов Tuya Local MQTT Bridge")
    print("Этап 0: PoC - Базовая отработка концепции")

    # Проверяем, что мы в правильной директории
    if not os.path.exists("tuya_bridge"):
        print("❌ Ошибка: Директория tuya_bridge не найдена")
        print("Запустите скрипт из корневой директории проекта")
        sys.exit(1)

    # Устанавливаем зависимости для разработки
    print("\n📦 Установка зависимостей для разработки...")
    if not run_command("pip install -e '.[dev]'", "Установка зависимостей"):
        print("❌ Не удалось установить зависимости")
        sys.exit(1)

    # Проверяем код линтером
    print("\n🔍 Проверка кода линтером...")
    if not run_command("ruff check .", "Проверка кода с помощью Ruff"):
        print("❌ Найдены ошибки линтера")
        sys.exit(1)

    # Форматируем код
    print("\n🎨 Форматирование кода...")
    if not run_command("black --check .", "Проверка форматирования с помощью Black"):
        print("❌ Код не отформатирован")
        print("Запустите: black .")
        sys.exit(1)

    # Проверяем типы
    print("\n🔍 Проверка типов...")
    if not run_command("mypy .", "Проверка типов с помощью MyPy"):
        print("❌ Найдены ошибки типизации")
        sys.exit(1)

    # Запускаем тесты
    print("\n🧪 Запуск тестов...")
    if not run_command(
        "pytest tests/ -v --cov=tuya_bridge --cov-report=term-missing",
        "Запуск тестов с покрытием",
    ):
        print("❌ Тесты не прошли")
        sys.exit(1)

    # Проверяем CLI
    print("\n💻 Проверка CLI...")
    if not run_command("python -m tuya_bridge.cli --help", "Проверка справки CLI"):
        print("❌ CLI не работает")
        sys.exit(1)

    print("\n🎉 Все проверки пройдены успешно!")
    print("\n📋 Следующие шаги:")
    print("1. Настройте devices.yaml с реальными данными ваших устройств")
    print("2. Протестируйте команды:")
    print("   - tuya-poc scan --ip 192.168.1.100 --local-key YOUR_KEY")
    print("   - tuya-poc get --id DEVICE_ID --ip IP --local-key KEY")
    print(
        "   - tuya-poc set --id DEVICE_ID --ip IP --local-key KEY --dpid 1 --value true"
    )
    print("   - tuya-poc test --id DEVICE_ID --ip IP --local-key KEY --count 100")

    return 0


if __name__ == "__main__":
    sys.exit(main())
