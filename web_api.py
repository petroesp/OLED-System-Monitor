#!/usr/bin/env python3
"""
Модуль Web API для управления системой
Flask REST API для мониторинга и контроля
"""

import logging
from flask import Flask, jsonify, request
from typing import Dict, Any, Callable, Optional
from system_monitor import SystemMonitor
from screen_manager import ScreenManager
from config_manager import ConfigManager

logger = logging.getLogger(__name__)


class WebAPI:
    """Web API сервер"""
    
    def __init__(
        self,
        port: int,
        system_monitor: SystemMonitor,
        screen_manager: ScreenManager,
        config_manager: ConfigManager,
        on_reload: 'Optional[Callable[[], Any]]' = None
    ):
        """
        Инициализация Web API
        
        Args:
            port: порт для запуска сервера
            system_monitor: объект системного монитора
            screen_manager: объект менеджера экранов
            config_manager: объект менеджера конфигурации
            on_reload: callback для перезагрузки конфигурации
        """
        self.port = port
        self.system_monitor = system_monitor
        self.screen_manager = screen_manager
        self.config_manager = config_manager
        self.on_reload = on_reload
        
        # Создание Flask приложения
        self.app = Flask(__name__)
        self.app.logger.setLevel(logging.WARNING)
        
        # Отключение логов werkzeug
        log = logging.getLogger('werkzeug')
        log.setLevel(logging.ERROR)
        
        self._setup_routes()
    
    def _setup_routes(self):
        """Настройка маршрутов API"""
        
        @self.app.route('/', methods=['GET'])
        def index():
            """Главная страница"""
            return jsonify({
                'service': 'OLED System Monitor API',
                'version': '1.0',
                'endpoints': [
                    '/status - системный статус',
                    '/screens - управление экранами',
                    '/config - конфигурация',
                    '/health - проверка здоровья'
                ]
            })
        
        @self.app.route('/status', methods=['GET'])
        def status():
            """Получение системного статуса"""
            try:
                stats = self.system_monitor.get_all_stats()
                return jsonify({
                    'success': True,
                    'data': stats
                })
            except Exception as e:
                logger.error(f"Ошибка получения статуса: {e}")
                return jsonify({
                    'success': False,
                    'error': str(e)
                }), 500
        
        @self.app.route('/screens', methods=['GET'])
        def get_screens():
            """Получение списка экранов"""
            try:
                screens = self.config_manager['screens']
                current_idx = self.screen_manager.current_screen_idx
                auto_rotate = self.screen_manager.auto_rotate
                
                return jsonify({
                    'success': True,
                    'data': {
                        'screens': screens,
                        'current_index': current_idx,
                        'auto_rotate': auto_rotate
                    }
                })
            except Exception as e:
                logger.error(f"Ошибка получения экранов: {e}")
                return jsonify({
                    'success': False,
                    'error': str(e)
                }), 500
        
        @self.app.route('/screens', methods=['POST'])
        def update_screens():
            """Обновление списка экранов"""
            try:
                data = request.get_json()
                
                if not data or 'screens' not in data:
                    return jsonify({
                        'success': False,
                        'error': 'Требуется поле screens'
                    }), 400
                
                screens = data['screens']
                
                if not isinstance(screens, list):
                    return jsonify({
                        'success': False,
                        'error': 'screens должен быть списком'
                    }), 400
                
                # Обновление конфигурации
                if self.config_manager.update_screens(screens):
                    # Перезагрузка конфигурации
                    if self.on_reload:
                        self.on_reload()
                    
                    return jsonify({
                        'success': True,
                        'message': 'Экраны обновлены'
                    })
                else:
                    return jsonify({
                        'success': False,
                        'error': 'Ошибка сохранения'
                    }), 500
                    
            except Exception as e:
                logger.error(f"Ошибка обновления экранов: {e}")
                return jsonify({
                    'success': False,
                    'error': str(e)
                }), 500
        
        @self.app.route('/screens/next', methods=['POST'])
        def next_screen():
            """Переключение на следующий экран"""
            try:
                self.screen_manager.next_screen()
                return jsonify({
                    'success': True,
                    'current_index': self.screen_manager.current_screen_idx
                })
            except Exception as e:
                logger.error(f"Ошибка переключения экрана: {e}")
                return jsonify({
                    'success': False,
                    'error': str(e)
                }), 500
        
        @self.app.route('/screens/previous', methods=['POST'])
        def previous_screen():
            """Переключение на предыдущий экран"""
            try:
                self.screen_manager.previous_screen()
                return jsonify({
                    'success': True,
                    'current_index': self.screen_manager.current_screen_idx
                })
            except Exception as e:
                logger.error(f"Ошибка переключения экрана: {e}")
                return jsonify({
                    'success': False,
                    'error': str(e)
                }), 500
        
        @self.app.route('/screens/set/<int:index>', methods=['POST'])
        def set_screen(index: int):
            """Установка конкретного экрана"""
            try:
                enabled = self.screen_manager.get_enabled_screens()
                
                if index < 0 or index >= len(enabled):
                    return jsonify({
                        'success': False,
                        'error': f'Индекс должен быть от 0 до {len(enabled)-1}'
                    }), 400
                
                self.screen_manager.set_screen(index)
                return jsonify({
                    'success': True,
                    'current_index': index
                })
                
            except Exception as e:
                logger.error(f"Ошибка установки экрана: {e}")
                return jsonify({
                    'success': False,
                    'error': str(e)
                }), 500
        
        @self.app.route('/auto-rotate', methods=['POST'])
        def toggle_auto_rotate():
            """Переключение автоматической ротации"""
            try:
                new_state = self.screen_manager.toggle_auto_rotate()
                return jsonify({
                    'success': True,
                    'auto_rotate': new_state
                })
            except Exception as e:
                logger.error(f"Ошибка переключения авто-ротации: {e}")
                return jsonify({
                    'success': False,
                    'error': str(e)
                }), 500
        
        @self.app.route('/config', methods=['GET'])
        def get_config():
            """Получение текущей конфигурации"""
            try:
                return jsonify({
                    'success': True,
                    'data': self.config_manager.config
                })
            except Exception as e:
                logger.error(f"Ошибка получения конфигурации: {e}")
                return jsonify({
                    'success': False,
                    'error': str(e)
                }), 500
        
        @self.app.route('/config/rotate-seconds', methods=['POST'])
        def update_rotate_seconds():
            """Обновление интервала переключения"""
            try:
                data = request.get_json()
                
                if not data or 'seconds' not in data:
                    return jsonify({
                        'success': False,
                        'error': 'Требуется поле seconds'
                    }), 400
                
                seconds = data['seconds']
                
                if not isinstance(seconds, (int, float)) or seconds < 1:
                    return jsonify({
                        'success': False,
                        'error': 'seconds должен быть числом >= 1'
                    }), 400
                
                if self.config_manager.update_rotate_seconds(int(seconds)):
                    if self.on_reload:
                        self.on_reload()
                    
                    return jsonify({
                        'success': True,
                        'message': f'Интервал установлен: {seconds} сек'
                    })
                else:
                    return jsonify({
                        'success': False,
                        'error': 'Ошибка сохранения'
                    }), 500
                    
            except Exception as e:
                logger.error(f"Ошибка обновления интервала: {e}")
                return jsonify({
                    'success': False,
                    'error': str(e)
                }), 500
        
        @self.app.route('/reload', methods=['POST'])
        def reload_config():
            """Перезагрузка конфигурации"""
            try:
                if self.on_reload and self.on_reload():
                    return jsonify({
                        'success': True,
                        'message': 'Конфигурация перезагружена'
                    })
                else:
                    return jsonify({
                        'success': False,
                        'error': 'Ошибка перезагрузки'
                    }), 500
                    
            except Exception as e:
                logger.error(f"Ошибка перезагрузки конфигурации: {e}")
                return jsonify({
                    'success': False,
                    'error': str(e)
                }), 500
        
        @self.app.route('/health', methods=['GET'])
        def health():
            """Проверка здоровья сервиса"""
            return jsonify({
                'status': 'healthy',
                'service': 'oled-monitor'
            })
        
        # Обработчик ошибок 404
        @self.app.errorhandler(404)
        def not_found(error):
            return jsonify({
                'success': False,
                'error': 'Endpoint не найден'
            }), 404
        
        # Обработчик ошибок 500
        @self.app.errorhandler(500)
        def internal_error(error):
            return jsonify({
                'success': False,
                'error': 'Внутренняя ошибка сервера'
            }), 500
    
    def start(self):
        """Запуск Web API сервера"""
        try:
            logger.info(f"Запуск Web API на порту {self.port}")
            self.app.run(
                host='0.0.0.0',
                port=self.port,
                debug=False,
                use_reloader=False,
                threaded=True
            )
        except Exception as e:
            logger.error(f"Ошибка запуска Web API: {e}")
