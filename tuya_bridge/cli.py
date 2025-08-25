"""CLI интерфейс для Tuya Local MQTT Bridge."""

import logging
import sys

import click
from rich.console import Console
from rich.logging import RichHandler
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table

# Импорты для прямого запуска
try:
    from .client import TuyaClient, TuyaClientError
    from .models import DeviceCategory, DeviceConfig, ProtocolVersion
    from .scanner import DeviceDiscovery, TuyaNetworkScanner
except ImportError:
    from client import TuyaClient, TuyaClientError
    from models import DeviceCategory, DeviceConfig, ProtocolVersion
    from scanner import DeviceDiscovery, TuyaNetworkScanner

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
    datefmt="[%X]",
    handlers=[RichHandler(rich_tracebacks=True)],
)

console = Console()


@click.group()
@click.version_option(version="0.1.0")
@click.option("--verbose", "-v", is_flag=True, help="Подробный вывод")
def main(verbose: bool):
    """Tuya Local MQTT Bridge - CLI для управления устройствами Tuya."""
    if verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    console.print(
        Panel.fit(
            "[bold blue]Tuya Local MQTT Bridge[/bold blue]\n"
            "[dim]Этап 0: PoC - Базовая отработка концепции[/dim]",
            border_style="blue",
        )
    )


@main.command()
@click.option("--ip", help="IP адрес для сканирования")
@click.option(
    "--range", help="Диапазон IP адресов (например: 192.168.1.1-192.168.1.254)"
)
@click.option("--local-key", required=True, help="Локальный ключ для сканирования")
@click.option(
    "--version",
    type=click.Choice(["3.1", "3.3", "3.4", "3.5"]),
    default="3.3",
    help="Версия протокола Tuya",
)
@click.option("--max-workers", default=20, help="Максимальное количество потоков")
@click.option("--method", type=click.Choice(["fast", "wizard", "manual"]), default="fast", help="Метод сканирования")
@click.option("--no-cache", is_flag=True, help="Не использовать кеш")
def scan(
    ip: str | None, 
    range: str | None, 
    local_key: str, 
    version: str, 
    max_workers: int,
    method: str,
    no_cache: bool
):
    """Сканирование устройств Tuya в сети."""
    if not ip and not range and method == "manual":
        console.print("[red]Ошибка: Для manual метода укажите --ip или --range[/red]")
        sys.exit(1)

    protocol_version = ProtocolVersion(version)
    use_cache = not no_cache

    console.print("[bold]Сканирование устройств Tuya[/bold]")
    console.print(f"Метод: {method}")
    console.print(f"Протокол: {version}")
    console.print(f"Локальный ключ: {local_key[:8]}...")
    console.print(f"Максимум потоков: {max_workers}")
    console.print(f"Использовать кеш: {'Да' if use_cache else 'Нет'}")

    if ip:
        console.print(f"IP адрес: {ip}")
    if range:
        console.print(f"Диапазон: {range}")

    console.print()

    # Создаем сканер
    scanner = TuyaNetworkScanner(max_workers=max_workers, timeout=3)
    discovery = DeviceDiscovery(scanner)

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("Сканирование...", total=None)

        try:
            if method == "manual":
                # Ручное сканирование
                devices = discovery.discover_devices(
                    local_key=local_key,
                    version=protocol_version,
                    method="manual",
                    use_cache=use_cache,
                    ip_range=range,
                    single_ip=ip,
                )
            else:
                # Автоматическое сканирование
                devices = discovery.discover_devices(
                    local_key=local_key,
                    version=protocol_version,
                    method=method,
                    use_cache=use_cache,
                )

            progress.update(task, description="Обработка результатов...")

        except Exception as e:
            console.print(f"[red]Ошибка сканирования: {e}[/red]")
            sys.exit(1)

    if not devices:
        console.print("[yellow]Устройства не найдены[/yellow]")
        return

    # Выводим результаты
    console.print(f"\n[bold green]Найдено устройств: {len(devices)}[/bold green]\n")

    table = Table(title="Обнаруженные устройства")
    table.add_column("ID", style="cyan")
    table.add_column("Имя", style="blue")
    table.add_column("IP", style="cyan")
    table.add_column("Категория", style="green")
    table.add_column("Версия", style="yellow")
    table.add_column("Datapoints", style="magenta")
    table.add_column("MAC", style="dim")

    for device in devices:
        dps_count = len(device.get("dps", {}))
        table.add_row(
            device.get("id", "N/A"),
            device.get("name", "N/A"),
            device["ip"], 
            device["category"], 
            device["version"], 
            str(dps_count),
            device.get("mac", "N/A")
        )

    console.print(table)

    # Показываем детали DPS для первого устройства
    if devices:
        console.print(f"\n[bold]Детали первого устройства ({devices[0]['ip']}):[/bold]")
        dps_table = Table()
        dps_table.add_column("DP ID", style="cyan")
        dps_table.add_column("Значение", style="green")

        for dp_id, value in devices[0].get("dps", {}).items():
            dps_table.add_row(str(dp_id), str(value))

        console.print(dps_table)


