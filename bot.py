import os
import threading
import time
from typing import Optional, Tuple, Dict, Any, List

import telebot
from telebot import types
from dotenv import load_dotenv

from weather_app import (
    get_coordinates,
    get_current_weather,
    get_forecast_5d3h,
    get_air_pollution,
    analyze_air_pollution,
)
from storage import load_user, save_user

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")

if not BOT_TOKEN:
    raise RuntimeError("Не найден BOT_TOKEN в окружении (.env). Добавьте токен от @BotFather.")

bot = telebot.TeleBot(BOT_TOKEN, parse_mode="HTML")

MAIN_MENU = [
    "Текущая погода",
    "Прогноз на 5 дней",
    "Моя геолокация",
    "Сравнить города",
    "Расширенные данные",
    "Уведомления",
]

# Настройка команд для лайт-меню
def setup_bot_commands():
    """Настройка команд бота для отображения в лайт-меню"""
    commands = [
        types.BotCommand(command="/start", description="🏠 Главное меню"),
        types.BotCommand(command="/help", description="❓ Помощь и инструкции"),
        types.BotCommand(command="/weather", description="🌡 Текущая погода"),
        types.BotCommand(command="/forecast", description="📅 Прогноз на 5 дней"),
        types.BotCommand(command="/location", description="📍 Моя геолокация"),
        types.BotCommand(command="/compare", description="⚖️ Сравнить города"),
        types.BotCommand(command="/extended", description="🔎 Расширенные данные"),
        types.BotCommand(command="/notifications", description="🔔 Настройки уведомлений"),
    ]
    bot.set_my_commands(commands)

# Инициализация команд при запуске
setup_bot_commands()

def notification_worker():
    while True:
        try:
            time.sleep(60)
        except Exception:
            time.sleep(60)

threading.Thread(target=notification_worker, daemon=True).start()

def make_main_keyboard() -> types.ReplyKeyboardMarkup:
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True)
    kb.row(MAIN_MENU[0], MAIN_MENU[1])
    kb.row(MAIN_MENU[2], MAIN_MENU[3])
    kb.row(MAIN_MENU[4], MAIN_MENU[5])
    return kb

@bot.message_handler(commands=["start"])
def start_cmd(msg: types.Message):
    bot.send_message(
        msg.chat.id,
        "👋 Привет! Я бот погоды на OpenWeather (через ProxyAPI). Выберите действие из меню ниже или используйте команды.",
        reply_markup=make_main_keyboard(),
    )

@bot.message_handler(commands=["help"])
def help_cmd(msg: types.Message):
    help_text = """
🤖 <b>Помощь по боту погоды</b>

<b>📋 Доступные команды:</b>
/start - 🏠 Главное меню
/help - ❓ Эта справка
/weather - 🌡 Текущая погода
/forecast - 📅 Прогноз на 5 дней
/location - 📍 Моя геолокация
/compare - ⚖️ Сравнить города
/extended - 🔎 Расширенные данные
/notifications - 🔔 Настройки уведомлений

<b>🎯 Как пользоваться:</b>
• Используйте кнопки меню или команды
• Для получения погоды введите название города
• Отправьте геолокацию для автоматического определения города
• Настройте уведомления для регулярных обновлений

<b>💡 Подсказки:</b>
• Введите "geo" для использования сохранённой геолокации
• Для сравнения городов введите: "Город1, Город2"
• Все данные обновляются в реальном времени
"""
    bot.send_message(msg.chat.id, help_text, reply_markup=make_main_keyboard())

@bot.message_handler(commands=["weather"])
def weather_cmd(msg: types.Message):
    bot.send_message(msg.chat.id, "Введите название города или отправьте геолокацию (кнопкой).", reply_markup=make_main_keyboard())
    bot.register_next_step_handler(msg, ask_city_current_weather)

@bot.message_handler(commands=["forecast"])
def forecast_cmd(msg: types.Message):
    bot.send_message(msg.chat.id, "Введите название города или используем сохранённую геолокацию? Напишите город или «geo».", reply_markup=make_main_keyboard())
    bot.register_next_step_handler(msg, ask_city_forecast)

@bot.message_handler(commands=["location"])
def location_cmd(msg: types.Message):
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True)
    btn = types.KeyboardButton("Отправить геолокацию", request_location=True)
    kb.add(btn)
    bot.send_message(msg.chat.id, "Нажмите кнопку, чтобы отправить геолокацию.", reply_markup=kb)

