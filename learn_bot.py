# -*- coding: utf-8 -*-
"""
learn_bot.py — handlers สำหรับฟีเจอร์ "สอน JARVIS"
ใช้ /learn <key> = <value>  เพื่อบันทึกความรู้
ใช้ /forget <key>            เพื่อลบความรู้
"""
from telegram import Update
from telegram.ext import CommandHandler, ContextTypes


async def cmd_learn(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """
    /learn <key> = <value>
    บันทึกความรู้ลง knowledge base
    """
    from memory import save_knowledge

    args_text = " ".join(ctx.args) if ctx.args else ""
    if "=" not in args_text:
        await update.message.reply_text(
            "📚 วิธีใช้: /learn <หัวข้อ> = <เนื้อหา>\n"
            "ตัวอย่าง: /learn วันเกิดโดม = 1 มกราคม 2000"
        )
        return

    key, _, value = args_text.partition("=")
    key   = key.strip()
    value = value.strip()

    if not key or not value:
        await update.message.reply_text("❌ กรุณาระบุ key และ value ให้ครบถ้วน")
        return

    save_knowledge(key, value)
    await update.message.reply_text(f"✅ จำแล้ว!\n🔑 {key}\n📝 {value}")


async def cmd_forget(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """
    /forget <key>
    ลบความรู้ออกจาก knowledge base
    """
    from memory import delete_knowledge

    key = " ".join(ctx.args).strip() if ctx.args else ""
    if not key:
        await update.message.reply_text("❌ กรุณาระบุ key ที่ต้องการลบ\nเช่น: /forget วันเกิดโดม")
        return

    ok = delete_knowledge(key)
    if ok:
        await update.message.reply_text(f"🗑️ ลบ '{key}' ออกจากความจำแล้ว")
    else:
        await update.message.reply_text(f"⚠️ ไม่พบ '{key}' ในความจำ")


def register_learn_handlers(app):
    """ลงทะเบียน handlers ที่เกี่ยวกับการสอน JARVIS"""
    app.add_handler(CommandHandler("learn",  cmd_learn))
    app.add_handler(CommandHandler("forget", cmd_forget))