@main.command()
@click.option("--local-key", required=True, help="Локальный ключ для сканирования")
@click.option(
    "--version",
    type=click.Choice(["3.1", "3.3", "3.4", "3.5"]),
    default="3.3",
    help="Версия протокола Tuya",
)
@click.option("--no-cache", is_flag=True, help="Не использовать кеш")
def scan_fast(local_key: str, version: str, no_cache: bool):
    """Быстрое сканирование сети с tinytuya.scan()."""
    protocol_version = ProtocolVersion(version)
    use_cache = not no_cache

    console.print("[bold]Быстрое сканирование сети Tuya[/bold]")
    console.print(f"Метод: fast (tinytuya.scan())")
    console.print(f"Протокол: {version}")
    console.print(f"Локальный ключ: {local_key[:8]}...")
    console.print(f"Использовать кеш: {'Да' if use_cache else 'Нет'}")
    console.print()

    # Создаем сканер
    scanner = TuyaNetworkScanner(max_workers=20, timeout=3)
    discovery = DeviceDiscovery(scanner)

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("Быстрое сканирование...", total=None)

        try:
            devices = discovery.discover_devices(
                local_key=local_key,
                version=protocol_version,
                method="fast",
                use_cache=use_cache,
            )

            progress.update(task, description="Обработка результатов...")

        except Exception as e:
            console.print(f"[red]Ошибка сканирования: {e}[/red]")
            sys.exit(1)

    if not devices:
        console.print("[yellow]Устройства не найдены[/yellow]")
        return

    # Выводим результаты
    console.print(f"\n[bold green]Найдено устройств: {len(devices)}[/bold green]\n")

    table = Table(title="Обнаруженные устройства (быстрое сканирование)")
    table.add_column("ID", style="cyan")
    table.add_column("Имя", style="blue")
    table.add_column("IP", style="cyan")
    table.add_column("Категория", style="green")
    table.add_column("Datapoints", style="magenta")
    table.add_column("MAC", style="dim")

    for device in devices:
        dps_count = len(device.get("dps", {}))
        table.add_row(
            device.get("id", "N/A"),
            device.get("name", "N/A"),
            device["ip"], 
            device["category"], 
            str(dps_count),
            device.get("mac", "N/A")
        )

    console.print(table)