@bot.message_handler(commands=["compare"])
def compare_cmd(msg: types.Message):
    bot.send_message(msg.chat.id, "Введите два города через запятую, например: Париж, Лондон", reply_markup=make_main_keyboard())
    bot.register_next_step_handler(msg, ask_two_cities_compare)

@bot.message_handler(commands=["extended"])
def extended_cmd(msg: types.Message):
    bot.send_message(msg.chat.id, "Введите город или «geo» для сохранённой геолокации.", reply_markup=make_main_keyboard())
    bot.register_next_step_handler(msg, ask_extended)

@bot.message_handler(commands=["notifications"])
def notifications_cmd(msg: types.Message):
    _ensure_notifications(msg.from_user.id)
    user = load_user(msg.from_user.id)
    n = user.get("notifications", {})
    status = "включены" if n.get("enabled") else "выключены"
    interval = n.get("interval_h", 2)
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True)
    kb.row("Включить", "Выключить")
    kb.row("Интервал 1 ч", "Интервал 2 ч", "Интервал 3 ч")
    kb.row("Назад в меню")
    bot.send_message(msg.chat.id, f"Уведомления сейчас {status}, интервал: {interval} ч. Выберите действие:", reply_markup=kb)
    bot.register_next_step_handler(msg, notif_menu)

def _get_user_city_and_coords(user_id: int) -> Optional[Tuple[str, float, float]]:
    user = load_user(user_id)
    city = user.get("city")
    lat = user.get("lat")
    lon = user.get("lon")
    if city and isinstance(lat, (int, float)) and isinstance(lon, (int, float)):
        return city, float(lat), float(lon)
    return None

def _set_user_city(user_id: int, city: str, lat: float, lon: float):
    user = load_user(user_id)
    user["city"] = city
    user["lat"] = lat
    user["lon"] = lon
    user.setdefault("notifications", {"enabled": False, "interval_h": 2, "last_ts": 0})
    save_user(user_id, user)

def _ensure_notifications(user_id: int):
    user = load_user(user_id)
    user.setdefault("notifications", {"enabled": False, "interval_h": 2, "last_ts": 0})
    save_user(user_id, user)

@bot.message_handler(content_types=["location"])
def handle_location(msg: types.Message):
    if not msg.location:
        bot.reply_to(msg, "Не удалось получить геолокацию. Пожалуйста, отправьте местоположение через кнопку.")
        return
    lat = msg.location.latitude
    lon = msg.location.longitude

    weather = get_current_weather(lat, lon)
    name = None
    if isinstance(weather, dict) and "name" in weather and weather.get("name"):
        name = weather["name"]

    _set_user_city(msg.from_user.id, name or "Моя локация", lat, lon)
    bot.reply_to(msg, f"📍 Сохранил геолокацию: {name or f'{lat:.3f}, {lon:.3f}'}", reply_markup=make_main_keyboard())

@bot.message_handler(func=lambda m: True, content_types=["text"])
def main_router(msg: types.Message):
    text = (msg.text or "").strip()

    _maybe_send_notification(msg)

    if text == "Текущая погода":
        bot.send_message(msg.chat.id, "Введите название города или отправьте геолокацию (кнопкой).")
        bot.register_next_step_handler(msg, ask_city_current_weather)
        return

    if text == "Прогноз на 5 дней":
        bot.send_message(msg.chat.id, "Введите название города или используем сохранённую геолокацию? Напишите город или «geo».")
        bot.register_next_step_handler(msg, ask_city_forecast)
        return

    if text == "Моя геолокация":
        kb = types.ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True)
        btn = types.KeyboardButton("Отправить геолокацию", request_location=True)
        kb.add(btn)
        bot.send_message(msg.chat.id, "Нажмите кнопку, чтобы отправить геолокацию.", reply_markup=kb)
        return

    if text == "Сравнить города":
        bot.send_message(msg.chat.id, "Введите два города через запятую, например: Париж, Лондон")
        bot.register_next_step_handler(msg, ask_two_cities_compare)
        return

    if text == "Расширенные данные":
        bot.send_message(msg.chat.id, "Введите город или «geo» для сохранённой геолокации.")
        bot.register_next_step_handler(msg, ask_extended)
        return

    if text == "Уведомления":
        _ensure_notifications(msg.from_user.id)
        user = load_user(msg.from_user.id)
        n = user.get("notifications", {})
        status = "включены" if n.get("enabled") else "выключены"
        interval = n.get("interval_h", 2)
        kb = types.ReplyKeyboardMarkup(resize_keyboard=True)
        kb.row("Включить", "Выключить")
        kb.row("Интервал 1 ч", "Интервал 2 ч", "Интервал 3 ч")
        kb.row("Назад в меню")
        bot.send_message(msg.chat.id, f"Уведомления сейчас {status}, интервал: {interval} ч. Выберите действие:", reply_markup=kb)
        bot.register_next_step_handler(msg, notif_menu)
        return

    if text == "Назад в меню":
        bot.send_message(msg.chat.id, "Главное меню:", reply_markup=make_main_keyboard())
        return

    bot.send_message(msg.chat.id, "Не понял команду. Нажмите /start для меню.", reply_markup=make_main_keyboard())

