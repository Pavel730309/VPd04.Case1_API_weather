import json
import os
from typing import Dict, Any

DATA_FILE = os.path.join(os.path.dirname(__file__), "User_Data.json")

def _load_all() -> Dict[str, Any]:
    if not os.path.exists(DATA_FILE):
        return {}
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            content = f.read().strip() or "{}"
            return json.loads(content)
    except json.JSONDecodeError:
        # Corrupted file fallback
        return {}

def _save_all(data: Dict[str, Any]) -> None:
    os.makedirs(os.path.dirname(DATA_FILE), exist_ok=True)
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def load_user(user_id: int) -> Dict[str, Any]:
    db = _load_all()
    return db.get(str(user_id), {})

def save_user(user_id: int, data: Dict[str, Any]) -> None:
    db = _load_all()
    db[str(user_id)] = data
    _save_all(db)
