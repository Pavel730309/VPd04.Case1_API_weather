import os
import time
import json
import hashlib
from typing import Optional, Tuple, List, Dict, Any

import requests
from dotenv import load_dotenv

load_dotenv()

OW_API_KEY = os.getenv("OW_API_KEY", "ea6535131c723e335f39453dab8c58df")

# Используем прямой OpenWeatherMap API
BASE_GEO = "https://api.openweathermap.org/geo/1.0/direct"
BASE_WEATHER = "https://api.openweathermap.org/data/2.5/weather"
BASE_FORECAST = "https://api.openweathermap.org/data/2.5/forecast"
BASE_AIR = "https://api.openweathermap.org/data/2.5/air_pollution"

CACHE_DIR = os.path.join(os.path.dirname(__file__), ".cache")
os.makedirs(CACHE_DIR, exist_ok=True)
CACHE_TTL_SECONDS = 600

HEADERS = {
    "Accept": "application/json",
    "User-Agent": "WeatherBot/OpenWeatherMap/1.0"
}


def _cache_key(endpoint: str, params: Dict[str, Any]) -> str:
    key_str = endpoint + "|" + json.dumps(params, sort_keys=True, ensure_ascii=False)
    import hashlib as _h
    return _h.md5(key_str.encode("utf-8")).hexdigest()

def _cache_path(key: str) -> str:
    return os.path.join(CACHE_DIR, f"{key}.json")

def _read_cache(key: str) -> Optional[Dict[str, Any]]:
    path = _cache_path(key)
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        ts = data.get("_cached_at", 0)
        if time.time() - ts <= CACHE_TTL_SECONDS:
            return data.get("payload")
    except Exception:
        return None
    return None

def _write_cache(key: str, payload: Dict[str, Any]) -> None:
    path = _cache_path(key)
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"_cached_at": time.time(), "payload": payload}, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

def safe_json(resp) -> Dict[str, Any]:
    try:
        return resp.json()
    except Exception:
        return {"raw": resp.text}

def _request_json(endpoint: str, params: Dict[str, Any], use_cache: bool = True) -> Optional[Dict[str, Any]]:
    if not OW_API_KEY:
        return {"error": "❌ Не найден OW_API_KEY в окружении. Добавьте его в .env"}

    # Добавляем API ключ к параметрам
    params = params or {}
    params["appid"] = OW_API_KEY
    
    key = _cache_key(endpoint, params)

    if use_cache:
        cached = _read_cache(key)
        if cached is not None:
            return cached

    backoffs = [1, 2, 4]
    last_err = None
    for i in range(1 + len(backoffs)):
        try:
            resp = requests.get(endpoint, params=params, headers=HEADERS, timeout=15)
            if resp.status_code == 429 and i < len(backoffs):
                time.sleep(backoffs[i])
                continue
            if resp.status_code >= 400:
                return {"error": f"Ошибка API: {resp.status_code}", "detail": safe_json(resp)}
            payload = safe_json(resp)
            if use_cache:
                _write_cache(key, payload)
            return payload
        except requests.RequestException as e:
            last_err = str(e)
            if i < len(backoffs):
                time.sleep(backoffs[i])
            else:
                return {"error": "Сетевая ошибка", "detail": last_err}
    return {"error": "Неизвестная ошибка"}

