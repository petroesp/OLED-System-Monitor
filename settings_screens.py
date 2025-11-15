#!/usr/bin/env python3
"""
Модуль генерации экранов настроек для OLED 128x32
Оптимизировано для 21 символа в строке и 2 строки данных
"""

import logging
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)


class SettingsScreens:
    """Генератор экранов настроек для 128x32"""
    
    # Максимум символов в строке
    MAX_CHARS = 21
    
    def __init__(self):
        """Инициализация"""
        pass
    
    def render_settings_menu(self, items: List[Dict], cursor_pos: int) -> Dict:
        """
        Рендеринг главного меню настроек (2 строки)
        
        Args:
            items: список пунктов меню
            cursor_pos: позиция курсора
            
        Returns:
            Данные для отображения
        """
        # Показываем текущий и следующий пункт
        lines = []
        
        for i in range(2):
            idx = (cursor_pos + i) % len(items)
            item = items[idx]
            
            # Курсор только на первой строке
            cursor = ">" if i == 0 else " "
            
            # Заголовок (макс 16 символов)
            title = item['title'][:16]
            
            # Индикатор типа (3 символа)
            if item['type'] == 'submenu':
                indicator = " >"
            elif item['type'] == 'toggle':
                indicator = " ✓" if item.get('value') else "  "
            else:
                indicator = "  "
            
            line = f"{cursor}{title}{indicator}"
            lines.append(line[:self.MAX_CHARS])
        
        return {
            'title': '◀Settings    [OK]▶',
            'lines': lines
        }
    
    def render_submenu(self, title: str, items: List[Dict], cursor_pos: int) -> Dict:
        """
        Рендеринг подменю (2 строки)
        
        Args:
            title: заголовок подменю
            items: список пунктов
            cursor_pos: позиция курсора
            
        Returns:
            Данные для отображения
        """
        lines = []
        
        for i in range(2):
            idx = (cursor_pos + i) % len(items)
            item = items[idx]
            
            cursor = ">" if i == 0 else " "
            item_title = item['title'][:10]
            
            # Значение (компактно)
            if item['type'] == 'toggle':
                value_str = "ON" if item.get('value') else "OFF"
            elif item['type'] == 'slider':
                value_str = f"{item.get('value')}"
            elif item['type'] == 'number':
                value_str = str(item.get('value', ''))
            else:
                value_str = ""
            
            # Формат: ">Title: Value"
            line = f"{cursor}{item_title}:{value_str}"
            lines.append(line[:self.MAX_CHARS])
        
        # Заголовок с учётом длины title
        header = f"◀{title[:13]}[OK]▶"
        
        return {
            'title': header[:self.MAX_CHARS],
            'lines': lines
        }
    
    def render_slider_edit(self, item: Dict) -> Dict:
        """
        Рендеринг редактирования слайдера
        
        Args:
            item: параметр слайдера
            
        Returns:
            Данные для отображения
        """
        title = item['title'][:15]
        value = item['value']
        min_val = item.get('min', 0)
        max_val = item.get('max', 100)
        unit = item.get('unit', '')
        
        # Визуальный индикатор (10 символов)
        percent = (value - min_val) / (max_val - min_val) * 100
        bars = self._create_progress_bar(percent, 10)
        
        # Строка 1: Прогресс-бар и значение
        line1 = f"{bars} {value}{unit}"
        
        # Строка 2: Подсказки управления
        line2 = "[-]  [OK]  [+]"
        
        return {
            'title': f'◀{title}[OK]▶',
            'lines': [line1[:self.MAX_CHARS], line2[:self.MAX_CHARS]]
        }
    
    def render_toggle_edit(self, item: Dict) -> Dict:
        """
        Рендеринг редактирования переключателя
        
        Args:
            item: параметр переключателя
            
        Returns:
            Данные для отображения
        """
        title = item['title'][:15]
        value = item['value']
        
        # Визуальное представление (компактное)
        if value:
            line1 = "Status: [ON] off"
        else:
            line1 = "Status: on [OFF]"
        
        line2 = "<Toggle>   [OK]"
        
        return {
            'title': f'◀{title}[OK]▶',
            'lines': [line1[:self.MAX_CHARS], line2[:self.MAX_CHARS]]
        }
    
    def render_number_edit(self, item: Dict) -> Dict:
        """
        Рендеринг редактирования числа
        
        Args:
            item: параметр числа
            
        Returns:
            Данные для отображения
        """
        title = item['title'][:15]
        value = item['value']
        min_val = item.get('min', 0)
        max_val = item.get('max', 99999)
        
        line1 = f"Value: {value}"
        line2 = f"{min_val}-{max_val} [OK]"
        
        return {
            'title': f'◀{title}[OK]▶',
            'lines': [line1[:self.MAX_CHARS], line2[:self.MAX_CHARS]]
        }
    
    def render_select_edit(self, item: Dict) -> Dict:
        """
        Рендеринг выбора из списка
        
        Args:
            item: параметр выбора
            
        Returns:
            Данные для отображения
        """
        title = item['title'][:15]
        options = item.get('options', [])
        current = item.get('value', '')
        
        try:
            current_idx = options.index(current)
            
            # Показываем соседние опции
            prev_idx = (current_idx - 1) % len(options)
            next_idx = (current_idx + 1) % len(options)
            
            line1 = f"<{options[prev_idx][:7]} [{current[:7]}]"
            line2 = f"{options[next_idx][:7]}> [OK]"
        except (ValueError, IndexError):
            line1 = "Error"
            line2 = "Invalid [OK]"
        
        return {
            'title': f'◀{title}[OK]▶',
            'lines': [line1[:self.MAX_CHARS], line2[:self.MAX_CHARS]]
        }
    
    def render_action_confirm(self, item: Dict) -> Dict:
        """
        Рендеринг подтверждения действия
        
        Args:
            item: параметр действия
            
        Returns:
            Данные для отображения
        """
        title = item['title'][:15]
        
        if item['id'] == 'factory_reset':
            line1 = "⚠ Reset config?"
            line2 = "[L]=No  [R]=Yes"
        elif item['id'] == 'restart':
            line1 = "Restart service?"
            line2 = "[L]=No  [R]=Yes"
        else:
            line1 = "Execute?"
            line2 = "[L]=No  [R]=Yes"
        
        return {
            'title': f'◀{title}[OK]▶',
            'lines': [line1[:self.MAX_CHARS], line2[:self.MAX_CHARS]]
        }
    
    def render_info_screen(self, item: Dict) -> Dict:
        """
        Рендеринг информационного экрана
        
        Args:
            item: параметр информации
            
        Returns:
            Данные для отображения
        """
        title = item['title'][:15]
        content = item.get('content', [])
        
        # Показываем первые 2 строки
        lines = [
            content[0][:self.MAX_CHARS] if len(content) > 0 else '',
            content[1][:self.MAX_CHARS] if len(content) > 1 else ''
        ]
        
        return {
            'title': f'◀{title}[OK]▶',
            'lines': lines
        }
    
    def render_screen_toggle(self, screen_id: str, enabled: bool, order: int, total: int) -> Dict:
        """
        Рендеринг управления экраном
        
        Args:
            screen_id: ID экрана
            enabled: включен ли экран
            order: порядковый номер
            total: всего экранов
            
        Returns:
            Данные для отображения
        """
        checkbox = "[✓]" if enabled else "[ ]"
        
        line1 = f"{checkbox} {screen_id.upper()[:15]}"
        line2 = f"Order:{order}/{total} [OK]"
        
        return {
            'title': f'◀Screen [OK]▶',
            'lines': [line1[:self.MAX_CHARS], line2[:self.MAX_CHARS]]
        }
    
    def render_transition_select(self, current: str) -> Dict:
        """
        Рендеринг выбора типа анимации
        
        Args:
            current: текущий тип анимации
            
        Returns:
            Данные для отображения
        """
        transitions = ['none', 'fade', 'slide_left', 'slide_right']
        
        try:
            idx = transitions.index(current)
        except ValueError:
            idx = 1  # default fade
        
        prev_idx = (idx - 1) % len(transitions)
        next_idx = (idx + 1) % len(transitions)
        
        line1 = f"<{transitions[prev_idx][:8]}"
        line2 = f"[{current[:8]}] >"
        
        return {
            'title': '◀Transition [OK]▶',
            'lines': [line1[:self.MAX_CHARS], line2[:self.MAX_CHARS]]
        }
    
    def render_speed_select(self, current: str) -> Dict:
        """
        Рендеринг выбора скорости анимации
        
        Args:
            current: текущая скорость
            
        Returns:
            Данные для отображения
        """
        speeds = ['fast', 'medium', 'slow']
        
        try:
            idx = speeds.index(current)
        except ValueError:
            idx = 1  # default medium
        
        line1 = f"Speed: {current.upper()}"
        line2 = "[L]=< [OK] [R]=>"
        
        return {
            'title': '◀Speed [OK]▶',
            'lines': [line1[:self.MAX_CHARS], line2[:self.MAX_CHARS]]
        }
    
    def _create_progress_bar(self, percent: float, length: int = 10) -> str:
        """
        Создание визуального прогресс-бара
        
        Args:
            percent: процент заполнения (0-100)
            length: длина бара
            
        Returns:
            Строка с прогресс-баром
        """
        filled = int(length * (percent / 100))
        filled = max(0, min(length, filled))
        return '█' * filled + '░' * (length - filled)
    
    def render_test_pattern(self) -> Dict:
        """
        Рендеринг тестового паттерна
        
        Returns:
            Данные для отображения
        """
        line1 = "█" * 21
        line2 = "░" * 21
        
        return {
            'title': '◀Test Pattern [OK]▶',
            'lines': [line1, line2]
        }
    
    def render_loading(self, message: str = "Loading") -> Dict:
        """
        Рендеринг экрана загрузки
        
        Args:
            message: сообщение загрузки
            
        Returns:
            Данные для отображения
        """
        return {
            'title': message[:self.MAX_CHARS],
            'lines': ['Please wait...', '...']
        }
    
    def render_error(self, error_msg: str) -> Dict:
        """
        Рендеринг экрана ошибки
        
        Args:
            error_msg: сообщение об ошибке
            
        Returns:
            Данные для отображения
        """
        return {
            'title': '⚠ Error',
            'lines': [error_msg[:self.MAX_CHARS], '[OK] to continue']
        }
    
    def render_success(self, message: str) -> Dict:
        """
        Рендеринг экрана успеха
        
        Args:
            message: сообщение об успехе
            
        Returns:
            Данные для отображения
        """
        return {
            'title': '✓ Success',
            'lines': [message[:self.MAX_CHARS], '[OK] to continue']
        }
    
    def render_confirmation_pending(self, action: str) -> Dict:
        """
        Рендеринг ожидания подтверждения
        
        Args:
            action: название действия
            
        Returns:
            Данные для отображения
        """
        return {
            'title': f'◀{action[:13]}▶',
            'lines': ['Executing...', 'Please wait']
        }
