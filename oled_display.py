#!/usr/bin/env python3
"""
Модуль управления OLED дисплеем SSD1306
Отображение информации на дисплее 128x32
"""

import logging
import time
from typing import List, Optional
from luma.core.interface.serial import i2c
from luma.core.render import canvas
from luma.oled.device import ssd1306
from PIL import ImageFont

logger = logging.getLogger(__name__)


class OLEDDisplay:
    """Класс для управления OLED дисплеем"""
    
    # Размеры дисплея
    WIDTH = 128
    HEIGHT = 32
    
    def __init__(self, bus: int = 0, address: int = 0x3C):
        """
        Инициализация OLED дисплея
        
        Args:
            bus: номер I2C шины
            address: I2C адрес устройства
        """
        self.bus = bus
        self.address = address
        self.device = None
        self.font_small = None
        self.font_normal = None
        
        self._init_device()
        self._load_fonts()
    
    def _init_device(self):
        """Инициализация устройства"""
        try:
            serial = i2c(port=self.bus, address=self.address)
            self.device = ssd1306(serial, width=self.WIDTH, height=self.HEIGHT)
            logger.info(f"OLED дисплей инициализирован (I2C bus={self.bus}, addr=0x{self.address:02X})")
        except Exception as e:
            logger.error(f"Ошибка инициализации OLED: {e}")
            self.device = None
    
    def _load_fonts(self):
        """Загрузка шрифтов"""
        try:
            # Попытка загрузить системные шрифты
            try:
                self.font_small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 8)
                self.font_normal = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 10)
            except:
                # Fallback на стандартный шрифт
                self.font_small = ImageFont.load_default()
                self.font_normal = ImageFont.load_default()
                logger.warning("Использование стандартного шрифта")
        except Exception as e:
            logger.error(f"Ошибка загрузки шрифтов: {e}")
            self.font_small = None
            self.font_normal = None
    
    def restart(self):
        """Перезапуск OLED дисплея"""
        logger.info("Перезапуск OLED дисплея")
        try:
            if self.device:
                self.device.cleanup()
            time.sleep(0.5)
            self._init_device()
            self.show_text("OLED", "перезапущен")
        except Exception as e:
            logger.error(f"Ошибка перезапуска OLED: {e}")
    
    def set_contrast(self, value: int):
        """
        Установка контрастности дисплея
        
        Args:
            value: значение контрастности (0-100)
        """
        try:
            if not self.device:
                return
            
            # Преобразование 0-100 в 0-255
            contrast_value = int((value / 100) * 255)
            contrast_value = max(0, min(255, contrast_value))
            
            self.device.contrast(contrast_value)
            logger.info(f"Контрастность установлена: {value}%")
        except Exception as e:
            logger.error(f"Ошибка установки контрастности: {e}")
    
    def set_invert(self, enabled: bool):
        """
        Инверсия цветов дисплея
        
        Args:
            enabled: True для инверсии
        """
        try:
            if not self.device:
                return
            
            if hasattr(self.device, 'command'):
                # 0xA6 - normal, 0xA7 - inverted
                command = 0xA7 if enabled else 0xA6
                self.device.command(command)
                logger.info(f"Инверсия: {'включена' if enabled else 'выключена'}")
        except Exception as e:
            logger.error(f"Ошибка инверсии: {e}")
    
    def clear(self):
        """Очистка дисплея"""
        try:
            if self.device:
                self.device.clear()
        except Exception as e:
            logger.error(f"Ошибка очистки дисплея: {e}")
    
    def show_text(self, line1: str, line2: str = "", line3: str = ""):
        """
        Отображение текста на дисплее (простой режим)
        
        Args:
            line1: первая строка
            line2: вторая строка
            line3: третья строка
        """
        try:
            if not self.device:
                return
            
            with canvas(self.device) as draw:
                if line1:
                    draw.text((2, 0), line1, fill="white", font=self.font_normal)
                if line2:
                    draw.text((2, 11), line2, fill="white", font=self.font_small)
                if line3:
                    draw.text((2, 21), line3, fill="white", font=self.font_small)
                    
        except Exception as e:
            logger.error(f"Ошибка отображения текста: {e}")
    
    def show_screen(self, title: str, lines: List[str]):
        """
        Отображение экрана с заголовком и линиями данных
        
        Args:
            title: заголовок экрана
            lines: список строк для отображения
        """
        try:
            if not self.device:
                return
            
            with canvas(self.device) as draw:
                # Заголовок
                draw.text((2, 0), title, fill="white", font=self.font_normal)
                
                # Линия под заголовком
                draw.line((0, 11, self.WIDTH, 11), fill="white")
                
                # Строки данных (максимум 2 строки для дисплея 32px)
                y = 14
                for i, line in enumerate(lines[:2]):
                    if line:
                        draw.text((2, y), line, fill="white", font=self.font_small)
                        y += 10
                        
        except Exception as e:
            logger.error(f"Ошибка отображения экрана: {e}")
            # Попытка переподключения
            if "I/O error" in str(e) or "Remote I/O error" in str(e):
                logger.warning("Потеря связи с OLED, попытка переподключения")
                time.sleep(2)
                self.restart()
    
    def show_progress_bar(self, title: str, percent: float, label: str = ""):
        """
        Отображение прогресс-бара
        
        Args:
            title: заголовок
            percent: процент заполнения (0-100)
            label: дополнительная метка
        """
        try:
            if not self.device:
                return
            
            with canvas(self.device) as draw:
                # Заголовок
                draw.text((2, 0), title, fill="white", font=self.font_normal)
                
                # Прогресс-бар
                bar_width = self.WIDTH - 4
                bar_height = 10
                bar_x = 2
                bar_y = 13
                
                # Рамка
                draw.rectangle(
                    (bar_x, bar_y, bar_x + bar_width, bar_y + bar_height),
                    outline="white"
                )
                
                # Заполнение
                fill_width = int((bar_width - 2) * (percent / 100.0))
                if fill_width > 0:
                    draw.rectangle(
                        (bar_x + 1, bar_y + 1, bar_x + 1 + fill_width, bar_y + bar_height - 1),
                        fill="white"
                    )
                
                # Метка
                if label:
                    draw.text((2, 25), label, fill="white", font=self.font_small)
                    
        except Exception as e:
            logger.error(f"Ошибка отображения прогресс-бара: {e}")
    
    def show_graph(self, title: str, values: List[float], max_value: Optional[float] = None):
        """
        Отображение графика
        
        Args:
            title: заголовок
            values: список значений
            max_value: максимальное значение (если None, вычисляется автоматически)
        """
        try:
            if not self.device or not values:
                return
            
            with canvas(self.device) as draw:
                # Заголовок
                draw.text((2, 0), title, fill="white", font=self.font_small)
                
                # График
                graph_height = 20
                graph_y = 11
                graph_width = self.WIDTH - 4
                
                if max_value is None:
                    max_value = max(values) if values else 1
                
                if max_value == 0:
                    max_value = 1
                
                # Количество точек для отображения
                num_points = min(len(values), graph_width)
                step = graph_width / num_points
                
                # Отрисовка линий
                for i in range(num_points - 1):
                    x1 = int(2 + i * step)
                    y1 = int(graph_y + graph_height - (values[i] / max_value * graph_height))
                    x2 = int(2 + (i + 1) * step)
                    y2 = int(graph_y + graph_height - (values[i + 1] / max_value * graph_height))
                    
                    draw.line((x1, y1, x2, y2), fill="white")
                    
        except Exception as e:
            logger.error(f"Ошибка отображения графика: {e}")
    
    def is_connected(self) -> bool:
        """
        Проверка подключения к дисплею
        
        Returns:
            True если дисплей подключен
        """
        return self.device is not None
    
    def __del__(self):
        """Деструктор"""
        try:
            if self.device:
                self.device.cleanup()
        except:
            pass