def notif_menu(msg: types.Message):
    t = (msg.text or "").strip().lower()
    user = load_user(msg.from_user.id)
    user.setdefault("notifications", {"enabled": False, "interval_h": 2, "last_ts": 0})
    if t == "включить":
        user["notifications"]["enabled"] = True
        save_user(msg.from_user.id, user)
        bot.reply_to(msg, "🔔 Уведомления включены.", reply_markup=make_main_keyboard())
    elif t == "выключить":
        user["notifications"]["enabled"] = False
        save_user(msg.from_user.id, user)
        bot.reply_to(msg, "🔕 Уведомления выключены.", reply_markup=make_main_keyboard())
    elif t.startswith("интервал"):
        if "1" in t:
            user["notifications"]["interval_h"] = 1
        elif "2" in t:
            user["notifications"]["interval_h"] = 2
        elif "3" in t:
            user["notifications"]["interval_h"] = 3
        save_user(msg.from_user.id, user)
        bot.reply_to(msg, f"⏱ Интервал уведомлений установлен: {user['notifications']['interval_h']} ч.", reply_markup=make_main_keyboard())
    else:
        bot.reply_to(msg, "Ок. Возвращаемся в меню.", reply_markup=make_main_keyboard())

def ask_city_current_weather(msg: types.Message):
    q = (msg.text or "").strip()
    if not q:
        bot.reply_to(msg, "Введите город, пожалуйста.")
        return
    if q.lower() == "geo":
        data = _get_user_city_and_coords(msg.from_user.id)
        if not data:
            bot.reply_to(msg, "Геолокация не сохранена. Отправьте локацию кнопкой «Моя геолокация».")
            return
        city, lat, lon = data
    else:
        coords = get_coordinates(q)
        if not coords:
            bot.reply_to(msg, "Город не найден.")
            return
        lat, lon = coords
        city = q

    w = get_current_weather(lat, lon)
    if "error" in w:
        bot.reply_to(msg, f"Ошибка: {w['error']}")
        return

    temp = w.get("main", {}).get("temp")
    desc = w.get("weather", [{}])[0].get("description", "—")
    hum = w.get("main", {}).get("humidity", "—")
    wind = w.get("wind", {}).get("speed", "—")
    bot.reply_to(msg, f"🌡 {city}: {temp}°C, {desc}\n💧 Влажность: {hum}%  💨 Ветер: {wind} м/с", reply_markup=make_main_keyboard())

def ask_city_forecast(msg: types.Message):
    q = (msg.text or "").strip()
    if q.lower() == "geo":
        data = _get_user_city_and_coords(msg.from_user.id)
        if not data:
            bot.reply_to(msg, "Геолокация не сохранена. Отправьте локацию.")
            return
        city, lat, lon = data
    else:
        coords = get_coordinates(q)
        if not coords:
            bot.reply_to(msg, "Город не найден.")
            return
        lat, lon = coords
        city = q

    forecast = get_forecast_5d3h(lat, lon)
    if not forecast:
        bot.reply_to(msg, "Не удалось получить прогноз.")
        return

    by_day: Dict[str, List[Dict[str, Any]]] = {}
    for item in forecast:
        dt_txt = item.get("dt_txt", "")
        day = dt_txt.split(" ")[0] if " " in dt_txt else dt_txt
        by_day.setdefault(day, []).append(item)

    ikb = types.InlineKeyboardMarkup()
    for day in list(by_day.keys())[:5]:
        ikb.add(types.InlineKeyboardButton(text=day, callback_data=f"day:{day}:{lat}:{lon}:{city}"))
    # Добавляем кнопку "Назад в меню" в inline клавиатуру
    ikb.add(types.InlineKeyboardButton(text="🏠 Назад в меню", callback_data="back_to_menu"))
    bot.send_message(msg.chat.id, f"Прогноз для <b>{city}</b> — выберите день:", reply_markup=ikb)