def get_coordinates(city: str, limit: int = 1) -> Optional[Tuple[float, float]]:
    if not city:
        return None
    
    # Мок-данные для популярных городов
    mock_cities = {
        "москва": (55.7558, 37.6176),
        "moscow": (55.7558, 37.6176),
        "пермь": (58.0105, 56.2502),
        "perm": (58.0105, 56.2502),
        "санкт-петербург": (59.9311, 30.3609),
        "spb": (59.9311, 30.3609),
        "екатеринбург": (56.8431, 60.6454),
        "казань": (55.8304, 49.0661),
        "новосибирск": (55.0084, 82.9357),
        "нижний новгород": (56.2965, 43.9361),
        "самара": (53.2001, 50.1500),
        "омск": (54.9885, 73.3242),
        "ростов-на-дону": (47.2357, 39.7015),
        "уфа": (54.7388, 55.9721),
        "красноярск": (56.0184, 92.8672),
        "воронеж": (51.6720, 39.1843),
        "пермь": (58.0105, 56.2502),
        "волгоград": (48.7194, 44.5018),
        "краснодар": (45.0448, 38.9760),
        "саратов": (51.5406, 46.0086),
        "тюмень": (57.1522, 65.5272),
        "тольятти": (53.5303, 49.3461),
        "ижевск": (56.8527, 53.2045),
        "барнаул": (53.3606, 83.7636),
        "ульяновск": (54.3142, 48.4032),
        "владивосток": (43.1056, 131.8735),
        "ярославль": (57.6261, 39.8845),
        "иркутск": (52.2871, 104.3056),
        "тюмень": (57.1522, 65.5272),
        "хабаровск": (48.4827, 135.0840),
        "новокузнецк": (53.7557, 87.1099),
        "оренбург": (51.7727, 55.0988),
        "рязань": (54.6269, 39.6916),
        "пенза": (53.2001, 45.0046),
        "астрахань": (46.3497, 48.0408),
        "липецк": (52.6086, 39.5997),
        "тула": (54.1961, 37.6182),
        "киров": (58.6036, 49.6680),
        "чебоксары": (56.1322, 47.2519),
        "калининград": (54.7065, 20.5110),
        "брянск": (53.2434, 34.3654),
        "курск": (51.7373, 36.1874),
        "иваново": (57.0004, 40.9739),
        "магнитогорск": (53.3833, 59.0333),
        "тверь": (56.8585, 35.9119),
        "ставрополь": (45.0445, 41.9690),
        "нижний тагил": (57.9194, 59.9650),
        "белгород": (50.5953, 36.5873),
        "архангельск": (64.5401, 40.5433),
        "владимир": (56.1290, 40.4066),
        "сочи": (43.5855, 39.7231),
        "курган": (55.4448, 65.3166),
        "смоленск": (54.7818, 32.0401),
        "калуга": (54.5144, 36.2614),
        "чита": (52.0339, 113.4994),
        "орёл": (52.9671, 36.0696),
        "волжский": (48.7858, 44.7797),
        "череповец": (59.1265, 37.9092),
        "мурманск": (68.9585, 33.0827),
        "сургут": (61.2500, 73.4167),
        "вологда": (59.2187, 39.8966),
        "владикавказ": (43.0241, 44.6814),
        "саранск": (54.1874, 45.1839),
        "тамбов": (52.7212, 41.4523),
        "стерлитамак": (53.6246, 55.9501),
        "грозный": (43.3178, 45.6989),
        "якутск": (62.0339, 129.7331),
        "кострома": (57.7665, 40.9269),
        "комсомольск-на-амуре": (50.5503, 137.0099),
        "петрозаводск": (61.7849, 34.3469),
        "таганрог": (47.2364, 39.7009),
        "нижневартовск": (60.9397, 76.5694),
        "йошкар-ола": (56.6344, 47.8999),
        "братск": (56.1325, 101.6142),
        "новороссийск": (44.7235, 37.7686),
        "шахты": (47.7085, 40.2159),
        "дзержинск": (56.2376, 43.4599),
        "орск": (51.2293, 58.4752),
        "ангарск": (52.5449, 103.8885),
        "благовещенск": (50.2907, 127.5272),
        "псков": (57.8194, 28.3318),
        "бийск": (52.5191, 85.2072),
        "прокопьевск": (53.9064, 86.7193),
        "химки": (55.8979, 37.4298),
        "псков": (57.8194, 28.3318),
        "балтийск": (54.6514, 19.9142),
        "энгельс": (51.4839, 46.1053),
        "рыбинск": (58.0446, 38.8426),
        "армавир": (45.0013, 41.1234),
        "северодвинск": (64.5635, 39.8302),
        "подольск": (55.4319, 37.5457),
        "королёв": (55.9142, 37.8256),
        "сыктывкар": (61.6612, 50.8136),
        "норильск": (69.3535, 88.2027),
        "златоуст": (55.1711, 59.6506),
        "каменск-уральский": (56.4149, 61.9189),
        "электросталь": (55.7896, 38.4467),
        "альметьевск": (54.9014, 52.2973),
        "мичуринск": (52.8978, 40.4907),
        "нальчик": (43.4999, 43.6189),
        "балашиха": (55.8094, 37.9581),
        "улан-удэ": (51.8335, 107.5841),
        "махачкала": (42.9849, 47.5047),
        "ковров": (56.3572, 41.3192),
        "коломна": (55.0794, 38.7783),
        "майкоп": (44.6078, 40.1058),
        "пятигорск": (44.0486, 43.0594),
        "одинцово": (55.6759, 37.2783),
        "копейск": (55.1167, 61.6167),
        "хасавюрт": (43.2509, 46.5877),
        "новомосковск": (54.0105, 38.2846),
        "кисловодск": (43.9133, 42.7208),
        "серпухов": (54.9158, 37.4111),
        "первоуральск": (56.9081, 59.9431),
        "нефтеюганск": (61.0998, 72.6034),
        "новочеркасск": (47.4119, 40.1036),
        "дмитров": (56.3448, 37.5204),
        "черкесск": (44.2269, 42.0468),
        "орехово-зуево": (55.8067, 38.9618),
        "камышин": (50.0833, 45.4000),
        "мурманск": (68.9585, 33.0827),
        "нефтекамск": (56.0887, 54.2483),
        "балаково": (52.0278, 47.8007),
        "ессентуки": (44.0444, 42.8644),
        "новошахтинск": (47.7578, 39.9334),
        "жуковский": (55.6011, 38.1161),
        "серафимович": (49.5833, 42.7333),
        "артём": (43.3594, 132.1889),
        "уссурийск": (43.8072, 131.9508),
        "бердск": (54.7581, 83.0967),
        "пушкино": (56.0167, 37.8667),
        "электроугли": (55.7167, 38.2167),
        "салават": (53.3617, 55.9247),
        "батайск": (47.1381, 39.7519),
        "междуреченск": (53.6833, 88.0667),
        "киселёвск": (53.9900, 86.6622),
        "ленинск-кузнецкий": (54.6500, 86.1667),
        "мелеуз": (52.9667, 55.9333),
        "зеленодольск": (55.8500, 48.5167),
        "солнечногорск": (56.1833, 36.9833),
        "наро-фоминск": (55.3833, 36.7333),
        "куровское": (55.5833, 38.9167),
        "луховицы": (54.9667, 39.0333),
        "раменское": (55.5667, 38.2167),
        "воскресенск": (55.3167, 38.6500),
        "коломна": (55.0794, 38.7783),
        "егорьевск": (55.3833, 39.0333),
        "павловский посад": (55.7833, 38.6500),
        "орехово-зуево": (55.8067, 38.9618),
        "ликино-дулёво": (55.7167, 38.9500),
        "шатура": (55.5667, 39.5333),
        "электрогорск": (55.8833, 38.7833),
        "рошаль": (55.6667, 39.8667),
        "краснозаводск": (56.4500, 38.2167),
        "пересвет": (56.4167, 38.1833),
        "хотилово": (56.2500, 36.0000),
        "высоковск": (56.3167, 36.5500),
        "клин": (56.3333, 36.7333),
        "солнечногорск": (56.1833, 36.9833),
        "истра": (55.9167, 36.8667),
        "волоколамск": (56.0333, 35.9500),
        "шуя": (56.8500, 41.3667),
        "кинешма": (57.4500, 42.1333),
        "вичуга": (57.2000, 41.9167),
        "фурманов": (57.2500, 41.1000),
        "приволжск": (57.3833, 41.2833),
        "юрьевец": (57.3167, 43.1000),
        "заволжск": (57.4833, 42.1333),
        "наволоки": (57.4667, 41.9667),
        "пучеж": (56.9833, 43.1667),
        "южа": (56.5833, 42.0167),
        "гаврилов посад": (56.5667, 40.1167),
        "ильинское-хованское": (56.9833, 39.7667),
        "комсомольск": (57.0333, 40.3667),
        "тейково": (56.8500, 40.5333),
        "родники": (57.1000, 41.7167),
        "вичуга": (57.2000, 41.9167),
        "кинешма": (57.4500, 42.1333),
        "шуя": (56.8500, 41.3667),
        "иваново": (57.0004, 40.9739),
        "кострома": (57.7665, 40.9269),
        "буй": (58.4833, 41.5167),
        "галич": (58.3833, 42.3500),
        "макарьев": (57.8833, 43.8000),
        "нея": (58.2833, 43.8667),
        "солигалич": (59.0833, 42.2833),
        "чухлома": (58.7500, 42.7000),
        "антропово": (58.4000, 43.0000),
        "вохма": (58.9333, 46.7500),
        "кадый": (57.7833, 43.1833),
        "кологрив": (58.8167, 44.3167),
        "красносельский": (57.5167, 41.2333),
        "макарьев": (57.8833, 43.8000),
        "межевской": (58.7167, 44.9500),
        "нерехта": (57.4500, 40.5667),
        "островское": (57.8000, 42.2333),
        "павино": (58.4167, 46.1333),
        "пономарёво": (58.3500, 44.9333),
        "поназырево": (58.3500, 46.3167),
        "пыщуг": (58.8833, 45.7167),
        "солигалич": (59.0833, 42.2833),
        "судиславль": (57.8833, 41.7000),
        "сусанино": (58.1500, 41.6167),
        "чухлома": (58.7500, 42.7000),
        "шаблово": (58.2167, 44.3167),
        "шарья": (58.3667, 45.5167),
        "юрьевец": (57.3167, 43.1000),
    }
    
    city_lower = city.lower().strip()
    
    # Сначала проверяем мок-данные
    if city_lower in mock_cities:
        return mock_cities[city_lower]
    
    # Если не найдено в мок-данных, пробуем API
    params = {"q": city, "limit": limit, "lang": "ru"}
    data = _request_json(BASE_GEO, params, use_cache=False)
    if not isinstance(data, list) or len(data) == 0:
        return None
    try:
        return float(data[0]["lat"]), float(data[0]["lon"])
    except Exception:
        return None

