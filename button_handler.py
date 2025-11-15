#!/usr/bin/env python3
"""
Модуль обработки нажатий трёх кнопок через GPIO
Поддержка навигации: LEFT, OK, RIGHT
"""

import logging
import time
from threading import Event
from typing import Callable, Optional, Dict
from enum import Enum

try:
    import gpiod
    GPIO_AVAILABLE = True
except ImportError:
    GPIO_AVAILABLE = False
    logging.warning("gpiod не установлен, функции кнопок недоступны")

logger = logging.getLogger(__name__)


class ButtonType(Enum):
    """Типы кнопок"""
    LEFT = "left"
    OK = "ok"
    RIGHT = "right"


class ButtonHandler:
    """Обработчик трёх кнопок навигации"""
    
    # Таймауты (в секундах)
    DEBOUNCE_TIME = 0.05        # Антидребезг
    LONG_PRESS_DURATION = 2.0   # Длинное нажатие
    COMBO_TIMEOUT = 0.5         # Время для комбинации кнопок
    
    def __init__(
        self,
        config: Dict,
        on_left_click: Optional[Callable] = None,
        on_ok_click: Optional[Callable] = None,
        on_right_click: Optional[Callable] = None,
        on_left_long: Optional[Callable] = None,
        on_ok_long: Optional[Callable] = None,
        on_right_long: Optional[Callable] = None,
        on_left_right_combo: Optional[Callable] = None,
        on_all_combo: Optional[Callable] = None,
    ):
        """
        Инициализация обработчика кнопок
        
        Args:
            config: конфигурация кнопок из config.yaml
            on_left_click: callback для LEFT
            on_ok_click: callback для OK
            on_right_click: callback для RIGHT
            on_left_long: callback для длинного LEFT
            on_ok_long: callback для длинного OK
            on_right_long: callback для длинного RIGHT
            on_left_right_combo: callback для LEFT+RIGHT
            on_all_combo: callback для LEFT+OK+RIGHT
        """
        self.config = config.get('buttons', {})
        
        # Callbacks
        self.callbacks = {
            'left_click': on_left_click,
            'ok_click': on_ok_click,
            'right_click': on_right_click,
            'left_long': on_left_long,
            'ok_long': on_ok_long,
            'right_long': on_right_long,
            'left_right_combo': on_left_right_combo,
            'all_combo': on_all_combo,
        }
        
        # GPIO объекты
        self.chip = None
        self.lines = {}
        self.running = Event()
        
        # Состояние кнопок
        self.button_states = {
            ButtonType.LEFT: False,
            ButtonType.OK: False,
            ButtonType.RIGHT: False,
        }
        
        # Времена нажатий
        self.press_times = {
            ButtonType.LEFT: 0.0,
            ButtonType.OK: 0.0,
            ButtonType.RIGHT: 0.0,
        }
        
        if GPIO_AVAILABLE:
            self._init_gpio()
        else:
            logger.warning("GPIO недоступен, кнопки не будут работать")
    
    def _init_gpio(self):
        """Инициализация GPIO для всех кнопок"""
        try:
            left_config = self.config.get('left', {})
            ok_config = self.config.get('ok', {})
            right_config = self.config.get('right', {})
            
            # Открываем GPIO chip
            gpiochip = left_config.get('gpiochip', 'gpiochip0')
            self.chip = gpiod.Chip(gpiochip)
            
            # Инициализация LEFT
            if 'line' in left_config:
                line_left = self.chip.get_line(left_config['line'])
                line_left.request(
                    consumer="button_left",
                    type=gpiod.LINE_REQ_DIR_IN,
                    flags=gpiod.LINE_REQ_FLAG_BIAS_PULL_UP
                )
                self.lines[ButtonType.LEFT] = line_left
                logger.info(f"LEFT button: GPIO {left_config['line']}")
            
            # Инициализация OK
            if 'line' in ok_config:
                line_ok = self.chip.get_line(ok_config['line'])
                line_ok.request(
                    consumer="button_ok",
                    type=gpiod.LINE_REQ_DIR_IN,
                    flags=gpiod.LINE_REQ_FLAG_BIAS_PULL_UP
                )
                self.lines[ButtonType.OK] = line_ok
                logger.info(f"OK button: GPIO {ok_config['line']}")
            
            # Инициализация RIGHT
            if 'line' in right_config:
                line_right = self.chip.get_line(right_config['line'])
                line_right.request(
                    consumer="button_right",
                    type=gpiod.LINE_REQ_DIR_IN,
                    flags=gpiod.LINE_REQ_FLAG_BIAS_PULL_UP
                )
                self.lines[ButtonType.RIGHT] = line_right
                logger.info(f"RIGHT button: GPIO {right_config['line']}")
            
            logger.info("Все кнопки инициализированы")
            
        except Exception as e:
            logger.error(f"Ошибка инициализации GPIO: {e}")
            self.chip = None
            self.lines = {}
    
    def _read_button(self, button_type: ButtonType) -> bool:
        """
        Чтение состояния кнопки
        
        Args:
            button_type: тип кнопки
            
        Returns:
            True если кнопка нажата
        """
        if button_type not in self.lines:
            return False
        
        try:
            # Кнопка подключена к земле, поэтому 0 = нажата
            value = self.lines[button_type].get_value()
            return value == 0
        except Exception as e:
            logger.error(f"Ошибка чтения {button_type.value}: {e}")
            return False
    
    def _read_all_buttons(self) -> Dict[ButtonType, bool]:
        """
        Чтение состояния всех кнопок
        
        Returns:
            Словарь состояний кнопок
        """
        return {
            button_type: self._read_button(button_type)
            for button_type in ButtonType
        }
    
    def _check_combo(self, states: Dict[ButtonType, bool]) -> Optional[str]:
        """
        Проверка комбинаций кнопок
        
        Args:
            states: текущие состояния кнопок
            
        Returns:
            Название комбинации или None
        """
        # LEFT + RIGHT + OK
        if states[ButtonType.LEFT] and states[ButtonType.RIGHT] and states[ButtonType.OK]:
            return 'all_combo'
        
        # LEFT + RIGHT
        if states[ButtonType.LEFT] and states[ButtonType.RIGHT]:
            return 'left_right_combo'
        
        return None
    
    def _handle_button_press(self, button_type: ButtonType):
        """
        Обработка нажатия кнопки
        
        Args:
            button_type: тип нажатой кнопки
        """
        current_time = time.time()
        
        # Антидребезг
        if current_time - self.press_times[button_type] < self.DEBOUNCE_TIME:
            return
        
        self.press_times[button_type] = current_time
        
        # Ожидание отпускания или длинного нажатия
        hold_start = time.time()
        is_long = False
        
        while self._read_button(button_type):
            hold_duration = time.time() - hold_start
            
            if hold_duration >= self.LONG_PRESS_DURATION and not is_long:
                # Длинное нажатие
                is_long = True
                logger.info(f"Длинное нажатие: {button_type.value}")
                
                callback_name = f"{button_type.value}_long"
                cb = self.callbacks.get(callback_name)
                if callable(cb):
                    try:
                        cb()
                    except Exception as e:
                        logger.error(f"Ошибка в callback {callback_name}: {e}")
                else:
                    logger.debug(f"Нет вызываемого callback для {callback_name}")
                break
        # Короткое нажатие
        if not is_long:
            logger.info(f"Короткое нажатие: {button_type.value}")
            
            callback_name = f"{button_type.value}_click"
            cb = self.callbacks.get(callback_name)
            if callable(cb):
                try:
                    cb()
                except Exception as e:
                    logger.error(f"Ошибка в callback {callback_name}: {e}")
            else:
                logger.debug(f"Нет вызываемого callback для {callback_name}")
    
    def _handle_combo(self, combo_name: str):
        #  Обработка комбинации кнопок
        cb = self.callbacks.get(combo_name)
        if callable(cb):
            try:
                cb()
            except Exception as e:
                logger.error(f"Ошибка в callback {combo_name}: {e}")
        else:
            logger.debug(f"Нет вызываемого callback для {combo_name}")
        
        # Ожидание отпускания всех кнопок
        while any(self._read_all_buttons().values()):
            time.sleep(0.01)
    
    def start(self):
        """Запуск обработчика кнопок"""
        if not self.lines:
            logger.warning("GPIO не инициализирован, обработчик кнопок не запущен")
            return
        
        logger.info("Запуск обработчика трёх кнопок")
        self.running.set()
        
        last_states = {button_type: False for button_type in ButtonType}
        
        while self.running.is_set():
            try:
                current_states = self._read_all_buttons()
                
                # Проверка комбинаций (приоритет)
                combo = self._check_combo(current_states)
                if combo:
                    # Проверяем, что это новое нажатие
                    if not any(last_states.values()):
                        self._handle_combo(combo)
                        last_states = current_states
                        continue
                
                # Обработка отдельных кнопок
                for button_type in ButtonType:
                    # Обнаружение нажатия (переход False -> True)
                    if current_states[button_type] and not last_states[button_type]:
                        self._handle_button_press(button_type)
                
                last_states = current_states
                time.sleep(0.01)  # Опрос 100 раз в секунду
                
            except Exception as e:
                logger.error(f"Ошибка в цикле обработки кнопок: {e}")
                time.sleep(1)
    
    def stop(self):
        """Остановка обработчика кнопок"""
        logger.info("Остановка обработчика кнопок")
        self.running.clear()
        
        for line in self.lines.values():
            try:
                line.release()
            except:
                pass
        
        if self.chip:
            try:
                self.chip.close()
            except:
                pass
    
    def test_buttons(self):
        """Тестирование всех кнопок"""
        if not self.lines:
            logger.error("GPIO не инициализирован")
            return False
        
        logger.info("Тестирование кнопок...")
        logger.info("Нажмите каждую кнопку для проверки")
        
        try:
            for i in range(30):  # 3 секунды
                states = self._read_all_buttons()
                
                status = []
                for button_type in ButtonType:
                    if button_type in states:
                        state = "PRESSED" if states[button_type] else "released"
                        status.append(f"{button_type.value}: {state}")
                
                logger.info(" | ".join(status))
                time.sleep(0.1)
            
            return True
            
        except Exception as e:
            logger.error(f"Ошибка тестирования кнопок: {e}")
            return False
    
    def __del__(self):
        """Деструктор"""
        self.stop()


# Mock версия для тестирования без GPIO
class ButtonHandlerMock(ButtonHandler):
    """Заглушка обработчика кнопок"""
    
    def __init__(self, *args, **kwargs):
        logger.warning("Используется mock версия ButtonHandler")
    
    def start(self):
        logger.info("Mock ButtonHandler: start()")
    
    def stop(self):
        logger.info("Mock ButtonHandler: stop()")
    
    def test_buttons(self) -> bool:
        logger.info("Mock ButtonHandler: test_buttons()")
        return False


# Выбор реализации
if not GPIO_AVAILABLE:
    ButtonHandler = ButtonHandlerMock