@bot.callback_query_handler(func=lambda c: c.data.startswith("day:"))
def on_day_details(call: types.CallbackQuery):
    _, day, lat, lon, city = call.data.split(":", 4)
    try:
        lat = float(lat); lon = float(lon)
    except Exception:
        bot.answer_callback_query(call.id, "Ошибка координат")
        return
    forecast = get_forecast_5d3h(lat, lon)
    by_day: Dict[str, List[Dict[str, Any]]] = {}
    for item in forecast:
        dt_txt = item.get("dt_txt", "")
        key = dt_txt.split(" ")[0] if " " in dt_txt else dt_txt
        by_day.setdefault(key, []).append(item)

    rows = []
    for item in by_day.get(day, []):
        dt_txt = item.get("dt_txt", "")
        temp = item.get("main", {}).get("temp", "—")
        desc = (item.get("weather", [{}])[0].get("description") or "—")
        rows.append(f"{dt_txt}: {temp}°C, {desc}")

    text = f"📅 <b>{city}</b> — {day}\n" + "\n".join(rows) if rows else "Нет данных."
    ikb = types.InlineKeyboardMarkup()
    ikb.add(types.InlineKeyboardButton(text="Назад", callback_data=f"back:{lat}:{lon}:{city}"))
    ikb.add(types.InlineKeyboardButton(text="🏠 Назад в меню", callback_data="back_to_menu"))
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=ikb)
    bot.answer_callback_query(call.id)

@bot.callback_query_handler(func=lambda c: c.data.startswith("back:"))
def on_back(call: types.CallbackQuery):
    _, lat, lon, city = call.data.split(":", 3)
    try:
        lat = float(lat); lon = float(lon)
    except Exception:
        bot.answer_callback_query(call.id, "Ошибка координат")
        return
    forecast = get_forecast_5d3h(lat, lon)
    by_day: Dict[str, List[Dict[str, Any]]] = {}
    for item in forecast:
        dt_txt = item.get("dt_txt", "")
        key = dt_txt.split(" ")[0] if " " in dt_txt else dt_txt
        by_day.setdefault(key, []).append(item)

    ikb = types.InlineKeyboardMarkup()
    for day in list(by_day.keys())[:5]:
        ikb.add(types.InlineKeyboardButton(text=day, callback_data=f"day:{day}:{lat}:{lon}:{city}"))
    ikb.add(types.InlineKeyboardButton(text="🏠 Назад в меню", callback_data="back_to_menu"))
    bot.edit_message_text(f"Прогноз для <b>{city}</b> — выберите день:", call.message.chat.id, call.message.message_id, reply_markup=ikb)
    bot.answer_callback_query(call.id)

@bot.callback_query_handler(func=lambda c: c.data == "back_to_menu")
def on_back_to_menu(call: types.CallbackQuery):
    """Обработчик кнопки 'Назад в меню'"""
    bot.edit_message_text(
        "🏠 Главное меню:",
        call.message.chat.id,
        call.message.message_id,
        reply_markup=None
    )
    bot.send_message(
        call.message.chat.id,
        "Выберите действие:",
        reply_markup=make_main_keyboard()
    )
    bot.answer_callback_query(call.id)

def ask_two_cities_compare(msg: types.Message):
    q = (msg.text or "").strip()
    parts = [p.strip() for p in q.split(",") if p.strip()]
    if len(parts) != 2:
        bot.reply_to(msg, "Введите два города через запятую, например: Казань, Самара")
        return
    c1, c2 = parts
    coords1 = get_coordinates(c1)
    coords2 = get_coordinates(c2)
    if not coords1 or not coords2:
        bot.reply_to(msg, "Один из городов не найден.")
        return
    w1 = get_current_weather(*coords1)
    w2 = get_current_weather(*coords2)
    t1 = w1.get("main", {}).get("temp", "—")
    d1 = w1.get("weather", [{}])[0].get("description", "—")
    t2 = w2.get("main", {}).get("temp", "—")
    d2 = w2.get("weather", [{}])[0].get("description", "—")
    bot.reply_to(msg, f"<b>Сравнение</b>\n{c1}: {t1}°C, {d1}\n{c2}: {t2}°C, {d2}", reply_markup=make_main_keyboard())

