# Инструкции по развертыванию Telegram-бота на VPS

## Предварительные требования
- VPS с Ubuntu 24.04 (рекомендуется DigitalOcean, Vultr или аналогичный).
- SSH-доступ к серверу.
- Токен бота от @BotFather.

## Шаг 1: Подготовка сервера
1. Обновите систему:
   ```
   sudo apt update && sudo apt upgrade -y
   ```

2. Установите Python 3.8+ и pip:
   ```
   sudo apt install python3 python3-pip -y
   ```

3. Установите Git:
   ```
   sudo apt install git -y
   ```

4. Настройте firewall (ufw):
   ```
   sudo ufw allow OpenSSH
   sudo ufw --force enable
   ```

## Шаг 2: Клонирование и настройка проекта
1. Клонируйте репозиторий (или загрузите файлы):
   ```
   git clone <ваш-репозиторий> telegram-bot
   cd telegram-bot
   ```

2. Установите зависимости:
   ```
   pip3 install -r requirements.txt
   ```

3. Инициализируйте базу данных:
   ```
   python3 -c "import sys; sys.path.append('src'); from database import init_db; init_db()"
   ```

4. Создайте файл с переменными окружения:
   ```
   nano .env
   ```
   Добавьте:
   ```
   TELEGRAM_BOT_TOKEN=ваш_токен_от_BotFather
   ```

## Шаг 3: Настройка автозапуска (systemd)
1. Создайте unit-файл для systemd:
   ```
   sudo nano /etc/systemd/system/telegram-bot.service
   ```

   Содержимое:
   ```
   [Unit]
   Description=Telegram Bot for Statistics
   After=network.target

   [Service]
   Type=simple
   User=ubuntu  # Замените на вашего пользователя
   WorkingDirectory=/home/ubuntu/telegram-bot  # Путь к проекту
   ExecStart=/usr/bin/python3 src/bot.py
   Restart=always
   RestartSec=5
   Environment=TELEGRAM_BOT_TOKEN=ваш_токен

   [Install]
   WantedBy=multi-user.target
   ```

2. Перезагрузите systemd и запустите сервис:
   ```
   sudo systemctl daemon-reload
   sudo systemctl start telegram-bot
   sudo systemctl enable telegram-bot
   ```

3. Проверьте статус:
   ```
   sudo systemctl status telegram-bot
   ```

## Шаг 4: Мониторинг и логи
- Логи бота: `tail -f logs/bot.log`
- Логи systemd: `sudo journalctl -u telegram-bot -f`
- Для надежности настройте мониторинг (например, с UptimeRobot) на пинг сервера.

## Шаг 5: Тестирование
1. Напишите боту /start с одного из ID инженеров.
2. Проверьте напоминания в 20:00.
3. Заполните статистику и проверьте отчеты.

## Шаг 6: Масштабируемость и обслуживание
- Для добавления пользователей отредактируйте `database.py` и перезапустите сервис.
- Резервное копирование БД: `cp database.db backup.db`
- Обновления: остановите сервис, обновите код, перезапустите.

## Возможные проблемы
- Если бот не отвечает: проверьте токен и логи.
- Время: убедитесь, что сервер в UTC+4 (Samara time).
- Память: мониторьте использование RAM/CPU.

Развертывание завершено. Бот должен работать 24/7 с надежностью 99.9%.