@main.command()
@click.option("--local-key", required=True, help="Локальный ключ для сканирования")
@click.option(
    "--version",
    type=click.Choice(["3.1", "3.3", "3.4", "3.5"]),
    default="3.3",
    help="Версия протокола Tuya",
)
@click.option("--no-cache", is_flag=True, help="Не использовать кеш")
def scan_wizard(local_key: str, version: str, no_cache: bool):
    """Детальное сканирование сети с tinytuya.wizard()."""
    protocol_version = ProtocolVersion(version)
    use_cache = not no_cache

    console.print("[bold]Детальное сканирование сети Tuya[/bold]")
    console.print(f"Метод: wizard (tinytuya.wizard())")
    console.print(f"Протокол: {version}")
    console.print(f"Локальный ключ: {local_key[:8]}...")
    console.print(f"Использовать кеш: {'Да' if use_cache else 'Нет'}")
    console.print()

    # Создаем сканер
    scanner = TuyaNetworkScanner(max_workers=20, timeout=3)
    discovery = DeviceDiscovery(scanner)

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("Детальное сканирование...", total=None)

        try:
            devices = discovery.discover_devices(
                local_key=local_key,
                version=protocol_version,
                method="wizard",
                use_cache=use_cache,
            )

            progress.update(task, description="Обработка результатов...")

        except Exception as e:
            console.print(f"[red]Ошибка сканирования: {e}[/red]")
            sys.exit(1)

    if not devices:
        console.print("[yellow]Устройства не найдены[/yellow]")
        return

    # Выводим результаты
    console.print(f"\n[bold green]Найдено устройств: {len(devices)}[/bold green]\n")

    table = Table(title="Обнаруженные устройства (детальное сканирование)")
    table.add_column("ID", style="cyan")
    table.add_column("Имя", style="blue")
    table.add_column("IP", style="cyan")
    table.add_column("Категория", style="green")
    table.add_column("Datapoints", style="magenta")
    table.add_column("MAC", style="dim")
    table.add_column("Product Key", style="dim")

    for device in devices:
        dps_count = len(device.get("dps", {}))
        table.add_row(
            device.get("id", "N/A"),
            device.get("name", "N/A"),
            device["ip"], 
            device["category"], 
            str(dps_count),
            device.get("mac", "N/A"),
            device.get("product_key", "N/A")
        )

    console.print(table)


@main.command()
def cache_info():
    """Информация о кеше устройств."""
    console.print("[bold]Информация о кеше устройств[/bold]")
    
    scanner = TuyaNetworkScanner()
    discovery = DeviceDiscovery(scanner)
    
    cache_info = discovery.get_cache_info()
    
    if not cache_info["exists"]:
        console.print("[yellow]Кеш не найден[/yellow]")
        return
    
    info_table = Table(title="Информация о кеше")
    info_table.add_column("Параметр", style="cyan")
    info_table.add_column("Значение", style="green")
    
    info_table.add_row("Статус", "Существует")
    info_table.add_row("Количество устройств", str(cache_info["device_count"]))
    info_table.add_row("Возраст (часы)", f"{cache_info['age_hours']:.1f}")
    info_table.add_row("Возраст (секунды)", f"{cache_info['age']:.0f}")
    
    console.print(info_table)


@main.command()
def cache_clear():
    """Очистка кеша устройств."""
    console.print("[bold]Очистка кеша устройств[/bold]")
    
    scanner = TuyaNetworkScanner()
    discovery = DeviceDiscovery(scanner)
    
    try:
        discovery.clear_cache()
        console.print("[green]Кеш успешно очищен[/green]")
    except Exception as e:
        console.print(f"[red]Ошибка очистки кеша: {e}[/red]")
        sys.exit(1)


