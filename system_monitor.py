#!/usr/bin/env python3
"""
Модуль мониторинга системных параметров
Сбор информации о CPU, RAM, дисках, сети и т.д.
"""

import psutil
import socket
import subprocess
import logging
import time
from typing import Dict, Optional, List
from pathlib import Path

logger = logging.getLogger(__name__)


class SystemMonitor:
    """Класс для мониторинга системных параметров"""
    
    def __init__(self):
        """Инициализация мониторинга"""
        self.last_net_io = None
        self.last_net_time = None
        self.last_disk_io = None
        self.last_disk_time = None
        
        # Инициализация счетчиков
        self._update_network_counters()
        self._update_disk_counters()
    
    def get_cpu_percent(self) -> float:
        """
        Получение загрузки CPU
        
        Returns:
            Загрузка CPU в процентах
        """
        try:
            return psutil.cpu_percent(interval=0.1)
        except Exception as e:
            logger.error(f"Ошибка получения загрузки CPU: {e}")
            return 0.0
    
    def get_cpu_temp(self) -> Optional[float]:
        """
        Получение температуры CPU
        
        Returns:
            Температура в градусах Цельсия или None
        """
        try:
            # Попытка чтения из thermal_zone
            thermal_paths = [
                '/sys/class/thermal/thermal_zone0/temp',
                '/sys/class/thermal/thermal_zone1/temp',
            ]
            
            for path in thermal_paths:
                if Path(path).exists():
                    with open(path, 'r') as f:
                        temp = int(f.read().strip()) / 1000.0
                        if 0 < temp < 150:  # Валидация
                            return temp
            
            # Альтернативный способ через psutil
            temps = psutil.sensors_temperatures()
            if temps:
                for name, entries in temps.items():
                    for entry in entries:
                        if 0 < entry.current < 150:
                            return entry.current
            
            return None
            
        except Exception as e:
            logger.debug(f"Не удалось получить температуру CPU: {e}")
            return None
    
    def get_memory_info(self) -> Dict[str, float]:
        """
        Получение информации о памяти
        
        Returns:
            Словарь с информацией о памяти
        """
        try:
            mem = psutil.virtual_memory()
            return {
                'total': mem.total / (1024**3),  # GB
                'used': mem.used / (1024**3),    # GB
                'free': mem.available / (1024**3),  # GB
                'percent': mem.percent
            }
        except Exception as e:
            logger.error(f"Ошибка получения информации о памяти: {e}")
            return {'total': 0, 'used': 0, 'free': 0, 'percent': 0}
    
    def get_disk_usage(self, path: str = '/') -> Dict[str, float]:
        """
        Получение информации об использовании диска
        
        Args:
            path: путь к точке монтирования
            
        Returns:
            Словарь с информацией о диске
        """
        try:
            disk = psutil.disk_usage(path)
            return {
                'total': disk.total / (1024**3),  # GB
                'used': disk.used / (1024**3),    # GB
                'free': disk.free / (1024**3),    # GB
                'percent': disk.percent
            }
        except Exception as e:
            logger.error(f"Ошибка получения информации о диске {path}: {e}")
            return {'total': 0, 'used': 0, 'free': 0, 'percent': 0}
    
    def _update_disk_counters(self):
        """Обновление счетчиков дискового I/O"""
        try:
            self.last_disk_io = psutil.disk_io_counters()
            self.last_disk_time = time.time()
        except Exception as e:
            logger.debug(f"Ошибка обновления счетчиков диска: {e}")
    
    def get_disk_io_speed(self) -> Dict[str, float]:
        """
        Получение скорости чтения/записи диска
        
        Returns:
            Словарь со скоростями в байтах/сек
        """
        try:
            current_io = psutil.disk_io_counters()
            current_time = time.time()
            
            if self.last_disk_io is None:
                self._update_disk_counters()
                return {'read': 0, 'write': 0}
            
            time_delta = current_time - self.last_disk_time
            if time_delta == 0:
                return {'read': 0, 'write': 0}
            
            read_speed = (current_io.read_bytes - self.last_disk_io.read_bytes) / time_delta
            write_speed = (current_io.write_bytes - self.last_disk_io.write_bytes) / time_delta
            
            self._update_disk_counters()
            
            return {
                'read': max(0, read_speed),
                'write': max(0, write_speed)
            }
            
        except Exception as e:
            logger.error(f"Ошибка получения скорости диска: {e}")
            return {'read': 0, 'write': 0}
    
    def _update_network_counters(self):
        """Обновление счетчиков сети"""
        try:
            self.last_net_io = psutil.net_io_counters(pernic=True)
            self.last_net_time = time.time()
        except Exception as e:
            logger.debug(f"Ошибка обновления счетчиков сети: {e}")
    
    def get_network_speed(self, interface: str = None) -> Dict[str, Dict[str, float]]:
        """
        Получение скорости сети
        
        Args:
            interface: имя интерфейса (если None, возвращаются все)
            
        Returns:
            Словарь со скоростями RX/TX для каждого интерфейса
        """
        try:
            current_io = psutil.net_io_counters(pernic=True)
            current_time = time.time()
            
            if self.last_net_io is None:
                self._update_network_counters()
                return {}
            
            time_delta = current_time - self.last_net_time
            if time_delta == 0:
                return {}
            
            speeds = {}
            
            for iface, current in current_io.items():
                if interface and iface != interface:
                    continue
                
                if iface not in self.last_net_io:
                    continue
                
                last = self.last_net_io[iface]
                
                rx_speed = (current.bytes_recv - last.bytes_recv) / time_delta
                tx_speed = (current.bytes_sent - last.bytes_sent) / time_delta
                
                speeds[iface] = {
                    'rx': max(0, rx_speed),
                    'tx': max(0, tx_speed)
                }
            
            self._update_network_counters()
            return speeds
            
        except Exception as e:
            logger.error(f"Ошибка получения скорости сети: {e}")
            return {}
    
    def get_local_ip(self, interface: str = None) -> Optional[str]:
        """
        Получение локального IP адреса
        
        Args:
            interface: имя интерфейса (если None, определяется автоматически)
            
        Returns:
            IP адрес или None
        """
        try:
            if interface:
                addrs = psutil.net_if_addrs()
                if interface in addrs:
                    for addr in addrs[interface]:
                        if addr.family == socket.AF_INET:
                            return addr.address
            
            # Автоматическое определение
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
            
        except Exception as e:
            logger.debug(f"Ошибка получения локального IP: {e}")
            return None
    
    def get_vpn_ip(self, interface: str = 'wg0') -> Optional[str]:
        """
        Получение IP адреса VPN интерфейса
        
        Args:
            interface: имя VPN интерфейса
            
        Returns:
            IP адрес или None
        """
        try:
            addrs = psutil.net_if_addrs()
            if interface in addrs:
                for addr in addrs[interface]:
                    if addr.family == socket.AF_INET:
                        return addr.address
            return None
        except Exception as e:
            logger.debug(f"Ошибка получения VPN IP: {e}")
            return None
    
    def get_public_ip(self) -> Optional[str]:
        """
        Получение публичного IP адреса
        
        Returns:
            IP адрес или None
        """
        try:
            # Используем curl для получения публичного IP
            result = subprocess.run(
                ['curl', '-s', '--max-time', '3', 'ifconfig.me'],
                capture_output=True,
                text=True,
                timeout=5
            )
            
            if result.returncode == 0:
                ip = result.stdout.strip()
                # Простая валидация IP
                parts = ip.split('.')
                if len(parts) == 4 and all(part.isdigit() and 0 <= int(part) <= 255 for part in parts):
                    return ip
            
            return None
            
        except Exception as e:
            logger.debug(f"Ошибка получения публичного IP: {e}")
            return None
    
    def get_smart_status(self, device: str = '/dev/mmcblk0') -> Optional[str]:
        """
        Получение SMART статуса устройства
        
        Args:
            device: путь к устройству
            
        Returns:
            Статус или None
        """
        try:
            result = subprocess.run(
                ['smartctl', '-H', device],
                capture_output=True,
                text=True,
                timeout=5
            )
            
            output = result.stdout.lower()
            
            if 'passed' in output or 'ok' in output:
                return 'OK'
            elif 'fail' in output:
                return 'FAIL'
            else:
                return 'UNKNOWN'
                
        except FileNotFoundError:
            logger.debug("smartctl не установлен")
            return None
        except Exception as e:
            logger.debug(f"Ошибка получения SMART статуса: {e}")
            return None
    
    def get_uptime(self) -> str:
        """
        Получение времени работы системы
        
        Returns:
            Строка вида "1д 2ч 30м"
        """
        try:
            boot_time = psutil.boot_time()
            uptime_seconds = time.time() - boot_time
            
            days = int(uptime_seconds // 86400)
            hours = int((uptime_seconds % 86400) // 3600)
            minutes = int((uptime_seconds % 3600) // 60)
            
            if days > 0:
                return f"{days}д {hours}ч {minutes}м"
            elif hours > 0:
                return f"{hours}ч {minutes}м"
            else:
                return f"{minutes}м"
                
        except Exception as e:
            logger.error(f"Ошибка получения uptime: {e}")
            return "N/A"
    
    def get_all_stats(self) -> Dict:
        """
        Получение всех статистических данных
        
        Returns:
            Словарь со всеми метриками
        """
        return {
            'cpu_percent': self.get_cpu_percent(),
            'cpu_temp': self.get_cpu_temp(),
            'memory': self.get_memory_info(),
            'disk': self.get_disk_usage(),
            'disk_io': self.get_disk_io_speed(),
            'network': self.get_network_speed(),
            'local_ip': self.get_local_ip(),
            'vpn_ip': self.get_vpn_ip(),
            'public_ip': self.get_public_ip(),
            'smart': self.get_smart_status(),
            'uptime': self.get_uptime()
        }
