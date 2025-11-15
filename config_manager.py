#!/usr/bin/env python3
"""
Модуль управления конфигурацией
Загрузка, сохранение и валидация конфигурации из YAML
"""

import yaml
import logging
from pathlib import Path
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)


class ConfigManager:
    """Менеджер конфигурации системы"""
    
    DEFAULT_CONFIG = {
        'rotate_seconds': 10,
        'auto_rotate': True,
        'i2c_bus': 0,
        'i2c_address': 0x3C,
        'button_gpiochip': 'gpiochip0',
        'button_line': 17,
        'web_api_port': 8080,
        'screens': [
            {'id': 'cpu', 'enabled': True},
            {'id': 'memory', 'enabled': True},
            {'id': 'disk', 'enabled': True},
            {'id': 'network', 'enabled': True},
            {'id': 'vpn', 'enabled': True},
            {'id': 'smart', 'enabled': False},
            {'id': 'uptime', 'enabled': True},
        ]
    }
    
    def __init__(self, config_path: str):
        """
        Инициализация менеджера конфигурации
        
        Args:
            config_path: путь к файлу конфигурации
        """
        self.config_path = Path(config_path)
        self.config: Dict[str, Any] = {}
    
    def load(self) -> Dict[str, Any]:
        """
        Загрузка конфигурации из файла
        
        Returns:
            Словарь с конфигурацией
        """
        try:
            if not self.config_path.exists():
                logger.warning(
                    f"Файл конфигурации {self.config_path} не найден, "
                    "используется конфигурация по умолчанию"
                )
                self.config = self.DEFAULT_CONFIG.copy()
                self._create_default_config()
                return self.config
            
            with open(self.config_path, 'r', encoding='utf-8') as f:
                loaded_config = yaml.safe_load(f)
            
            if not loaded_config:
                logger.warning("Файл конфигурации пуст, используется конфигурация по умолчанию")
                self.config = self.DEFAULT_CONFIG.copy()
                return self.config
            
            # Объединение с настройками по умолчанию
            self.config = self._merge_with_defaults(loaded_config)
            
            # Валидация
            self._validate()
            
            logger.info(f"Конфигурация загружена из {self.config_path}")
            return self.config
            
        except yaml.YAMLError as e:
            logger.error(f"Ошибка парсинга YAML: {e}")
            logger.warning("Используется конфигурация по умолчанию")
            self.config = self.DEFAULT_CONFIG.copy()
            return self.config
            
        except Exception as e:
            logger.error(f"Ошибка загрузки конфигурации: {e}")
            logger.warning("Используется конфигурация по умолчанию")
            self.config = self.DEFAULT_CONFIG.copy()
            return self.config
    
    def save(self, config: 'Optional[Dict[str, Any]]' = None) -> bool:
        """
        Сохранение конфигурации в файл
        
        Args:
            config: конфигурация для сохранения (если None, сохраняется текущая)
            
        Returns:
            True при успешном сохранении
        """
        try:
            if config is None:
                config = self.config
            
            # Создание директории если не существует
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(self.config_path, 'w', encoding='utf-8') as f:
                yaml.dump(config, f, default_flow_style=False, allow_unicode=True)
            
            logger.info(f"Конфигурация сохранена в {self.config_path}")
            return True
            
        except Exception as e:
            logger.error(f"Ошибка сохранения конфигурации: {e}")
            return False
    
    def _create_default_config(self):
        """Создание файла конфигурации по умолчанию"""
        try:
            self.save(self.DEFAULT_CONFIG)
            logger.info(f"Создан файл конфигурации по умолчанию: {self.config_path}")
        except Exception as e:
            logger.error(f"Не удалось создать файл конфигурации: {e}")
    
    def _merge_with_defaults(self, loaded: Dict[str, Any]) -> Dict[str, Any]:
        """
        Объединение загруженной конфигурации с настройками по умолчанию
        
        Args:
            loaded: загруженная конфигурация
            
        Returns:
            Объединенная конфигурация
        """
        config = self.DEFAULT_CONFIG.copy()
        
        # Обновление простых значений
        for key in ['rotate_seconds', 'auto_rotate', 'i2c_bus', 'i2c_address',
                    'button_gpiochip', 'button_line', 'web_api_port']:
            if key in loaded:
                config[key] = loaded[key]
        
        # Обработка списка экранов
        if 'screens' in loaded and isinstance(loaded['screens'], list):
            config['screens'] = loaded['screens']
        
        return config
    
    def _validate(self):
        """Валидация конфигурации"""
        errors = []
        
        # Проверка типов
        if not isinstance(self.config.get('rotate_seconds'), (int, float)):
            errors.append("rotate_seconds должен быть числом")
        
        if not isinstance(self.config.get('auto_rotate'), bool):
            errors.append("auto_rotate должен быть bool")
        
        if not isinstance(self.config.get('i2c_bus'), int):
            errors.append("i2c_bus должен быть целым числом")
        
        if not isinstance(self.config.get('i2c_address'), int):
            errors.append("i2c_address должен быть целым числом")
        
        if not isinstance(self.config.get('web_api_port'), int):
            errors.append("web_api_port должен быть целым числом")
        
        if not isinstance(self.config.get('screens'), list):
            errors.append("screens должен быть списком")
        
        # Проверка диапазонов
        if self.config.get('rotate_seconds', 0) < 1:
            errors.append("rotate_seconds должен быть >= 1")
        
        if not (1024 <= self.config.get('web_api_port', 0) <= 65535):
            errors.append("web_api_port должен быть в диапазоне 1024-65535")
        
        # Проверка структуры экранов
        for screen in self.config.get('screens', []):
            if not isinstance(screen, dict):
                errors.append("Каждый экран должен быть словарем")
                continue
            
            if 'id' not in screen:
                errors.append("Экран должен содержать 'id'")
            
            if 'enabled' not in screen:
                errors.append(f"Экран {screen.get('id')} должен содержать 'enabled'")
        
        if errors:
            error_msg = "Ошибки валидации конфигурации:\n" + "\n".join(f"  - {e}" for e in errors)
            logger.error(error_msg)
            raise ValueError(error_msg)
        
        logger.debug("Конфигурация прошла валидацию")
    
    def update_screens(self, screens: list) -> bool:
        """
        Обновление списка экранов
        
        Args:
            screens: новый список экранов
            
        Returns:
            True при успешном обновлении
        """
        try:
            self.config['screens'] = screens
            return self.save()
        except Exception as e:
            logger.error(f"Ошибка обновления экранов: {e}")
            return False
    
    def update_rotate_seconds(self, seconds: int) -> bool:
        """
        Обновление интервала переключения
        
        Args:
            seconds: новый интервал в секундах
            
        Returns:
            True при успешном обновлении
        """
        try:
            if seconds < 1:
                raise ValueError("Интервал должен быть >= 1")
            
            self.config['rotate_seconds'] = seconds
            return self.save()
        except Exception as e:
            logger.error(f"Ошибка обновления интервала: {e}")
            return False
    
    def update_display_setting(self, key: str, value) -> bool:
        """
        Обновление настройки дисплея
        
        Args:
            key: ключ настройки
            value: значение
            
        Returns:
            True при успешном обновлении
        """
        try:
            if 'display' not in self.config:
                self.config['display'] = {}
            
            self.config['display'][key] = value
            return self.save()
        except Exception as e:
            logger.error(f"Ошибка обновления настройки дисплея: {e}")
            return False
    
    def update_navigation_setting(self, key: str, value) -> bool:
        """
        Обновление настройки навигации
        
        Args:
            key: ключ настройки
            value: значение
            
        Returns:
            True при успешном обновлении
        """
        try:
            if 'navigation' not in self.config:
                self.config['navigation'] = {}
            
            self.config['navigation'][key] = value
            return self.save()
        except Exception as e:
            logger.error(f"Ошибка обновления настройки навигации: {e}")
            return False
    
    def update_setting(self, path: str, value) -> bool:
        """
        Обновление произвольной настройки по пути
        
        Args:
            path: путь к настройке (например, "display.contrast")
            value: новое значение
            
        Returns:
            True при успешном обновлении
        """
        try:
            keys = path.split('.')
            config = self.config
            
            # Навигация до предпоследнего ключа
            for key in keys[:-1]:
                if key not in config:
                    config[key] = {}
                config = config[key]
            
            # Установка значения
            config[keys[-1]] = value
            
            return self.save()
        except Exception as e:
            logger.error(f"Ошибка обновления настройки {path}: {e}")
            return False
    
    def get(self, key: str, default: Any = None) -> Any:
        """
        Получение значения из конфигурации
        
        Args:
            key: ключ параметра
            default: значение по умолчанию
            
        Returns:
            Значение параметра
        """
        return self.config.get(key, default)
    
    def __getitem__(self, key: str) -> Any:
        """Доступ к конфигурации через квадратные скобки"""
        return self.config[key]
    
    def __contains__(self, key: str) -> bool:
        """Проверка наличия ключа в конфигурации"""
        return key in self.config