@main.command()
@click.option("--id", required=True, help="ID устройства")
@click.option("--ip", required=True, help="IP адрес устройства")
@click.option("--local-key", required=True, help="Локальный ключ")
@click.option(
    "--version",
    type=click.Choice(["3.1", "3.3", "3.4", "3.5"]),
    default="3.3",
    help="Версия протокола Tuya",
)
@click.option("--timeout", default=10, help="Таймаут в секундах")
def get(id: str, ip: str, local_key: str, version: str, timeout: int):
    """Получение текущего состояния устройства."""
    protocol_version = ProtocolVersion(version)

    console.print("[bold]Получение состояния устройства[/bold]")
    console.print(f"ID: {id}")
    console.print(f"IP: {ip}")
    console.print(f"Протокол: {version}")
    console.print(f"Таймаут: {timeout}с")
    console.print()

    # Создаем конфигурацию устройства
    device_config = DeviceConfig(
        id=id,
        name=f"Device {id}",
        ip=ip,
        local_key=local_key,
        version=protocol_version,
        category=DeviceCategory.GENERIC,
    )

    # Создаем клиент
    client = TuyaClient(device_config, timeout=timeout)

    try:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            task = progress.add_task("Получение статуса...", total=None)

            # Получаем статус
            status = client.status()

            progress.update(task, description="Обработка данных...")

        # Выводим результат
        console.print("[bold green]Статус получен успешно![/bold green]\n")

        # Основная информация
        info_table = Table(title="Информация об устройстве")
        info_table.add_column("Параметр", style="cyan")
        info_table.add_column("Значение", style="green")

        info_table.add_row("ID", id)
        info_table.add_row("IP", ip)
        info_table.add_row("Протокол", version)
        info_table.add_row("Версия прошивки", str(status.get("version", "Неизвестно")))
        info_table.add_row("Категория", str(status.get("category", "Неизвестно")))

        console.print(info_table)
        console.print()

        # Datapoints
        dps = status.get("dps", {})
        if dps:
            console.print(f"[bold]Datapoints ({len(dps)}):[/bold]")

            dps_table = Table()
            dps_table.add_column("DP ID", style="cyan")
            dps_table.add_column("Значение", style="green")
            dps_table.add_column("Тип", style="yellow")

            for dp_id, value in dps.items():
                value_type = type(value).__name__
                dps_table.add_row(str(dp_id), str(value), value_type)

            console.print(dps_table)
        else:
            console.print("[yellow]Datapoints не найдены[/yellow]")

        # Полная информация (если включен debug)
        if logging.getLogger().level <= logging.DEBUG:
            console.print("\n[bold]Полный ответ:[/bold]")
            console.print(Panel(str(status), title="Raw Status"))

    except TuyaClientError as e:
        console.print(f"[red]Ошибка клиента: {e}[/red]")
        sys.exit(1)
    except Exception as e:
        console.print(f"[red]Неожиданная ошибка: {e}[/red]")
        sys.exit(1)
    finally:
        client.close()


@main.command()
@click.option("--id", required=True, help="ID устройства")
@click.option("--ip", required=True, help="IP адрес устройства")
@click.option("--local-key", required=True, help="Локальный ключ")
@click.option(
    "--version",
    type=click.Choice(["3.1", "3.3", "3.4", "3.5"]),
    default="3.3",
    help="Версия протокола Tuya",
)
@click.option("--dpid", required=True, type=int, help="ID datapoint")
@click.option("--value", required=True, help="Значение для установки")
@click.option("--timeout", default=10, help="Таймаут в секундах")
def set(
    id: str, ip: str, local_key: str, version: str, dpid: int, value: str, timeout: int
):
    """Установка значения datapoint устройства."""
    protocol_version = ProtocolVersion(version)

    console.print("[bold]Установка значения datapoint[/bold]")
    console.print(f"ID: {id}")
    console.print(f"IP: {ip}")
    console.print(f"Протокол: {version}")
    console.print(f"DP ID: {dpid}")
    console.print(f"Значение: {value}")
    console.print(f"Таймаут: {timeout}с")
    console.print()

    # Преобразуем значение
    try:
        if value.lower() in ["true", "on", "1", "yes"]:
            parsed_value = True
        elif value.lower() in ["false", "off", "0", "no"]:
            parsed_value = False
        elif value.isdigit():
            parsed_value = int(value)
        elif value.replace(".", "").isdigit():
            parsed_value = float(value)
        else:
            parsed_value = value
    except ValueError:
        console.print(f"[red]Ошибка: Некорректное значение '{value}'[/red]")
        sys.exit(1)

    console.print(
        f"Преобразованное значение: {parsed_value} (тип: {type(parsed_value).__name__})"
    )
    console.print()

    # Создаем конфигурацию устройства
    device_config = DeviceConfig(
        id=id,
        name=f"Device {id}",
        ip=ip,
        local_key=local_key,
        version=protocol_version,
        category=DeviceCategory.GENERIC,
    )

    # Создаем клиент
    client = TuyaClient(device_config, timeout=timeout)

    try:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            task = progress.add_task("Установка значения...", total=None)

            # Устанавливаем значение
            result = client.set_value(dpid, parsed_value)

            progress.update(task, description="Проверка результата...")

        if result:
            console.print("[bold green]Значение успешно установлено![/bold green]")

            # Получаем обновленный статус
            console.print("\n[bold]Обновленный статус:[/bold]")
            try:
                status = client.status()
                dps = status.get("dps", {})

                if str(dpid) in dps:
                    current_value = dps[str(dpid)]
                    console.print(f"DP {dpid}: {current_value}")
                else:
                    console.print(f"[yellow]DP {dpid} не найден в статусе[/yellow]")

            except Exception as e:
                console.print(
                    f"[yellow]Не удалось получить обновленный статус: {e}[/yellow]"
                )
        else:
            console.print("[red]Не удалось установить значение[/red]")
            sys.exit(1)

    except TuyaClientError as e:
        console.print(f"[red]Ошибка клиента: {e}[/red]")
        sys.exit(1)
    except Exception as e:
        console.print(f"[red]Неожиданная ошибка: {e}[/red]")
        sys.exit(1)
    finally:
        client.close()


