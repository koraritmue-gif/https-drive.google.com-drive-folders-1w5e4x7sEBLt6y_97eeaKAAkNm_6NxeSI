# -*- coding: utf-8 -*-
"""
memory.py — จัดการความจำและ context ของ JARVIS
"""
import os
import json
import time
from datetime import datetime

MEMORY_DIR = os.path.join(os.path.dirname(__file__), "data")
os.makedirs(MEMORY_DIR, exist_ok=True)

MESSAGES_FILE   = os.path.join(MEMORY_DIR, "messages.json")
KNOWLEDGE_FILE  = os.path.join(MEMORY_DIR, "knowledge.json")
CORE_FILE       = os.path.join(MEMORY_DIR, "core.json")
SCHEDULES_FILE  = os.path.join(MEMORY_DIR, "schedules.json")

# ─── helpers ──────────────────────────────────────────────────────────────────

def _load_json(path, default):
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default
    return default


def _save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


# ─── core profile ─────────────────────────────────────────────────────────────

def load_core() -> dict:
    return _load_json(CORE_FILE, {"profile": {"name": "korarit"}, "settings": {}})


def save_core(data: dict):
    _save_json(CORE_FILE, data)


# ─── conversation messages ────────────────────────────────────────────────────

def save_message(role: str, content: str):
    """บันทึกข้อความสนทนา"""
    messages = _load_json(MESSAGES_FILE, [])
    messages.append({
        "role": role,
        "content": content,
        "ts": time.time(),
        "date": datetime.now().isoformat(timespec="seconds"),
    })
    # เก็บไว้แค่ 200 ข้อความล่าสุด
    if len(messages) > 200:
        messages = messages[-200:]
    _save_json(MESSAGES_FILE, messages)


def build_context(max_msgs: int = 20) -> str:
    """สร้าง context จากข้อความล่าสุด + knowledge"""
    messages = _load_json(MESSAGES_FILE, [])
    recent = messages[-max_msgs:]
    lines = []
    for m in recent:
        prefix = "👤" if m["role"] == "user" else "🤖"
        lines.append(f"{prefix} {m.get('date','')}: {m['content']}")
    context = "\n".join(lines)

    knowledge = _load_json(KNOWLEDGE_FILE, {})
    if knowledge:
        klines = ["=== ความรู้ที่บันทึกไว้ ==="]
        for k, v in list(knowledge.items())[:30]:
            klines.append(f"• {k}: {v}")
        context += "\n" + "\n".join(klines)

    return context or "(ยังไม่มีประวัติ)"


# ─── knowledge base ───────────────────────────────────────────────────────────

def save_knowledge(key: str, value: str):
    """บันทึกความรู้ลง knowledge base"""
    kb = _load_json(KNOWLEDGE_FILE, {})
    kb[key] = value
    _save_json(KNOWLEDGE_FILE, kb)


def delete_knowledge(key: str) -> bool:
    """ลบความรู้ออกจาก knowledge base"""
    kb = _load_json(KNOWLEDGE_FILE, {})
    if key in kb:
        del kb[key]
        _save_json(KNOWLEDGE_FILE, kb)
        return True
    return False


def memory_summary() -> str:
    """สรุปสถิติความจำ"""
    messages  = _load_json(MESSAGES_FILE, [])
    knowledge = _load_json(KNOWLEDGE_FILE, {})
    schedules = _load_json(SCHEDULES_FILE, [])
    lines = [
        f"📝 ข้อความสนทนา: {len(messages)} รายการ",
        f"🧠 Knowledge base: {len(knowledge)} รายการ",
        f"🗓️  กำหนดการ: {len(schedules)} รายการ",
    ]
    if knowledge:
        lines.append("\nความรู้ล่าสุด:")
        for k, v in list(knowledge.items())[:5]:
            snippet = str(v)[:60] + ("…" if len(str(v)) > 60 else "")
            lines.append(f"  • {k}: {snippet}")
    return "\n".join(lines)


def detect_save_trigger(text: str) -> tuple[str | None, str | None]:
    """
    ตรวจว่าข้อความมีคำสั่ง 'จำว่า X คือ Y' หรือ 'บันทึกว่า X คือ Y'
    คืนค่า (key, value) หรือ (None, None)
    """
    import re
    pattern = r"(?:จำว่า|บันทึกว่า|จดว่า)\s+(.+?)\s+(?:คือ|=|:)\s+(.+)"
    m = re.search(pattern, text, re.IGNORECASE)
    if m:
        return m.group(1).strip(), m.group(2).strip()
    return None, None


# ─── schedules ────────────────────────────────────────────────────────────────

def add_schedule(title: str, run_at: float, detail: str = "") -> dict:
    """เพิ่มกำหนดการ"""
    schedules = _load_json(SCHEDULES_FILE, [])
    entry = {
        "id": int(time.time() * 1000),
        "title": title,
        "detail": detail,
        "run_at": run_at,
        "done": False,
        "created": datetime.now().isoformat(timespec="seconds"),
    }
    schedules.append(entry)
    _save_json(SCHEDULES_FILE, schedules)
    return entry


def list_schedules(include_done: bool = False) -> list:
    """แสดงรายการกำหนดการ"""
    schedules = _load_json(SCHEDULES_FILE, [])
    if not include_done:
        schedules = [s for s in schedules if not s.get("done")]
    return sorted(schedules, key=lambda x: x.get("run_at", 0))


def get_due_schedules() -> list:
    """ดึงกำหนดการที่ถึงเวลาแล้ว"""
    now = time.time()
    schedules = _load_json(SCHEDULES_FILE, [])
    return [s for s in schedules if not s.get("done") and s.get("run_at", 0) <= now]


def mark_schedule_done(schedule_id: int) -> bool:
    """ทำเครื่องหมายว่ากำหนดการเสร็จแล้ว"""
    schedules = _load_json(SCHEDULES_FILE, [])
    for s in schedules:
        if s.get("id") == schedule_id:
            s["done"] = True
            s["done_at"] = datetime.now().isoformat(timespec="seconds")
            _save_json(SCHEDULES_FILE, schedules)
            return True
    return False


# ─── session summarisation ────────────────────────────────────────────────────

def summarize_old_sessions(keep_recent: int = 50):
    """
    บีบอัดข้อความเก่า — เก็บ keep_recent ข้อความล่าสุด
    ข้อความเก่าจะถูกสรุปเป็น 1 บรรทัดแล้วลบทิ้ง
    """
    messages = _load_json(MESSAGES_FILE, [])
    if len(messages) <= keep_recent:
        return
    old = messages[:-keep_recent]
    recent = messages[-keep_recent:]
    # สรุปย่อ
    summary_text = f"[ประวัติที่สรุปแล้ว: {len(old)} ข้อความ ถูกบีบอัดเมื่อ {datetime.now().isoformat(timespec='seconds')}]"
    condensed = [{"role": "system", "content": summary_text, "ts": time.time(), "date": datetime.now().isoformat(timespec="seconds")}]
    _save_json(MESSAGES_FILE, condensed + recent)
