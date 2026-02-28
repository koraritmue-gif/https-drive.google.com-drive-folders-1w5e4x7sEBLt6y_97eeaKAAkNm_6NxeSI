# -*- coding: utf-8 -*-
import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import os
import subprocess
import asyncio
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import (
    ApplicationBuilder, CommandHandler,
    MessageHandler, ContextTypes, filters
)
from memory import (
    save_message, save_knowledge, delete_knowledge, memory_summary,
    build_context, detect_save_trigger, load_core, add_schedule,
    list_schedules, get_due_schedules, mark_schedule_done, summarize_old_sessions
)
import ollama
from agents.orchestrator import Orchestrator
from learn_bot import register_learn_handlers

orchestrator = Orchestrator()

load_dotenv()
TOKEN    = os.getenv("TELEGRAM_TOKEN")
OWNER_ID = int(os.getenv("TELEGRAM_OWNER_ID", "0"))

MODELS = {
    "brain": "qwen2.5:14b",
    "coder": "deepseek-r1:7b",
}


def is_owner(update: Update) -> bool:
    if OWNER_ID == 0:
        return True
    return update.effective_user.id == OWNER_ID


def run_cmd(cmd):
    try:
        env = {**os.environ, "LANG": "C", "LC_ALL": "C"}
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=30, env=env)
        return (r.stdout or r.stderr or "OK").strip()
    except Exception as e:
        return f"ERROR: {e}"


def think(text, role="brain"):
    context = build_context()
    system = (
        "คุณคือ JARVIS ผู้ช่วย AI ของ korarit\n"
        "ตอบภาษาไทย กระชับ ตรงประเด็น\n"
        "ถ้าไม่รู้ให้บอกตรงๆ ห้ามแต่งข้อมูล\n\n"
        "=== ความจำ ===\n" + context + "\n=============="
    )
    res = ollama.chat(
        model=MODELS[role],
        messages=[
            {"role": "system", "content": system},
            {"role": "user",   "content": text}
        ],
        options={
            "num_ctx": 2048,
            "num_predict": 768,
            "temperature": 0.7
        }
    )
    answer = res["message"]["content"]
    try:
        from agents.self_review import log_error
        not_know  = ["ไม่รู้", "ไม่ทราบ", "ไม่แน่ใจ", "ไม่สามารถ", "ไม่มีข้อมูล"]
        real_time = ["อากาศ", "ราคา", "ข่าว", "วันนี้", "ตอนนี้", "ล่าสุด", "หุ้น"]
        if any(w in answer for w in not_know) or any(w in text for w in real_time):
            error_type = "realtime_topic" if any(w in text for w in real_time) else "unknown_topic"
            log_error(question=text, answer=answer, error_type=error_type, detail="auto-log")
    except Exception:
        pass
    return answer


# ─── command handlers ─────────────────────────────────────────────────────────

async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    core = load_core()
    name = core.get("profile", {}).get("name", "korarit")
    msg = (
        f"👋 สวัสดีครับ คุณ {name}\n"
        "JARVIS พร้อมแล้ว\n\n"
        "/status  — สถานะระบบ\n"
        "/memory  — สรุปความจำ\n"
        "/run     — รันคำสั่ง shell\n"
        "/learn   — สอน JARVIS\n"
        "/forget  — ลืมสิ่งที่สอน\n"
        "/sched   — ดูกำหนดการ\n"
        "/errors  — ดูข้อผิดพลาด\n"
    )
    await update.message.reply_text(msg)


