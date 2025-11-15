#!/usr/bin/env python3
"""
OLED System Monitor - Главный модуль (обновлённая версия)
Система мониторинга Orange Pi с OLED SSD1306 и навигацией с 3 кнопками
"""

import time
import logging
import argparse
import signal
import sys
import os
from threading import Thread, Event
from pathlib import Path
from typing import Optional, Dict, Any

from config_manager import ConfigManager
from oled_display import OLEDDisplay
from system_monitor import SystemMonitor
from button_handler import ButtonHandler
from web_api import WebAPI
from screen_manager import ScreenManager
from navigation_manager import NavigationManager, NavigationState
from settings_screens import SettingsScreens

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class OLEDMonitorApp:
    """Главный класс приложения с навигацией"""
    
    def __init__(self, config_path: str):
        """
        Инициализация приложения
        
        Args:
            config_path: путь к файлу конфигурации
        """
        self.config_path = config_path
        self.running = Event()
        self.running.set()
        
        # Загрузка конфигурации
        logger.info(f"Загрузка конфигурации из {config_path}")
        self.config_manager = ConfigManager(config_path)
        self.config = self.config_manager.load()
        
        # Инициализация компонентов
        self.system_monitor = SystemMonitor()
        self.screen_manager = ScreenManager(self.config)
        self.navigation_manager = NavigationManager(self.config)
        self.settings_screens = SettingsScreens()
        self.oled_display = None
        self.button_handler = None
        self.web_api = None
        
        # Потоки
        self.display_thread = None
        self.button_thread = None
        self.web_thread = None
        
        # Анимации
        self.transition_type = self.config.get('display', {}).get('transition', 'fade')
        self.transition_speed = self.config.get('display', {}).get('transition_speed', 'medium')
        
    def initialize_components(self):
        """Инициализация всех компонентов системы"""
        try:
            # OLED дисплей
            logger.info("Инициализация OLED дисплея")
            self.oled_display = OLEDDisplay(
                bus=self.config['i2c_bus'],
                address=self.config['i2c_address']
            )
            
            # Применение настроек дисплея
            display_config = self.config.get('display', {})
            if 'contrast' in display_config:
                self.oled_display.set_contrast(display_config['contrast'])
            if display_config.get('invert', False):
                self.oled_display.set_invert(True)
            
            # Кнопки (3 штуки)
            logger.info("Инициализация кнопок навигации")
            self.button_handler = ButtonHandler(
                config=self.config,
                on_left_click=self.on_left_click,
                on_ok_click=self.on_ok_click,
                on_right_click=self.on_right_click,
                on_left_long=self.on_left_long,
                on_ok_long=self.on_ok_long,
                on_right_long=self.on_right_long,
                on_left_right_combo=self.on_left_right_combo,
                on_all_combo=self.on_all_combo
            )
            
            # Web API
            logger.info(f"Инициализация Web API на порту {self.config['web_api_port']}")
            self.web_api = WebAPI(
                port=self.config['web_api_port'],
                system_monitor=self.system_monitor,
                screen_manager=self.screen_manager,
                config_manager=self.config_manager,
                on_reload=self.reload_config
            )
            
            logger.info("Все компоненты инициализированы успешно")
            return True
            
        except Exception as e:
            logger.error(f"Ошибка инициализации компонентов: {e}", exc_info=True)
            return False
    
    # ========================================================================
    # Обработчики кнопок
    # ========================================================================
    
    def on_left_click(self):
        """LEFT - Назад/Уменьшить/Прокрутка вверх"""
        logger.debug("LEFT clicked")
        self.navigation_manager.handle_left()
    
    def on_ok_click(self):
        """OK - Подтвердить/Войти/Выход"""
        logger.debug("OK clicked")
        self.navigation_manager.handle_ok()
    
    def on_right_click(self):
        """RIGHT - Вперёд/Увеличить/Прокрутка вниз"""
        logger.debug("RIGHT clicked")
        self.navigation_manager.handle_right()
    
    def on_left_long(self):
        """LEFT (долгое) - Уменьшить контраст"""
        logger.info("LEFT long press - уменьшение контраста")
        if self.oled_display:
            current = self.config.get('display', {}).get('contrast', 80)
            new_contrast = max(0, current - 10)
            self.oled_display.set_contrast(new_contrast)
            self._update_display_setting('contrast', new_contrast)
    
    def on_ok_long(self):
        """OK (долгое) - Показать информацию о системе"""
        logger.info("OK long press - system info")
        # Можно добавить временный экран с информацией
    
    def on_right_long(self):
        """RIGHT (долгое) - Увеличить контраст"""
        logger.info("RIGHT long press - увеличение контраста")
        if self.oled_display:
            current = self.config.get('display', {}).get('contrast', 80)
            new_contrast = min(100, current + 10)
            self.oled_display.set_contrast(new_contrast)
            self._update_display_setting('contrast', new_contrast)
    
    def on_left_right_combo(self):
        """LEFT+RIGHT - Возврат к авто-ротации / Быстрый выход"""
        logger.info("LEFT+RIGHT combo")
        self.navigation_manager.handle_left_right_combo()
    
    def on_all_combo(self):
        """LEFT+OK+RIGHT - Быстрый вход в настройки"""
        logger.info("LEFT+OK+RIGHT combo - quick settings")
        self.navigation_manager.handle_all_combo()
    
    # ========================================================================
    # Основной цикл отображения
    # ========================================================================
    
    def display_loop(self):
        """Основной цикл отображения информации"""
        logger.info("Запуск цикла отображения")
        last_rotate_time = time.time()
        last_screen_data = None
        
        while self.running.is_set():
            try:
                current_time = time.time()
                
                # Автопереключение экранов (если включено)
                if self.navigation_manager.is_auto_rotate_active():
                    rotate_seconds = self.config.get('rotate_seconds', 10)
                    if current_time - last_rotate_time >= rotate_seconds:
                        self.navigation_manager.handle_right()
                        last_rotate_time = current_time
                
                # Получение данных для отображения
                screen_data = self._get_screen_data()
                
                if screen_data and self.oled_display:
                    # Анимированный переход (если экран изменился)
                    if last_screen_data != screen_data:
                        self._animate_transition(last_screen_data, screen_data)
                        last_screen_data = screen_data
                    
                    # Отображение на OLED
                    self.oled_display.show_screen(
                        title=screen_data['title'],
                        lines=screen_data['lines']
                    )
                
                time.sleep(0.1)  # 10 FPS
                
            except Exception as e:
                logger.error(f"Ошибка в цикле отображения: {e}", exc_info=True)
                time.sleep(2)
    
    def _get_screen_data(self) -> dict:
        """
        Получение данных для текущего экрана
        
        Returns:
            Данные экрана {title, lines}
        """
        nav_data = self.navigation_manager.get_display_data()
        state = nav_data['state']
        
        # Главное меню или ручная навигация
        if state in ['auto_rotate', 'manual_nav']:
            screen_data = self.screen_manager.get_current_screen(self.system_monitor)
            
            # Если screen_manager вернул None — используем запасной экран (гарантируем dict)
            if not isinstance(screen_data, dict):
                screen_data = {'title': 'OLED Monitor', 'lines': ['Loading...', '']}
            
            # Добавляем индикаторы навигации (если включены)
            if self.config.get('navigation', {}).get('show_indicators', True):
                enabled_screens = self.screen_manager.get_enabled_screens()
                current_idx = nav_data.get('cursor_position', 0)
                total = len(enabled_screens) or 1
                
                # Индикатор позиции
                position_indicator = f"[{current_idx+1}/{total}]"
                
                # Индикатор режима
                if state == 'auto_rotate':
                    mode_indicator = "🔄"
                else:
                    mode_indicator = "⏸"
                
                # Модифицируем заголовок (безопасно берём title как строку)
                title = str(screen_data.get('title', ''))
                screen_data['title'] = f"◀{title[:11]}{position_indicator}▶"
            
            return screen_data
        
        # Детальный просмотр
        elif state == 'detail_view':
            screen_id = nav_data['screen_id'].replace('_details', '')
            return self._get_detail_screen(screen_id, nav_data['scroll_offset'])
        
        # Меню настроек
        elif state == 'settings_menu':
            menu_items = nav_data['menu_items']
            cursor_pos = nav_data['cursor_position']
            return self.settings_screens.render_settings_menu(menu_items, cursor_pos)
        
        # Подменю настроек
        elif state == 'settings_submenu':
            menu_items = nav_data['menu_items']
            cursor_pos = nav_data['cursor_position']
            screen_id = nav_data['screen_id']
            title = screen_id.replace('_', ' ').title()
            return self.settings_screens.render_submenu(title, menu_items, cursor_pos)
        
        # Редактирование настройки
        elif state == 'setting_edit':
            item = self.navigation_manager.get_current_level().data.get('item')
            if item:
                item_type = item['type']
                
                if item_type == 'slider':
                    return self.settings_screens.render_slider_edit(item)
                elif item_type == 'toggle':
                    return self.settings_screens.render_toggle_edit(item)
                elif item_type == 'number':
                    return self.settings_screens.render_number_edit(item)
                elif item_type == 'select':
                    return self.settings_screens.render_select_edit(item)
                elif item_type == 'action':
                    return self.settings_screens.render_action_confirm(item)
        
        # Fallback
        return {'title': 'OLED Monitor', 'lines': ['Loading...', '']}
    
    def _get_detail_screen(self, screen_id: str, scroll_offset: int) -> dict:
        """
        Получение детального экрана
        
        Args:
            screen_id: ID экрана
            scroll_offset: смещение прокрутки
            
        Returns:
            Данные экрана
        """
        if screen_id == 'cpu':
            return self._detail_cpu(scroll_offset)
        elif screen_id == 'memory':
            return self._detail_memory(scroll_offset)
        elif screen_id == 'disk':
            return self._detail_disk(scroll_offset)
        elif screen_id == 'network':
            return self._detail_network(scroll_offset)
        elif screen_id == 'system':
            return self._detail_system(scroll_offset)
        else:
            return {'title': f'◀ {screen_id} ✕▶', 'lines': ['No details', 'available']}
    
    def _detail_cpu(self, scroll: int) -> dict:
        """Детальный экран CPU"""
        cpu = self.system_monitor.get_cpu_percent()
        temp = self.system_monitor.get_cpu_temp()
        
        lines_all = [
            f"Load: {cpu:.1f}%",
            f"Temp: {temp:.1f}C" if temp else "Temp: N/A",
        ]
        
        # Прокрутка
        visible_lines = lines_all[scroll:scroll+2]
        while len(visible_lines) < 2:
            visible_lines.append('')
        
        return {'title': '◀ CPU Details  ✕▶', 'lines': visible_lines}
    
    def _detail_memory(self, scroll: int) -> dict:
        """Детальный экран Memory"""
        mem = self.system_monitor.get_memory_info()
        
        lines_all = [
            f"Total: {mem['total']:.1f}GB",
            f"Used: {mem['used']:.1f}GB",
            f"Free: {mem['free']:.1f}GB",
            f"Usage: {mem['percent']:.0f}%",
        ]
        
        visible_lines = lines_all[scroll:scroll+2]
        while len(visible_lines) < 2:
            visible_lines.append('')
        
        return {'title': '◀ Memory Det   ✕▶', 'lines': visible_lines}
    
    def _detail_disk(self, scroll: int) -> dict:
        """Детальный экран Disk"""
        disk = self.system_monitor.get_disk_usage('/')
        io = self.system_monitor.get_disk_io_speed()
        
        lines_all = [
            f"Used: {disk['used']:.1f}GB",
            f"Free: {disk['free']:.1f}GB",
            f"R: {io['read']/1024:.0f}KB/s",
            f"W: {io['write']/1024:.0f}KB/s",
        ]
        
        visible_lines = lines_all[scroll:scroll+2]
        while len(visible_lines) < 2:
            visible_lines.append('')
        
        return {'title': '◀ Disk Details ✕▶', 'lines': visible_lines}
    
    def _detail_network(self, scroll: int) -> dict:
        """Детальный экран Network"""
        local_ip = self.system_monitor.get_local_ip()
        speeds = self.system_monitor.get_network_speed()
        
        lines_all = [
            f"IP: {local_ip or 'N/A'}",
        ]
        
        for iface, speed in speeds.items():
            rx_kb = speed['rx'] / 1024
            tx_kb = speed['tx'] / 1024
            lines_all.append(f"{iface}: {rx_kb:.0f}/{tx_kb:.0f}KB")
        
        visible_lines = lines_all[scroll:scroll+2]
        while len(visible_lines) < 2:
            visible_lines.append('')
        
        return {'title': '◀ Net Details  ✕▶', 'lines': visible_lines}
    
    def _detail_system(self, scroll: int) -> dict:
        """Детальный экран System"""
        uptime = self.system_monitor.get_uptime()
        
        lines_all = [
            f"Uptime: {uptime}",
            "Orange Pi Zero 3",
            "Debian 12",
        ]
        
        visible_lines = lines_all[scroll:scroll+2]
        while len(visible_lines) < 2:
            visible_lines.append('')
        
        return {'title': '◀ System Det   ✕▶', 'lines': visible_lines}
    
    # ========================================================================
    # Анимации переходов
    # ========================================================================
    def _animate_transition(self, old_screen: Optional[dict], new_screen: dict):
        """
        Анимированный переход между экранами
        
        Args:
            old_screen: данные старого экрана (может быть None)
            new_screen: данные нового экрана
        """
        if not self.oled_display or not old_screen:
            return

        # Уточняем тип для статического анализатора после проверки
        assert old_screen is not None

        transition_type = self.transition_type
        speed = self._get_transition_speed()
        
        try:
            if transition_type == 'fade':
                self._animate_fade(old_screen, new_screen, speed)
            elif transition_type == 'slide_left':
                self._animate_slide(old_screen, new_screen, speed, direction='left')
            elif transition_type == 'slide_right':
                self._animate_slide(old_screen, new_screen, speed, direction='right')
            elif transition_type == 'none':
                pass  # Без анимации
        except Exception as e:
            logger.error(f"Ошибка анимации: {e}")
            logger.error(f"Ошибка анимации: {e}")
    
    def _get_transition_speed(self) -> int:
        """Получение скорости анимации в миллисекундах"""
        speed_map = {
            'fast': 100,
            'medium': 200,
            'slow': 400
        }
        return speed_map.get(self.transition_speed, 200)
    
    def _animate_fade(self, old_screen: dict, new_screen: dict, duration_ms: int):
        """Fade анимация"""
        steps = 5
        step_duration = duration_ms / steps / 1000.0
        
        # Fade out
        for i in range(steps):
            time.sleep(step_duration)
        
        # Fade in (новый экран уже отобразится в следующем кадре)
    
    def _animate_slide(self, old_screen: dict, new_screen: dict, duration_ms: int, direction: str):
        """Slide анимация"""
        # Упрощенная версия - просто задержка
        time.sleep(duration_ms / 1000.0)
    
    # ========================================================================
    # Управление настройками
    # ========================================================================
    
    def _update_display_setting(self, key: str, value):
        """Обновление настройки дисплея"""
        if 'display' not in self.config:
            self.config['display'] = {}
        
        self.config['display'][key] = value
        self.config_manager.save(self.config)
        logger.info(f"Настройка дисплея обновлена: {key}={value}")
    
    def reload_config(self):
        """Перезагрузка конфигурации"""
        logger.info("Перезагрузка конфигурации")
        try:
            self.config = self.config_manager.load()
            self.screen_manager.update_config(self.config)
            self.navigation_manager.config = self.config
            
            # Применение настроек дисплея
            display_config = self.config.get('display', {})
            if self.oled_display:
                if 'contrast' in display_config:
                    self.oled_display.set_contrast(display_config['contrast'])
                if 'invert' in display_config:
                    self.oled_display.set_invert(display_config['invert'])
            
            self.transition_type = display_config.get('transition', 'fade')
            self.transition_speed = display_config.get('transition_speed', 'medium')
            
            logger.info("Конфигурация успешно перезагружена")
            return True
        except Exception as e:
            logger.error(f"Ошибка перезагрузки конфигурации: {e}")
            return False
    
    # ========================================================================
    # Lifecycle
    # ========================================================================
    
    def start(self):
        """Запуск приложения"""
        logger.info("=" * 60)
        logger.info("OLED System Monitor - Запуск (v2.0 с навигацией)")
        logger.info("=" * 60)
        
        if not self.initialize_components():
            logger.error("Не удалось инициализировать компоненты")
            return False
        
        # Запуск потоков
        try:
            # Поток отображения
            self.display_thread = Thread(target=self.display_loop, daemon=True)
            self.display_thread.start()
            logger.info("Поток отображения запущен")
            
            # Поток кнопок
            if self.button_handler:
                self.button_thread = Thread(
                    target=self.button_handler.start,
                    daemon=True
                )
                self.button_thread.start()
                logger.info("Поток обработки кнопок запущен")
            
            # Поток Web API
            if self.web_api:
                self.web_thread = Thread(
                    target=self.web_api.start,
                    daemon=True
                )
                self.web_thread.start()
                logger.info(f"Web API запущен на http://0.0.0.0:{self.config['web_api_port']}")
            
            logger.info("Все потоки запущены успешно")
            logger.info("=" * 60)
            logger.info("Управление:")
            logger.info("  LEFT   - Назад/Уменьшить/Вверх")
            logger.info("  OK     - Подтвердить/Войти/Выход")
            logger.info("  RIGHT  - Вперёд/Увеличить/Вниз")
            logger.info("  L+R    - Возврат к авто-ротации")
            logger.info("  L+O+R  - Быстрый вход в настройки")
            logger.info("=" * 60)
            logger.info("Нажмите Ctrl+C для остановки")
            
            # Основной цикл ожидания
            while self.running.is_set():
                time.sleep(1)
            
            return True
            
        except Exception as e:
            logger.error(f"Ошибка запуска приложения: {e}", exc_info=True)
            return False
    
    def stop(self):
        """Остановка приложения"""
        logger.info("Остановка приложения")
        self.running.clear()
        
        # Остановка компонентов
        if self.button_handler:
            self.button_handler.stop()
        
        if self.oled_display:
            self.oled_display.show_text("System", "stopped")
            time.sleep(1)
            self.oled_display.clear()
        
        logger.info("Приложение остановлено")


def signal_handler(signum, frame):
    """Обработчик сигналов завершения"""
    logger.info(f"Получен сигнал {signum}")
    if hasattr(signal_handler, 'app'):
        signal_handler.app.stop()
    sys.exit(0)


def main():
    """Точка входа в приложение"""
    parser = argparse.ArgumentParser(
        description='OLED System Monitor для Orange Pi (v2.0 с навигацией)'
    )
    parser.add_argument(
        '--config',
        default='/etc/oled_monitor/config.yaml',
        help='Путь к файлу конфигурации'
    )
    args = parser.parse_args()
    
    # Создание приложения
    app = OLEDMonitorApp(args.config)
    signal_handler.app = app
    
    # Установка обработчиков сигналов
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # Запуск
    try:
        app.start()
    except KeyboardInterrupt:
        logger.info("Получен сигнал прерывания")
    except Exception as e:
        logger.error(f"Критическая ошибка: {e}", exc_info=True)
    finally:
        app.stop()


if __name__ == '__main__':
    main()
