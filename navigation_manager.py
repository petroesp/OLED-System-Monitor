#!/usr/bin/env python3
"""
Модуль управления навигацией по меню и экранам
Поддержка многоуровневой навигации с проваливанием
"""

import logging
from typing import Dict, List, Optional, Tuple
from enum import Enum
from dataclasses import dataclass

logger = logging.getLogger(__name__)


class NavigationState(Enum):
    """Состояния навигации"""
    AUTO_ROTATE = "auto_rotate"          # Автоматическая ротация
    MANUAL_NAV = "manual_nav"            # Ручная навигация
    DETAIL_VIEW = "detail_view"          # Детальный просмотр
    SETTINGS_MENU = "settings_menu"      # Меню настроек
    SETTINGS_SUBMENU = "settings_submenu"  # Подменю настроек
    SETTING_EDIT = "setting_edit"        # Редактирование параметра


@dataclass
class NavigationLevel:
    """Уровень навигации"""
    level: int                    # Уровень (0=главное меню, 1=детали, 2=настройки)
    state: NavigationState        # Состояние
    screen_id: str               # ID текущего экрана
    cursor_position: int = 0     # Позиция курсора
    scroll_offset: int = 0       # Смещение прокрутки
    data: Optional[Dict] = None  # Дополнительные данные
    
    def __post_init__(self):
        if self.data is None:
            self.data = {}


