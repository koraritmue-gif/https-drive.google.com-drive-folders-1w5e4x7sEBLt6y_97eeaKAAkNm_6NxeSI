# -*- coding: utf-8 -*-
"""
agents/orchestrator.py — ประสานงานระหว่าง agent ต่างๆ ของ JARVIS
"""
import re


class Orchestrator:
    """
    ตัดสินใจว่าจะใช้ agent ไหนในการตอบคำถาม
    - coder  : คำถามเกี่ยวกับโค้ด / โปรแกรม
    - brain  : คำถามทั่วไป
    """

    CODER_KEYWORDS = [
        "โค้ด", "code", "python", "javascript", "function", "def ", "class ",
        "error", "bug", "debug", "compile", "โปรแกรม", "script", "แก้โค้ด",
        "เขียนโค้ด", "เขียน function", "sql", "api", "json", "html", "css",
    ]

    def route(self, text: str) -> str:
        """คืนชื่อ role ที่ควรใช้: 'coder' หรือ 'brain'"""
        lower = text.lower()
        for kw in self.CODER_KEYWORDS:
            if kw.lower() in lower:
                return "coder"
        return "brain"

    def preprocess(self, text: str) -> str:
        """ทำความสะอาดและเตรียม input"""
        text = text.strip()
        # ตัดคำฟุ่มเฟือยนำหน้า
        text = re.sub(r"^(jarvis[,:]?\s*)", "", text, flags=re.IGNORECASE)
        return text

    def handle(self, text: str, think_fn) -> str:
        """
        รับข้อความแล้วเลือก agent และเรียก think_fn(text, role)
        think_fn ควรมี signature: (text: str, role: str) -> str
        """
        cleaned = self.preprocess(text)
        role = self.route(cleaned)
        return think_fn(cleaned, role)
