import os
import sqlite3
import logging
from pathlib import Path
from datetime import datetime

from telegram import (
    Update,
    ReplyKeyboardMarkup,
    InlineKeyboardMarkup,
    InlineKeyboardButton
)
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters
)

# ================= SOZLAMALAR =================

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_CHAT_ID", "8444511271"))

UZCARD_NUMBER = os.getenv("UZCARD_NUMBER", "")
CARD_HOLDER = os.getenv("CARD_HOLDER", "")

GOLD_PRICE = 110

DB_FILE = Path(__file__).with_name("shop.db")
PASS_IMAGE = Path(__file__).with_name("IMG_3508.jpeg")

# GitHub'dagi G22 Adam rasmi
G22_IMAGE = (
    "https://raw.githubusercontent.com/"
    "nurmuhammadjonrsnt-commits/Grob7/"
    "7107500cd5121aa1879f9c5e096d353200b3fbfe/"
    "IMG_3542.jpeg"
)

PROMO_CODES = ["ESPUZ", "01G"]

PASS_PRICES = {
    "GOLD PASS": 139999,
    "GOLD PASS+": 229999,
    "+1 LVL": 19000,
    "+10 LVL": 135000,
    "+20 LVL": 259000,
    "+45 LVL": 449000
}

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

logger = logging.getLogger(__name__)


# ================= DATABASE =================

def db():
    con = sqlite3.connect(DB_FILE)
    con.row_factory = sqlite3.Row
    return con


def init_db():
    with db() as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS promos (
                code TEXT PRIMARY KEY,
                max_uses INTEGER NOT NULL,
                used INTEGER NOT NULL DEFAULT 0,
                reserved INTEGER NOT NULL DEFAULT 0
            )
        """)

        con.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                username TEXT,
                kind TEXT NOT NULL,
                item TEXT NOT NULL,
                quantity INTEGER DEFAULT 0,
                original_price INTEGER NOT NULL,
                price INTEGER NOT NULL,
                promo_code TEXT,
                promo_reserved INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                details TEXT
            )
        """)

        con.execute("""
            CREATE TABLE IF NOT EXISTS promo_claims (
                user_id INTEGER NOT NULL,
                code TEXT NOT NULL,
                status TEXT NOT NULL,
                PRIMARY KEY (user_id, code)
            )
        """)

        for code in PROMO_CODES:
            con.execute("""
                INSERT OR IGNORE INTO promos(code, max_uses)
                VALUES (?, 20)
            """, (code,))


def get_order(order_id):
    with db() as con:
        return con.execute(
            "SELECT * FROM orders WHERE id=?",
            (order_id,)
        ).fetchone()


def update_order(order_id, **values):
    if not values:
        return

    columns = ", ".join(f"{key}=?" for key in values)
    params = list(values.values()) + [order_id]

    with db() as con:
        con.execute(
            f"UPDATE orders SET {columns} WHERE id=?",
            params
        )