class NavigationManager:
    """Менеджер многоуровневой навигации"""
    
    def __init__(self, config: Dict):
        """
        Инициализация менеджера навигации
        
        Args:
            config: конфигурация системы
        """
        self.config = config
        self.config_manager = None  # Будет установлен извне
        
        # Стек навигации
        self.navigation_stack: List[NavigationLevel] = []
        
        # Текущее состояние
        self.current_state = NavigationState.AUTO_ROTATE
        self.auto_rotate_enabled = config.get('auto_rotate', True)
        
        # Инициализация главного меню
        self._init_main_menu()
        
        # Настройки меню
        self.settings_menu = self._build_settings_menu()
        
        logger.info("NavigationManager инициализирован")
    
    def _init_main_menu(self):
        """Инициализация главного меню"""
        self.navigation_stack = [
            NavigationLevel(
                level=0,
                state=NavigationState.AUTO_ROTATE,
                screen_id='cpu',
                cursor_position=0
            )
        ]
    
    def _build_settings_menu(self) -> Dict:
        """
        Построение структуры меню настроек
        
        Returns:
            Иерархическая структура меню
        """
        return {
            'items': [
                {
                    'id': 'display',
                    'title': 'Display',
                    'type': 'submenu',
                    'items': [
                        {'id': 'contrast', 'title': 'Contrast', 'type': 'slider', 'min': 0, 'max': 100, 'step': 10, 'value': 80, 'unit': '%'},
                        {'id': 'invert', 'title': 'Invert', 'type': 'toggle', 'value': False},
                        {'id': 'flip', 'title': 'Flip', 'type': 'toggle', 'value': False},
                        {'id': 'transition', 'title': 'Transition', 'type': 'select', 'options': ['none', 'fade', 'slide_left', 'slide_right'], 'value': 'fade'},
                        {'id': 'trans_speed', 'title': 'Speed', 'type': 'select', 'options': ['fast', 'medium', 'slow'], 'value': 'medium'},
                        {'id': 'test_pattern', 'title': 'Test', 'type': 'action'},
                    ]
                },
                {
                    'id': 'rotation',
                    'title': 'Rotation',
                    'type': 'submenu',
                    'items': [
                        {'id': 'auto_rotate', 'title': 'Auto Rotate', 'type': 'toggle', 'value': True},
                        {'id': 'interval', 'title': 'Interval', 'type': 'slider', 'min': 3, 'max': 60, 'step': 1, 'value': 10, 'unit': 'sec'},
                        {'id': 'smooth_trans', 'title': 'Smooth Trans', 'type': 'toggle', 'value': True},
                    ]
                },
                {
                    'id': 'screens',
                    'title': 'Screens',
                    'type': 'submenu',
                    'items': self._build_screens_menu()
                },
                {
                    'id': 'system',
                    'title': 'System',
                    'type': 'submenu',
                    'items': [
                        {'id': 'web_api_port', 'title': 'Web API Port', 'type': 'number', 'min': 1024, 'max': 65535, 'value': 8080},
                        {'id': 'log_level', 'title': 'Log Level', 'type': 'select', 'options': ['DEBUG', 'INFO', 'WARNING', 'ERROR'], 'value': 'INFO'},
                        {'id': 'restart', 'title': 'Restart Service', 'type': 'action'},
                        {'id': 'factory_reset', 'title': 'Factory Reset', 'type': 'action'},
                    ]
                },
                {
                    'id': 'about',
                    'title': 'About',
                    'type': 'info',
                    'content': [
                        'OLED System Monitor',
                        'Version: 1.0.0',
                        'Build: 2024-01-15',
                        'Orange Pi Zero 3',
                        'github.com/user/repo'
                    ]
                }
            ]
        }
    
    def _build_screens_menu(self) -> List[Dict]:
        """
        Построение меню управления экранами
        
        Returns:
            Список пунктов меню для экранов
        """
        screens = self.config.get('screens', [])
        return [
            {
                'id': screen['id'],
                'title': screen['id'].upper(),
                'type': 'toggle',
                'value': screen.get('enabled', False)
            }
            for screen in screens
        ]
    
    def get_current_level(self) -> NavigationLevel:
        """
        Получение текущего уровня навигации
        
        Returns:
            Текущий уровень
        """
        return self.navigation_stack[-1] if self.navigation_stack else None
    
    def handle_left(self):
        """Обработка нажатия LEFT"""
        current = self.get_current_level()
        
        if current.state == NavigationState.AUTO_ROTATE:
            # Остановка авто-ротации, переход к ручной навигации
            self._stop_auto_rotate()
            self._navigate_previous()
            
        elif current.state == NavigationState.MANUAL_NAV:
            # Предыдущий экран
            self._navigate_previous()
            
        elif current.state == NavigationState.DETAIL_VIEW:
            # Прокрутка вверх
            self._scroll_up()
            
        elif current.state in [NavigationState.SETTINGS_MENU, NavigationState.SETTINGS_SUBMENU]:
            # Курсор вверх
            self._move_cursor_up()
            
        elif current.state == NavigationState.SETTING_EDIT:
            # Уменьшить значение
            self._decrease_value()
        
        logger.debug(f"LEFT: state={current.state.value}")
    
    def handle_ok(self):
        """Обработка нажатия OK"""
        current = self.get_current_level()
        
        if current.state == NavigationState.AUTO_ROTATE:
            # Остановка авто-ротации, вход в детали
            self._stop_auto_rotate()
            self._enter_details()
            
        elif current.state == NavigationState.MANUAL_NAV:
            # Вход в детали текущего экрана
            if current.screen_id == 'settings':
                self._enter_settings()
            else:
                self._enter_details()
            
        elif current.state == NavigationState.DETAIL_VIEW:
            # Выход из деталей
            self._exit_details()
            
        elif current.state in [NavigationState.SETTINGS_MENU, NavigationState.SETTINGS_SUBMENU]:
            # Вход в выбранный пункт меню
            self._enter_menu_item()
            
        elif current.state == NavigationState.SETTING_EDIT:
            # Сохранить и выйти
            self._save_and_exit()
        
        logger.debug(f"OK: state={current.state.value}")
    
    def handle_right(self):
        """Обработка нажатия RIGHT"""
        current = self.get_current_level()
        
        if current.state == NavigationState.AUTO_ROTATE:
            # Остановка авто-ротации, переход к ручной навигации
            self._stop_auto_rotate()
            self._navigate_next()
            
        elif current.state == NavigationState.MANUAL_NAV:
            # Следующий экран
            self._navigate_next()
            
        elif current.state == NavigationState.DETAIL_VIEW:
            # Прокрутка вниз
            self._scroll_down()
            
        elif current.state in [NavigationState.SETTINGS_MENU, NavigationState.SETTINGS_SUBMENU]:
            # Курсор вниз
            self._move_cursor_down()
            
        elif current.state == NavigationState.SETTING_EDIT:
            # Увеличить значение
            self._increase_value()
        
        logger.debug(f"RIGHT: state={current.state.value}")
    
    def handle_left_right_combo(self):
        """Обработка комбинации LEFT+RIGHT"""
        current = self.get_current_level()
        
        if current.state == NavigationState.MANUAL_NAV:
            # Возврат к авто-ротации
            self._start_auto_rotate()
            logger.info("Возврат к авто-ротации")
        
        elif current.state in [NavigationState.DETAIL_VIEW, NavigationState.SETTINGS_MENU]:
            # Быстрый выход в главное меню
            self._exit_to_main()
            logger.info("Выход в главное меню")
    
    def handle_all_combo(self):
        """Обработка комбинации LEFT+OK+RIGHT"""
        # Быстрый вход в настройки
        self._quick_settings()
        logger.info("Быстрый вход в настройки")
    
    # Внутренние методы навигации
    
    def _stop_auto_rotate(self):
        """Остановка автоматической ротации"""
        self.auto_rotate_enabled = False
        current = self.get_current_level()
        current.state = NavigationState.MANUAL_NAV
    
    def _start_auto_rotate(self):
        """Запуск автоматической ротации"""
        self.auto_rotate_enabled = True
        current = self.get_current_level()
        current.state = NavigationState.AUTO_ROTATE
    
    def _navigate_previous(self):
        """Переход к предыдущему экрану"""
        screens = self.config.get('screens', [])
        enabled_screens = [s for s in screens if s.get('enabled', False)]
        
        if not enabled_screens:
            return
        
        current = self.get_current_level()
        current_idx = next((i for i, s in enumerate(enabled_screens) if s['id'] == current.screen_id), 0)
        
        new_idx = (current_idx - 1) % len(enabled_screens)
        current.screen_id = enabled_screens[new_idx]['id']
        current.cursor_position = new_idx
        
        logger.info(f"Навигация: {current.screen_id} [{new_idx+1}/{len(enabled_screens)}]")
    
    def _navigate_next(self):
        """Переход к следующему экрану"""
        screens = self.config.get('screens', [])
        enabled_screens = [s for s in screens if s.get('enabled', False)]
        
        if not enabled_screens:
            return
        
        current = self.get_current_level()
        current_idx = next((i for i, s in enumerate(enabled_screens) if s['id'] == current.screen_id), 0)
        
        new_idx = (current_idx + 1) % len(enabled_screens)
        current.screen_id = enabled_screens[new_idx]['id']
        current.cursor_position = new_idx
        
        logger.info(f"Навигация: {current.screen_id} [{new_idx+1}/{len(enabled_screens)}]")
    
    def _enter_details(self):
        """Вход в детальный просмотр"""
        current = self.get_current_level()
        
        # Добавляем новый уровень в стек
        self.navigation_stack.append(
            NavigationLevel(
                level=1,
                state=NavigationState.DETAIL_VIEW,
                screen_id=f"{current.screen_id}_details",
                scroll_offset=0
            )
        )
        
        logger.info(f"Вход в детали: {current.screen_id}")
    
    def _exit_details(self):
        """Выход из детального просмотра"""
        if len(self.navigation_stack) > 1:
            self.navigation_stack.pop()
            logger.info("Выход из деталей")
    
    def _enter_settings(self):
        """Вход в меню настроек"""
        self.navigation_stack.append(
            NavigationLevel(
                level=1,
                state=NavigationState.SETTINGS_MENU,
                screen_id='settings_main',
                cursor_position=0
            )
        )
        
        logger.info("Вход в настройки")
    
    def _enter_menu_item(self):
        """Вход в выбранный пункт меню"""
        current = self.get_current_level()
        
        # Получаем текущий пункт меню
        menu_item = self._get_current_menu_item()
        
        if not menu_item:
            return
        
        if menu_item['type'] == 'submenu':
            # Вход в подменю
            self.navigation_stack.append(
                NavigationLevel(
                    level=current.level + 1,
                    state=NavigationState.SETTINGS_SUBMENU,
                    screen_id=menu_item['id'],
                    cursor_position=0
                )
            )
            logger.info(f"Вход в подменю: {menu_item['title']}")
            
        elif menu_item['type'] in ['slider', 'number', 'select']:
            # Вход в редактирование
            self.navigation_stack.append(
                NavigationLevel(
                    level=current.level + 1,
                    state=NavigationState.SETTING_EDIT,
                    screen_id=menu_item['id'],
                    data={'item': menu_item}
                )
            )
            logger.info(f"Редактирование: {menu_item['title']}")
            
        elif menu_item['type'] == 'toggle':
            # Переключение значения
            menu_item['value'] = not menu_item['value']
            logger.info(f"Toggle {menu_item['title']}: {menu_item['value']}")
            
        elif menu_item['type'] == 'action':
            # Выполнение действия
            self._execute_action(menu_item['id'])
    
    def _get_current_menu_item(self) -> Optional[Dict]:
        """Получение текущего пункта меню"""
        current = self.get_current_level()
        
        if current.state == NavigationState.SETTINGS_MENU:
            items = self.settings_menu['items']
        elif current.state == NavigationState.SETTINGS_SUBMENU:
            # Найти родительский пункт
            parent = self._find_menu_item_by_id(current.screen_id)
            if parent and 'items' in parent:
                items = parent['items']
            else:
                return None
        else:
            return None
        
        if 0 <= current.cursor_position < len(items):
            return items[current.cursor_position]
        
        return None
    
    def _find_menu_item_by_id(self, item_id: str, menu: Dict = None) -> Optional[Dict]:
        """Рекурсивный поиск пункта меню по ID"""
        if menu is None:
            menu = self.settings_menu
        
        if 'items' in menu:
            for item in menu['items']:
                if item['id'] == item_id:
                    return item
                if item.get('type') == 'submenu':
                    found = self._find_menu_item_by_id(item_id, item)
                    if found:
                        return found
        
        return None
    
    def _move_cursor_up(self):
        """Перемещение курсора вверх"""
        current = self.get_current_level()
        items = self._get_current_menu_items()
        
        if items:
            current.cursor_position = (current.cursor_position - 1) % len(items)
    
    def _move_cursor_down(self):
        """Перемещение курсора вниз"""
        current = self.get_current_level()
        items = self._get_current_menu_items()
        
        if items:
            current.cursor_position = (current.cursor_position + 1) % len(items)
    
    def _get_current_menu_items(self) -> List[Dict]:
        """Получение списка пунктов текущего меню"""
        current = self.get_current_level()
        
        if current.state == NavigationState.SETTINGS_MENU:
            return self.settings_menu['items']
        elif current.state == NavigationState.SETTINGS_SUBMENU:
            parent = self._find_menu_item_by_id(current.screen_id)
            return parent.get('items', []) if parent else []
        
        return []
    
    def _scroll_up(self):
        """Прокрутка содержимого вверх"""
        current = self.get_current_level()
        if current.scroll_offset > 0:
            current.scroll_offset -= 1
    
    def _scroll_down(self):
        """Прокрутка содержимого вниз"""
        current = self.get_current_level()
        current.scroll_offset += 1
    
    def _decrease_value(self):
        """Уменьшение редактируемого значения"""
        current = self.get_current_level()
        item = current.data.get('item')
        
        if not item:
            return
        
        if item['type'] == 'slider' or item['type'] == 'number':
            step = item.get('step', 1)
            min_val = item.get('min', 0)
            item['value'] = max(min_val, item['value'] - step)
            logger.debug(f"Значение: {item['value']}")
    
    def _increase_value(self):
        """Увеличение редактируемого значения"""
        current = self.get_current_level()
        item = current.data.get('item')
        
        if not item:
            return
        
        if item['type'] == 'slider' or item['type'] == 'number':
            step = item.get('step', 1)
            max_val = item.get('max', 100)
            item['value'] = min(max_val, item['value'] + step)
            logger.debug(f"Значение: {item['value']}")
    
    def _save_and_exit(self):
        """Сохранение изменений и выход"""
        current = self.get_current_level()
        item = current.data.get('item')
        
        if item:
            logger.info(f"Сохранение: {item['id']} = {item['value']}")
            # TODO: Сохранение в config
        
        if len(self.navigation_stack) > 1:
            self.navigation_stack.pop()
    
    def _exit_to_main(self):
        """Выход в главное меню"""
        self.navigation_stack = self.navigation_stack[:1]
        self.navigation_stack[0].state = NavigationState.MANUAL_NAV
    
    def _quick_settings(self):
        """Быстрый вход в настройки"""
        self._exit_to_main()
        self._enter_settings()
    
    def _execute_action(self, action_id: str):
        """
        Выполнение действия из меню
        
        Args:
            action_id: ID действия
        """
        logger.info(f"Выполнение действия: {action_id}")
        # TODO: Реализация действий (restart, factory_reset и т.д.)
    
    def get_display_data(self) -> Dict:
        """
        Получение данных для отображения
        
        Returns:
            Словарь с данными для рендеринга
        """
        current = self.get_current_level()
        
        return {
            'level': current.level,
            'state': current.state.value,
            'screen_id': current.screen_id,
            'cursor_position': current.cursor_position,
            'scroll_offset': current.scroll_offset,
            'auto_rotate_enabled': self.auto_rotate_enabled,
            'menu_items': self._get_current_menu_items() if current.state in [NavigationState.SETTINGS_MENU, NavigationState.SETTINGS_SUBMENU] else None
        }
    
    def is_auto_rotate_active(self) -> bool:
        """Проверка активности авто-ротации"""
        return self.auto_rotate_enabled and self.get_current_level().state == NavigationState.AUTO_ROTATE
