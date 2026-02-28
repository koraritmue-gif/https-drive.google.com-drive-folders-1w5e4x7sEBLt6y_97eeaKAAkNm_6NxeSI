# -*- coding: utf-8 -*-
"""
agents/self_review.py — บันทึกและวิเคราะห์ข้อผิดพลาดของ JARVIS
"""
import os
import json
import time
from datetime import datetime

ERRORS_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "errors.json")


def _load_errors() -> list:
    os.makedirs(os.path.dirname(ERRORS_FILE), exist_ok=True)
    if os.path.exists(ERRORS_FILE):
        try:
            with open(ERRORS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []


def _save_errors(errors: list):
    with open(ERRORS_FILE, "w", encoding="utf-8") as f:
        json.dump(errors, f, ensure_ascii=False, indent=2)


def log_error(question: str, answer: str, error_type: str = "unknown", detail: str = ""):
    """บันทึกข้อผิดพลาดเพื่อการปรับปรุงในภายหลัง"""
    errors = _load_errors()
    entry = {
        "id": int(time.time() * 1000),
        "ts": time.time(),
        "date": datetime.now().isoformat(timespec="seconds"),
        "error_type": error_type,
        "question": question,
        "answer": answer,
        "detail": detail,
    }
    errors.append(entry)
    # เก็บไว้แค่ 500 รายการล่าสุด
    if len(errors) > 500:
        errors = errors[-500:]
    _save_errors(errors)
    return entry


def get_error_summary() -> str:
    """สรุปสถิติข้อผิดพลาด"""
    errors = _load_errors()
    if not errors:
        return "✅ ยังไม่มีข้อผิดพลาดที่บันทึกไว้"
    from collections import Counter
    types = Counter(e.get("error_type", "unknown") for e in errors)
    lines = [f"📊 ข้อผิดพลาดทั้งหมด: {len(errors)} รายการ"]
    for t, count in types.most_common():
        lines.append(f"  • {t}: {count} ครั้ง")
    return "\n".join(lines)


def get_recent_errors(n: int = 10) -> list:
    """ดึงข้อผิดพลาดล่าสุด"""
    errors = _load_errors()
    return errors[-n:]
