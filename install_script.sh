#!/bin/bash
###############################################################################
# OLED System Monitor - Скрипт автоматической установки
# Для Orange Pi Zero 3 / Debian 12
###############################################################################

set -e  # Остановка при ошибке

# Цвета для вывода
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Функции вывода
info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

success() {
    echo -e "${GREEN}[OK]${NC} $1"
}

warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Проверка прав root
if [ "$EUID" -ne 0 ]; then 
    error "Запустите скрипт с правами root: sudo ./install.sh"
    exit 1
fi

# Конфигурация
INSTALL_DIR="/opt/oled_monitor"
CONFIG_DIR="/etc/oled_monitor"
SERVICE_FILE="/etc/systemd/system/oled_monitor.service"

info "==================================================================="
info "   OLED System Monitor - Установка"
info "==================================================================="
echo

# 1. Установка системных пакетов
info "Шаг 1/7: Установка системных пакетов..."
apt-get update
apt-get install -y \
    python3 \
    python3-pip \
    python3-dev \
    i2c-tools \
    smartmontools \
    libgpiod2 \
    git \
    curl

success "Системные пакеты установлены"
echo

# 2. Установка Python пакетов
info "Шаг 2/7: Установка Python зависимостей..."
pip3 install --upgrade pip
pip3 install \
    psutil \
    luma.oled \
    pyyaml \
    flask \
    gpiod \
    pillow

success "Python пакеты установлены"
echo

# 3. Включение I2C
info "Шаг 3/7: Настройка I2C..."

# Для Orange Pi / Armbian
if [ -f /boot/armbianEnv.txt ]; then
    if ! grep -q "overlays=i2c0" /boot/armbianEnv.txt; then
        echo "overlays=i2c0" >> /boot/armbianEnv.txt
        warning "I2C overlay добавлен в /boot/armbianEnv.txt"
    fi
fi

# Загрузка модуля i2c-dev
if ! lsmod | grep -q "i2c_dev"; then
    modprobe i2c-dev
    echo "i2c-dev" >> /etc/modules
fi

success "I2C настроен"
echo

# 4. Создание директорий
info "Шаг 4/7: Создание директорий..."
mkdir -p "$INSTALL_DIR"
mkdir -p "$CONFIG_DIR"

success "Директории созданы"
echo

# 5. Копирование файлов
info "Шаг 5/7: Копирование файлов программы..."

# Здесь предполагается, что скрипт запущен из директории с исходниками
# Скопируйте все .py файлы в INSTALL_DIR

if [ ! -f "monitor.py" ]; then
    error "Файл monitor.py не найден в текущей директории"
    error "Запустите скрипт из директории с исходниками"
    exit 1
fi

cp monitor.py "$INSTALL_DIR/"
cp config_manager.py "$INSTALL_DIR/"
cp system_monitor.py "$INSTALL_DIR/"
cp oled_display.py "$INSTALL_DIR/"
cp screen_manager.py "$INSTALL_DIR/"
cp button_handler.py "$INSTALL_DIR/"
cp web_api.py "$INSTALL_DIR/"

chmod +x "$INSTALL_DIR/monitor.py"

success "Файлы программы скопированы"
echo

# 6. Создание конфигурации
info "Шаг 6/7: Создание файла конфигурации..."

cat > "$CONFIG_DIR/config.yaml" << 'EOF'
# OLED System Monitor - Конфигурация
rotate_seconds: 10
auto_rotate: true

# I2C настройки
i2c_bus: 0
i2c_address: 0x3C

# GPIO кнопка
button_gpiochip: "gpiochip0"
button_line: 17

# Web API
web_api_port: 8080

# Экраны
screens:
  - id: cpu
    enabled: true
  - id: memory
    enabled: true
  - id: disk
    enabled: true
  - id: network
    enabled: true
  - id: vpn
    enabled: false
  - id: smart
    enabled: false
  - id: uptime
    enabled: true
  - id: temperature
    enabled: false
EOF

success "Конфигурация создана: $CONFIG_DIR/config.yaml"
echo

# 7. Создание systemd service
info "Шаг 7/7: Создание systemd службы..."

cat > "$SERVICE_FILE" << EOF
[Unit]
Description=OLED System Monitor
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=$INSTALL_DIR
ExecStart=/usr/bin/python3 $INSTALL_DIR/monitor.py --config $CONFIG_DIR/config.yaml
Restart=on-failure
RestartSec=5
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
success "Systemd служба создана"
echo

# Тестирование I2C
info "==================================================================="
info "   Тестирование подключений"
info "==================================================================="
echo

info "Поиск I2C устройств..."
if command -v i2cdetect &> /dev/null; then
    echo
    i2cdetect -y 0 || warning "Не удалось просканировать I2C шину"
    echo
    
    if i2cdetect -y 0 | grep -q "3c"; then
        success "OLED дисплей обнаружен по адресу 0x3C"
    else
        warning "OLED дисплей не обнаружен"
        warning "Проверьте подключение: VCC->3.3V, GND->GND, SDA->SDA, SCL->SCL"
    fi
else
    warning "i2cdetect не найден"
fi
echo

# Завершение
info "==================================================================="
info "   Установка завершена!"
info "==================================================================="
echo

success "Программа установлена в: $INSTALL_DIR"
success "Конфигурация: $CONFIG_DIR/config.yaml"
success "Служба: $SERVICE_FILE"
echo

info "Для запуска службы выполните:"
echo "  sudo systemctl enable oled_monitor.service"
echo "  sudo systemctl start oled_monitor.service"
echo

info "Для проверки статуса:"
echo "  sudo systemctl status oled_monitor.service"
echo

info "Для просмотра логов:"
echo "  sudo journalctl -u oled_monitor.service -f"
echo

info "Web API будет доступен по адресу:"
echo "  http://localhost:8080"
echo

info "Для редактирования конфигурации:"
echo "  sudo nano $CONFIG_DIR/config.yaml"
echo "  sudo systemctl restart oled_monitor.service"
echo

warning "ВНИМАНИЕ: Для применения I2C настроек может потребоваться перезагрузка"
info "Перезагрузите систему: sudo reboot"
echo

info "Документация и помощь:"
info "  - Проверка I2C: i2cdetect -y 0"
info "  - Тест GPIO: gpioinfo | grep GPIO17"
info "  - Тест Web API: curl http://localhost:8080/health"
echo

success "Установка успешно завершена!"