def create_order(user, kind, item, quantity, original_price, price):
    with db() as con:
        cur = con.execute("""
            INSERT INTO orders (
                user_id, username, kind, item, quantity,
                original_price, price, status, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            user.id,
            user.username or "",
            kind,
            item,
            quantity,
            original_price,
            price,
            "awaiting_receipt",
            datetime.now().isoformat(timespec="seconds")
        ))

        return cur.lastrowid


def reserve_promo(code, user_id):
    with db() as con:
        con.execute("BEGIN IMMEDIATE")

        promo = con.execute(
            "SELECT * FROM promos WHERE code=?",
            (code,)
        ).fetchone()

        if not promo:
            return "invalid"

        previous = con.execute("""
            SELECT * FROM promo_claims
            WHERE user_id=? AND code=?
        """, (user_id, code)).fetchone()

        if previous:
            return "already_used"

        if promo["used"] + promo["reserved"] >= promo["max_uses"]:
            return "finished"

        con.execute("""
            INSERT INTO promo_claims(user_id, code, status)
            VALUES (?, ?, 'reserved')
        """, (user_id, code))

        con.execute("""
            UPDATE promos SET reserved=reserved+1
            WHERE code=?
        """, (code,))

        return "ok"


def set_order_promo(order_id, code):
    with db() as con:
        con.execute("""
            UPDATE orders
            SET promo_code=?, promo_reserved=1
            WHERE id=?
        """, (code, order_id))


def release_promo(order_id):
    with db() as con:
        order = con.execute(
            "SELECT * FROM orders WHERE id=?",
            (order_id,)
        ).fetchone()

        if not order:
            return

        if order["promo_reserved"] and order["promo_code"]:
            con.execute("""
                UPDATE promos
                SET reserved=MAX(0, reserved-1)
                WHERE code=?
            """, (order["promo_code"],))

            con.execute("""
                DELETE FROM promo_claims
                WHERE user_id=? AND code=? AND status='reserved'
            """, (order["user_id"], order["promo_code"]))

            con.execute("""
                UPDATE orders SET promo_reserved=0
                WHERE id=?
            """, (order_id,))


def complete_promo(order_id):
    with db() as con:
        order = con.execute(
            "SELECT * FROM orders WHERE id=?",
            (order_id,)
        ).fetchone()

        if not order:
            return

        if order["promo_reserved"] and order["promo_code"]:
            con.execute("""
                UPDATE promos
                SET reserved=MAX(0, reserved-1),
                    used=used+1
                WHERE code=?
            """, (order["promo_code"],))

            con.execute("""
                UPDATE promo_claims
                SET status='completed'
                WHERE user_id=? AND code=?
            """, (order["user_id"], order["promo_code"]))

            con.execute("""
                UPDATE orders SET promo_reserved=0
                WHERE id=?
            """, (order_id,))


# ================= MENYU =================

MAIN_MENU = ReplyKeyboardMarkup(
    [
        ["🪙 Gold xarid qilish"],
        ["🎟️ Gold Pass sotib olish"]
    ],
    resize_keyboard=True,
    is_persistent=True
)


def money(value):
    return f"{int(value):,}".replace(",", " ")


def order_keyboard(order_id):
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "🎟 Promokod kiritish",
                callback_data=f"promo:{order_id}"
            )
        ],
        [
            InlineKeyboardButton(
                "💳 To'lov qilish",
                callback_data=f"pay:{order_id}"
            )
        ],
        [
            InlineKeyboardButton(
                "❌ Bekor qilish",
                callback_data=f"cancel:{order_id}"
            )
        ]
    ])


def admin_payment_keyboard(order_id):
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "✅ Tasdiqlash",
                callback_data=f"approve:{order_id}"
            ),
            InlineKeyboardButton(
                "❌ Rad etish",
                callback_data=f"reject:{order_id}"
            )
        ]
    ])


def admin_market_keyboard(order_id):
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "❌ Feyk",
                callback_data=f"fake:{order_id}"
            ),
            InlineKeyboardButton(
                "📤 Skinni yuborish",
                callback_data=f"deliver:{order_id}"
            )
        ]
    ])


# ================= START =================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()

    await update.message.reply_text(
        "💎 STANDOFF 2 GOLD SHOP 💎\n\n"
        "Assalomu alaykum! Botimizga xush kelibsiz! 👋\n\n"
        "🪙 Bu yerda Standoff 2 Gold va Gold Pass xarid qilishingiz mumkin.\n\n"
        "⚡ Tezkor buyurtma\n"
        "💰 Qulay narxlar\n"
        "✅ Ishonchli xizmat\n\n"
        "👇 Xarid qilish uchun quyidagi tugmalardan birini tanlang.\n\n"
        "🆘 Yordam: @Nurmuhammad_33",
        reply_markup=MAIN_MENU
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🆘 YORDAM\n\n"
        "Savollaringiz bo'lsa, admin bilan bog'laning:\n"
        "@Nurmuhammad_33",
        reply_markup=MAIN_MENU
    )


# ================= GOLD =================

async def gold_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    context.user_data["state"] = "gold_quantity"

    await update.message.reply_text(
        "🪙 GOLD XARID QILISH\n\n"
        f"1 Gold = {GOLD_PRICE} so'm\n\n"
        "Qancha Gold olmoqchisiz?\n"
        "Gold miqdorini raqam bilan yuboring."
    )


async def create_gold_order(update, context, quantity):
    if quantity <= 0 or quantity > 1000000:
        await update.message.reply_text(
            "❌ Gold miqdorini to'g'ri kiriting."
        )
        return

    original = quantity * GOLD_PRICE

    order_id = create_order(
        update.effective_user,
        "gold",
        f"{quantity} Gold",
        quantity,
        original,
        original
    )

    context.user_data.clear()
    order = get_order(order_id)

    await show_order_summary(update.message, order)


async def show_order_summary(message, order):
    promo_text = ""

    if order["promo_code"]:
        promo_text = (
            f"\n🎟 Promokod qo'llandi"
            f"\n🎉 Chegirma: 5%"
        )

    await message.reply_text(
        f"🧾 BUYURTMA #{order['id']}\n\n"
        f"🪙 Gold: {order['quantity']} G\n"
        f"💵 Asl narx: {money(order['original_price'])} so'm"
        f"{promo_text}\n\n"
        f"💰 To'lov: {money(order['price'])} so'm",
        reply_markup=order_keyboard(order["id"])
    )