@main.command()
@click.option("--id", required=True, help="ID устройства")
@click.option("--ip", required=True, help="IP адрес устройства")
@click.option("--local-key", required=True, help="Локальный ключ")
@click.option(
    "--version",
    type=click.Choice(["3.1", "3.3", "3.4", "3.5"]),
    default="3.3",
    help="Версия протокола Tuya",
)
@click.option("--timeout", default=10, help="Таймаут в секундах")
@click.option("--count", default=100, help="Количество команд для тестирования")
def test(id: str, ip: str, local_key: str, version: str, timeout: int, count: int):
    """Тестирование стабильности соединения с устройством."""
    protocol_version = ProtocolVersion(version)

    console.print("[bold]Тестирование стабильности соединения[/bold]")
    console.print(f"ID: {id}")
    console.print(f"IP: {ip}")
    console.print(f"Протокол: {version}")
    console.print(f"Количество команд: {count}")
    console.print(f"Таймаут: {timeout}с")
    console.print()

    # Создаем конфигурацию устройства
    device_config = DeviceConfig(
        id=id,
        name=f"Device {id}",
        ip=ip,
        local_key=local_key,
        version=protocol_version,
        category=DeviceCategory.GENERIC,
    )

    # Создаем клиент
    client = TuyaClient(device_config, timeout=timeout)

    success_count = 0
    error_count = 0

    try:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            task = progress.add_task("Тестирование...", total=count)

            for i in range(count):
                try:
                    # Получаем статус
                    status = client.status()
                    if status and "dps" in status:
                        success_count += 1
                    else:
                        error_count += 1

                except Exception as e:
                    error_count += 1
                    console.print(f"[red]Ошибка команды {i+1}: {e}[/red]")

                progress.update(task, advance=1)
                progress.update(task, description=f"Тестирование... ({i+1}/{count})")

        # Результаты
        console.print("\n[bold]Результаты тестирования:[/bold]")
        console.print(f"Всего команд: {count}")
        console.print(f"Успешно: [green]{success_count}[/green]")
        console.print(f"Ошибок: [red]{error_count}[/red]")

        success_rate = (success_count / count) * 100
        if success_rate >= 95:
            console.print(
                f"Стабильность: [bold green]Отлично ({success_rate:.1f}%)[/bold green]"
            )
        elif success_rate >= 80:
            console.print(
                f"Стабильность: [bold yellow]Хорошо ({success_rate:.1f}%)[/bold yellow]"
            )
        else:
            console.print(
                f"Стабильность: [bold red]Плохо ({success_rate:.1f}%)[/bold red]"
            )

    except Exception as e:
        console.print(f"[red]Ошибка тестирования: {e}[/red]")
        sys.exit(1)
    finally:
        client.close()


if __name__ == "__main__":
    main()