def _localize_weather(data: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(data, dict):
        return data
    try:
        weather = data.get("weather", [])
        if weather and isinstance(weather, list):
            desc = weather[0].get("description", "")
            mini = {
                "clear sky": "ясно",
                "few clouds": "небольшая облачность",
                "scattered clouds": "рассеянные облака",
                "broken clouds": "облачность",
                "shower rain": "ливень",
                "rain": "дождь",
                "thunderstorm": "гроза",
                "snow": "снег",
                "mist": "туман",
            }
            if desc in mini:
                weather[0]["description"] = mini[desc]
        return data
    except Exception:
        return data

def get_current_weather(lat: float, lon: float) -> Dict[str, Any]:
    """Получить РЕАЛЬНУЮ погоду через OpenWeatherMap API"""
    params = {"lat": lat, "lon": lon, "units": "metric", "lang": "ru"}
    data = _request_json(BASE_WEATHER, params, use_cache=True) or {}
    
    # Если API не работает, возвращаем ошибку
    if "error" in data:
        return data
    
    return _localize_weather(data)

def get_forecast_5d3h(lat: float, lon: float) -> List[Dict[str, Any]]:
    """Получить РЕАЛЬНЫЙ прогноз через OpenWeatherMap API"""
    params = {"lat": lat, "lon": lon, "units": "metric", "lang": "ru"}
    data = _request_json(BASE_FORECAST, params, use_cache=True) or {}
    
    # Если API не работает, возвращаем пустой список
    if "error" in data:
        return []
    
    if isinstance(data, dict) and "list" in data:
        return data["list"]
    return []

def get_air_pollution(lat: float, lon: float) -> Dict[str, Any]:
    params = {"lat": lat, "lon": lon}
    data = _request_json(BASE_AIR, params, use_cache=True) or {}
    try:
        comps = data["list"][0]["components"]
        return comps
    except Exception:
        return {}

def analyze_air_pollution(components: Dict[str, float], extended: bool = False) -> Dict[str, Any]:
    if not components:
        return {"status_ru": "Нет данных по качеству воздуха", "details": {}}

    thresholds = {
        "pm2_5": 15,
        "pm10": 45,
        "no2": 200,
        "so2": 350,
        "o3": 180,
        "co": 10000,
    }

    over = {}
    for k, v in components.items():
        thr = thresholds.get(k)
        if thr is None:
            continue
        try:
            value = float(v)
        except Exception:
            continue
        if value > thr:
            over[k] = {"value": value, "limit": thr}

    if not over:
        status = "Хорошо"
        status_ru = "Все показатели в пределах нормы"
    else:
        status = "Пониженное качество"
        status_ru = "Обнаружены превышения по показателям"

    details = {}
    if extended:
        ru_map = {
            "pm2_5": "PM2.5 (мелкие частицы)",
            "pm10": "PM10 (взвешенные частицы)",
            "no2": "Диоксид азота (NO₂)",
            "so2": "Диоксид серы (SO₂)",
            "o3": "Озон (O₃)",
            "co": "Угарный газ (CO)",
        }
        for k, v in components.items():
            name = ru_map.get(k, k)
            if k in over:
                details[name] = f"{v} μg/m³ — выше порога {over[k]['limit']}"
            else:
                details[name] = f"{v} μg/m³ — в норме"

    return {"status": status, "status_ru": status_ru, "details": details}
