# Telegram Weather Bot (OpenWeatherMap API)

Проект использует **OpenWeatherMap API** для получения данных о погоде:
- Базовый путь: `https://api.openweathermap.org/...`
- Авторизация: параметр `appid` с API ключом

## Быстрый старт
1) Установка зависимостей:
```bash
python -m venv venv && source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

2) Создайте `.env` по образцу `.env.example`:
```env
OW_API_KEY=your_openweather_key
BOT_TOKEN=your_telegram_token
```

3) Запуск бота:
```bash
python bot.py
```

## Что умеет бот
- Текущая погода, прогноз на 5 дней (inline-навигация, «Назад»).
- Сохранение геолокации пользователя.
- Сравнение двух городов.
- Расширенные данные: качество воздуха + локализация статусов.
- Уведомления: вкл/выкл + интервал (1–3 часа), простая имитация планировщика.
- **Inline-режим**: наберите `@ваш_бот Москва` в любом чате для быстрого получения погоды.

## Технические детали
- Ретраи при 429: 1s → 2s → 4s.
- Кэш ответов API 10 минут (`.cache/*.json`).
- Секреты не в коде, а в `.env`. `.env` в `.gitignore`.
- Обработка ошибок: сетевые ошибки, 4xx/5xx, пустые ответы геокодинга.
- Локализация: статусы качества воздуха и описания погоды на русском языке.

## Структура проекта
```
weather_bot_proxyapi/
├── bot.py                    # Telegram-бот
├── weather_app.py            # Модуль погоды
├── storage.py                # Хранение данных
├── requirements.txt          # Зависимости
├── .gitignore               # Игнорируемые файлы
├── .env.example             # Пример переменных окружения
├── User_Data.json           # Данные пользователей
└── README.md                # Документация
```