def ask_extended(msg: types.Message):
    q = (msg.text or "").strip()
    if q.lower() == "geo":
        data = _get_user_city_and_coords(msg.from_user.id)
        if not data:
            bot.reply_to(msg, "Геолокация не сохранена. Отправьте локацию.")
            return
        city, lat, lon = data
    else:
        coords = get_coordinates(q)
        if not coords:
            bot.reply_to(msg, "Город не найден.")
            return
        lat, lon = coords
        city = q

    w = get_current_weather(lat, lon)
    a = analyze_air_pollution(get_air_pollution(lat, lon), extended=True)

    if "error" in w:
        bot.reply_to(msg, f"Ошибка: {w['error']}")
        return

    temp = w.get("main", {}).get("temp")
    desc = w.get("weather", [{}])[0].get("description", "—")
    hum = w.get("main", {}).get("humidity", "—")
    wind = w.get("wind", {}).get("speed", "—")
    details = "\n".join([f"• {k}: {v}" for k, v in a.get("details", {}).items()]) or "—"

    text = (
        f"🔎 <b>{city}</b>\n"
        f"🌡 Температура: {temp}°C, {desc}\n"
        f"💧 Влажность: {hum}%  💨 Ветер: {wind} м/с\n"
        f"🫧 Качество воздуха: {a.get('status_ru', '—')}\n"
        f"{details}"
    )
    bot.reply_to(msg, text, reply_markup=make_main_keyboard())

def _maybe_send_notification(msg: types.Message):
    user = load_user(msg.from_user.id)
    notif = user.get("notifications", {})
    if not notif.get("enabled"):
        return
    interval_h = notif.get("interval_h", 2)
    last_ts = notif.get("last_ts", 0)
    now = time.time()
    if now - last_ts < interval_h * 3600:
        return

    data = _get_user_city_and_coords(msg.from_user.id)
    if not data:
        return
    city, lat, lon = data
    w = get_current_weather(lat, lon)
    if "error" in w:
        return
    temp = w.get("main", {}).get("temp")
    desc = w.get("weather", [{}])[0].get("description", "—")
    bot.send_message(msg.chat.id, f"🔔 Напоминание: {city} сейчас {temp}°C, {desc}")
    user["notifications"]["last_ts"] = now
    save_user(msg.from_user.id, user)

@bot.inline_handler(lambda query: len(query.query) > 2)
def query_text(inline_query):
    """Обработка inline-запросов для поиска погоды по городу"""
    try:
        city = inline_query.query.strip()
        if not city:
            return
        
        # Получаем координаты города
        coords = get_coordinates(city)
        if not coords:
            # Если город не найден, показываем сообщение об ошибке
            result = types.InlineQueryResultArticle(
                id="error",
                title="Город не найден",
                description=f"Не удалось найти город '{city}'",
                input_message_content=types.InputTextMessageContent(
                    message_text=f"❌ Город '{city}' не найден. Попробуйте другое название."
                )
            )
            bot.answer_inline_query(inline_query.id, [result])
            return
        
        lat, lon = coords
        
        # Получаем текущую погоду
        weather = get_current_weather(lat, lon)
        if "error" in weather:
            result = types.InlineQueryResultArticle(
                id="error",
                title="Ошибка получения данных",
                description="Не удалось получить данные о погоде",
                input_message_content=types.InputTextMessageContent(
                    message_text=f"❌ Ошибка получения данных о погоде для города '{city}'"
                )
            )
            bot.answer_inline_query(inline_query.id, [result])
            return
        
        # Формируем данные для отображения
        temp = weather.get("main", {}).get("temp", "—")
        desc = weather.get("weather", [{}])[0].get("description", "—")
        humidity = weather.get("main", {}).get("humidity", "—")
        wind = weather.get("wind", {}).get("speed", "—")
        
        # Создаем карточку с информацией о погоде
        result = types.InlineQueryResultArticle(
            id=f"weather_{city}",
            title=f"🌡 {city}: {temp}°C",
            description=f"{desc} | 💧 {humidity}% | 💨 {wind} м/с",
            input_message_content=types.InputTextMessageContent(
                message_text=f"🌡 <b>{city}</b>\n"
                           f"Температура: {temp}°C\n"
                           f"Описание: {desc}\n"
                           f"💧 Влажность: {humidity}%\n"
                           f"💨 Ветер: {wind} м/с\n\n"
                           f"Для подробного прогноза используйте /start"
            )
        )
        
        bot.answer_inline_query(inline_query.id, [result])
        
    except Exception as e:
        # В случае любой ошибки показываем сообщение об ошибке
        result = types.InlineQueryResultArticle(
            id="error",
            title="Произошла ошибка",
            description="Попробуйте позже",
            input_message_content=types.InputTextMessageContent(
                message_text="❌ Произошла ошибка при получении данных о погоде"
            )
        )
        bot.answer_inline_query(inline_query.id, [result])

if __name__ == "__main__":
    print("Weather bot is running...")
    bot.infinity_polling(skip_pending=True, timeout=60)
