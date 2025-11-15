#!/usr/bin/env python3
"""
Модуль управления экранами
Создание и переключение между различными экранами информации
"""

import logging
from typing import Dict, List, Optional
from system_monitor import SystemMonitor

logger = logging.getLogger(__name__)


class ScreenManager:
    """Менеджер экранов для OLED дисплея"""
    
    def __init__(self, config: Dict):
        """
        Инициализация менеджера экранов
        
        Args:
            config: конфигурация системы
        """
        self.config = config
        self.current_screen_idx = 0
        self.auto_rotate = config.get('auto_rotate', True)
        
        # Регистрация доступных экранов
        self.available_screens = {
            'cpu': self._screen_cpu,
            'memory': self._screen_memory,
            'disk': self._screen_disk,
            'network': self._screen_network,
            'vpn': self._screen_vpn,
            'smart': self._screen_smart,
            'uptime': self._screen_uptime,
            'temperature': self._screen_temperature,
            'ip_detailed': self._screen_ip_detailed,
            'system_overview': self._screen_system_overview,
        }
    
    def update_config(self, config: Dict):
        """
        Обновление конфигурации
        
        Args:
            config: новая конфигурация
        """
        self.config = config
        self.auto_rotate = config.get('auto_rotate', True)
        logger.info("Конфигурация менеджера экранов обновлена")
    
    def get_enabled_screens(self) -> List[Dict]:
        """
        Получение списка включенных экранов
        
        Returns:
            Список включенных экранов
        """
        screens = self.config.get('screens', [])
        return [s for s in screens if s.get('enabled', False)]
    
    def next_screen(self):
        """Переключение на следующий экран"""
        enabled = self.get_enabled_screens()
        if enabled:
            self.current_screen_idx = (self.current_screen_idx + 1) % len(enabled)
            logger.debug(f"Переключение на экран {self.current_screen_idx}")
    
    def previous_screen(self):
        """Переключение на предыдущий экран"""
        enabled = self.get_enabled_screens()
        if enabled:
            self.current_screen_idx = (self.current_screen_idx - 1) % len(enabled)
            logger.debug(f"Переключение на экран {self.current_screen_idx}")
    
    def set_screen(self, index: int):
        """
        Установка текущего экрана по индексу
        
        Args:
            index: индекс экрана
        """
        enabled = self.get_enabled_screens()
        if 0 <= index < len(enabled):
            self.current_screen_idx = index
            logger.debug(f"Установлен экран {index}")
    
    def toggle_auto_rotate(self) -> bool:
        """
        Переключение автоматической ротации
        
        Returns:
            Новое состояние auto_rotate
        """
        self.auto_rotate = not self.auto_rotate
        logger.info(f"Автопереключение: {self.auto_rotate}")
        return self.auto_rotate
    
    def get_current_screen(self, monitor: SystemMonitor) -> Optional[Dict]:
        """
        Получение данных текущего экрана
        
        Args:
            monitor: объект системного монитора
            
        Returns:
            Словарь с данными экрана или None
        """
        enabled = self.get_enabled_screens()
        if not enabled:
            return None
        
        screen_config = enabled[self.current_screen_idx]
        screen_id = screen_config.get('id')
        
        if screen_id not in self.available_screens:
            logger.warning(f"Неизвестный экран: {screen_id}")
            return None
        
        try:
            return self.available_screens[screen_id](monitor)
        except Exception as e:
            logger.error(f"Ошибка генерации экрана {screen_id}: {e}")
            return {
                'title': 'ERROR',
                'lines': [str(e)[:20]]
            }
    
    # Функции генерации экранов
    
    def _screen_cpu(self, monitor: SystemMonitor) -> Dict:
        """Экран загрузки CPU с индикаторами"""
        cpu_percent = monitor.get_cpu_percent()
        temp = monitor.get_cpu_temp()
        
        # Определение статуса по загрузке
        if cpu_percent < 30:
            status = "IDLE"
            bars = "██░░░░░░░░"
        elif cpu_percent < 70:
            status = "WORK"
            bars = "█████░░░░░"
        elif cpu_percent < 90:
            status = "HIGH"
            bars = "████████░░"
        else:
            status = "MAX!"
            bars = "██████████"
        
        line1 = f"Load:{cpu_percent:4.1f}% {bars}"
        
        # Вторая строка с температурой
        if temp:
            # Индикатор температуры
            if temp < 50:
                temp_status = "COOL"
                temp_bars = "◆◆◇◇◇"
            elif temp < 70:
                temp_status = "NORM"
                temp_bars = "◆◆◆◇◇"
            elif temp < 85:
                temp_status = "WARM"
                temp_bars = "◆◆◆◆◇"
            else:
                temp_status = "HOT!"
                temp_bars = "◆◆◆◆◆"
            
            line2 = f"Temp:{temp:4.1f}C {temp_bars}"
        else:
            line2 = f"Status: {status}"
        
        return {
            'title': 'CPU',
            'lines': [line1, line2]
        }
    
    def _screen_memory(self, monitor: SystemMonitor) -> Dict:
        """Экран использования памяти"""
        mem = monitor.get_memory_info()
        
        # Первая строка - использование
        line1 = f"Used:{mem['used']:4.1f}/{mem['total']:.1f}GB ({mem['percent']:.0f}%)"
        
        # Вторая строка зависит от заполненности
        if mem['percent'] < 50:
            line2 = f"Free:{mem['free']:5.1f}GB  OK"
        elif mem['percent'] < 80:
            line2 = f"Free:{mem['free']:5.1f}GB  WARN"
        else:
            line2 = f"Free:{mem['free']:5.1f}GB  LOW!"
        
        return {
            'title': 'Memory',
            'lines': [line1, line2]
        }
    
    def _screen_disk(self, monitor: SystemMonitor) -> Dict:
        """Экран использования диска с I/O"""
        disk = monitor.get_disk_usage('/')
        io = monitor.get_disk_io_speed()
        
        # Первая строка - использование
        line1 = f"Used:{disk['used']:4.1f}/{disk['total']:.1f}GB ({disk['percent']:.0f}%)"
        
        # Вторая строка - I/O если есть активность, иначе свободное место
        read_kb = io['read'] / 1024
        write_kb = io['write'] / 1024
        
        if read_kb > 10 or write_kb > 10:
            # Показываем скорости I/O
            if read_kb > 1024 or write_kb > 1024:
                # В мегабайтах
                read_mb = read_kb / 1024
                write_mb = write_kb / 1024
                line2 = f"I/O: R{read_mb:.1f} W{write_mb:.1f}MB/s"
                if read_mb > 5 or write_mb > 5:
                    line2 += " ↑↑"
            else:
                # В килобайтах
                line2 = f"I/O: R{read_kb:.0f} W{write_kb:.0f}KB/s"
        else:
            # Показываем свободное место
            if disk['percent'] > 90:
                line2 = f"Free:{disk['free']:5.1f}GB  FULL!"
            else:
                line2 = f"Free:{disk['free']:5.1f}GB"
        
        return {
            'title': 'Disk /',
            'lines': [line1, line2]
        }
    
    def _screen_network(self, monitor: SystemMonitor) -> Dict:
        """Экран сетевой активности"""
        speeds = monitor.get_network_speed()
        local_ip = monitor.get_local_ip()
        
        # Поиск активного интерфейса
        main_iface = None
        main_speed = None
        for iface in ['eth0', 'end0', 'enp0s3', 'wlan0']:
            if iface in speeds:
                main_iface = iface
                main_speed = speeds[iface]
                break
        
        # Первая строка - IP адрес
        if local_ip:
            line1 = f"IP: {local_ip}"
        else:
            line1 = "IP: Not connected"
        
        # Вторая строка - скорость
        if main_speed:
            rx_kb = main_speed['rx'] / 1024
            tx_kb = main_speed['tx'] / 1024
            
            # Определяем единицы измерения
            if rx_kb > 1024 or tx_kb > 1024:
                rx_mb = rx_kb / 1024
                tx_mb = tx_kb / 1024
                line2 = f"↓{rx_mb:.1f} ↑{tx_mb:.1f} MB/s"
                if rx_mb > 5 or tx_mb > 5:
                    line2 += " ▲▲"
            elif rx_kb > 1 or tx_kb > 1:
                line2 = f"↓{rx_kb:.0f} ↑{tx_kb:.0f} KB/s"
            else:
                line2 = "Status: Connected IDLE"
        else:
            line2 = "No activity"
        
        return {
            'title': f'Net {main_iface or ""}',
            'lines': [line1, line2]
        }
    
    def _screen_vpn(self, monitor: SystemMonitor) -> Dict:
        """Экран VPN с улучшенной индикацией"""
        vpn_ip = monitor.get_vpn_ip('wg0')
        
        if vpn_ip:
            line1 = f"IP: {vpn_ip}"
            line2 = "Status: Connected ✓"
        else:
            line1 = "Status: Disconnected"
            line2 = "No VPN connection"
        
        return {
            'title': 'VPN WireGuard',
            'lines': [line1, line2]
        }
    
    def _screen_smart(self, monitor: SystemMonitor) -> Dict:
        """Экран SMART статуса"""
        smart_status = monitor.get_smart_status()
        
        if smart_status:
            line1 = f"Status: {smart_status}"
            
            if smart_status == 'OK':
                line2 = "Disk health: Good ✓"
            elif smart_status == 'FAIL':
                line2 = "Warning: Check disk!"
            else:
                line2 = "Status: Unknown"
        else:
            line1 = "SMART: Not supported"
            line2 = "Device: /dev/mmcblk0"
        
        return {
            'title': 'SMART Status',
            'lines': [line1, line2]
        }
    
    def _screen_uptime(self, monitor: SystemMonitor) -> Dict:
        """Экран времени работы"""
        uptime = monitor.get_uptime()
        
        line1 = f"Uptime: {uptime}"
        
        # Дополнительная информация
        if 'd' in uptime:
            # Долгий uptime
            line2 = "System stable ✓"
        else:
            # Недавняя загрузка
            line2 = "Orange Pi Zero 3"
        
        return {
            'title': 'System',
            'lines': [line1, line2]
        }
    
    def _screen_temperature(self, monitor: SystemMonitor) -> Dict:
        """Экран детальной температуры"""
        temp = monitor.get_cpu_temp()
        
        if temp:
            # Визуальный индикатор
            if temp < 50:
                status = "COOL ✓"
                bars = "◆◆◇◇◇"
            elif temp < 70:
                status = "NORMAL"
                bars = "◆◆◆◇◇"
            elif temp < 85:
                status = "WARM"
                bars = "◆◆◆◆◇"
            else:
                status = "HOT! ⚠"
                bars = "◆◆◆◆◆"
            
            line1 = f"CPU:{temp:5.1f}C {bars}"
            line2 = f"Status: {status}"
        else:
            line1 = "Temperature: N/A"
            line2 = "Sensor not found"
        
        return {
            'title': 'Temperature',
            'lines': [line1, line2]
        }
    
    def _screen_ip_detailed(self, monitor: SystemMonitor) -> Dict:
        """Экран детальной информации об IP"""
        local_ip = monitor.get_local_ip()
        public_ip = monitor.get_public_ip()
        
        if local_ip:
            line1 = f"Local: {local_ip}"
        else:
            line1 = "Local: N/A"
        
        if public_ip:
            line2 = f"Public: {public_ip}"
        else:
            line2 = "Public: Checking..."
        
        return {
            'title': 'IP Addresses',
            'lines': [line1, line2]
        }
    
    def _screen_system_overview(self, monitor: SystemMonitor) -> Dict:
        """Экран общего обзора системы"""
        cpu = monitor.get_cpu_percent()
        mem = monitor.get_memory_info()
        disk = monitor.get_disk_usage('/')
        
        # Компактный формат
        line1 = f"CPU:{cpu:.0f}% RAM:{mem['percent']:.0f}% DSK:{disk['percent']:.0f}%"
        
        # Статусы
        statuses = []
        if cpu < 70:
            statuses.append("CPU:OK")
        else:
            statuses.append("CPU:HIGH")
        
        if mem['percent'] < 80:
            statuses.append("RAM:OK")
        else:
            statuses.append("RAM:LOW")
        
        line2 = " ".join(statuses)
        
        return {
            'title': 'Overview',
            'lines': [line1, line2]
        }
    
    def format_bytes(self, bytes_value: float) -> str:
        """
        Форматирование байтов в читаемый вид
        
        Args:
            bytes_value: значение в байтах
            
        Returns:
            Отформатированная строка
        """
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if bytes_value < 1024.0:
                return f"{bytes_value:.1f}{unit}"
            bytes_value /= 1024.0
        return f"{bytes_value:.1f}PB"
    
    def get_visual_bar(self, percent: float, length: int = 10) -> str:
        """
        Создание визуального индикатора
        
        Args:
            percent: процент заполнения (0-100)
            length: длина индикатора
            
        Returns:
            Строка с визуальным индикатором
        """
        filled = int(length * (percent / 100))
        return '█' * filled + '░' * (length - filled)