async def cmd_status(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    uptime  = run_cmd("uptime -p 2>/dev/null || uptime")
    disk    = run_cmd("df -h / | tail -1 | awk '{print $3\"/\"$2\" used (\"$5\")\"}'")
    mem     = run_cmd("free -h | awk '/^Mem/{print $3\"/\"$2}'")
    models  = run_cmd("ollama list 2>/dev/null | head -6 || echo 'ollama ไม่พร้อม'")
    msg = (
        "🖥️ **สถานะระบบ**\n"
        f"⏱️ Uptime : {uptime}\n"
        f"💾 Disk   : {disk}\n"
        f"🧠 Memory : {mem}\n\n"
        f"🤖 Models :\n```\n{models}\n```"
    )
    await update.message.reply_text(msg, parse_mode="Markdown")


async def cmd_memory(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    summarize_old_sessions()
    summary = memory_summary()
    await update.message.reply_text(f"🧠 **ความจำของ JARVIS**\n\n{summary}", parse_mode="Markdown")


async def cmd_run(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    cmd = " ".join(ctx.args) if ctx.args else ""
    if not cmd:
        await update.message.reply_text("❌ ระบุคำสั่งด้วย เช่น: /run ls -la")
        return
    await update.message.reply_text(f"⚙️ รัน: `{cmd}`", parse_mode="Markdown")
    result = run_cmd(cmd)
    # จำกัดความยาว
    if len(result) > 3800:
        result = result[:3800] + "\n…(ตัดออก)"
    await update.message.reply_text(f"```\n{result}\n```", parse_mode="Markdown")


async def cmd_sched(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    pending = list_schedules()
    if not pending:
        await update.message.reply_text("📅 ไม่มีกำหนดการที่รอดำเนินการ")
        return
    from datetime import datetime
    lines = ["📅 **กำหนดการ**"]
    for s in pending[:10]:
        dt = datetime.fromtimestamp(s["run_at"]).strftime("%d/%m %H:%M")
        lines.append(f"• [{dt}] {s['title']}")
    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


async def cmd_errors(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    from agents.self_review import get_error_summary
    summary = get_error_summary()
    await update.message.reply_text(f"🔍 **ข้อผิดพลาด**\n\n{summary}", parse_mode="Markdown")


# ─── message handler ──────────────────────────────────────────────────────────

async def on_message(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    text = update.message.text or ""
    if not text:
        return

    save_message("user", text)

    # ตรวจสอบ trigger บันทึกความรู้ inline
    key, value = detect_save_trigger(text)
    if key and value:
        save_knowledge(key, value)
        await update.message.reply_text(f"✅ จำแล้ว: {key} = {value}")
        save_message("assistant", f"จำแล้ว: {key} = {value}")
        return

    await update.message.reply_text("💭 กำลังคิด…")
    try:
        answer = await asyncio.get_event_loop().run_in_executor(
            None, lambda: orchestrator.handle(text, think)
        )
    except Exception as e:
        answer = f"❌ เกิดข้อผิดพลาด: {e}"

    save_message("assistant", answer)
    # จำกัดความยาวข้อความ Telegram
    if len(answer) > 4000:
        answer = answer[:4000] + "\n…(ตัดออก)"
    await update.message.reply_text(answer)


# ─── schedule checker ─────────────────────────────────────────────────────────

async def check_schedules(ctx: ContextTypes.DEFAULT_TYPE):
    """ตรวจกำหนดการที่ถึงเวลาแล้วส่งแจ้งเตือน"""
    if OWNER_ID == 0:
        return
    due = get_due_schedules()
    for s in due:
        try:
            await ctx.bot.send_message(
                chat_id=OWNER_ID,
                text=f"⏰ ถึงเวลาแล้ว!\n📌 {s['title']}\n{s.get('detail', '')}"
            )
            mark_schedule_done(s["id"])
        except Exception:
            pass


# ─── main ─────────────────────────────────────────────────────────────────────

def main():
    if not TOKEN:
        raise ValueError("กรุณาตั้งค่า TELEGRAM_TOKEN ใน .env")

    app = ApplicationBuilder().token(TOKEN).build()

    # คำสั่งหลัก
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("status", cmd_status))
    app.add_handler(CommandHandler("memory", cmd_memory))
    app.add_handler(CommandHandler("run", cmd_run))
    app.add_handler(CommandHandler("sched", cmd_sched))
    app.add_handler(CommandHandler("errors", cmd_errors))

    # learn / forget
    register_learn_handlers(app)

    # ข้อความทั่วไป
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_message))

    # ตรวจกำหนดการทุก 60 วินาที
    app.job_queue.run_repeating(check_schedules, interval=60, first=10)

    print("🤖 JARVIS เริ่มทำงานแล้ว…")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
