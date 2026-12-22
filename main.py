
import os
import sqlite3
import logging
from datetime import datetime

from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup
)
from telegram.constants import ParseMode
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    CallbackQueryHandler, ContextTypes, filters
)

# ================= SOZLAMALAR =================

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
ADMIN_ID = int(os.getenv("ADMIN_CHAT_ID", "8444511271"))

UZCARD_NUMBER = os.getenv("UZCARD_NUMBER", "KARTA_RAQAMI")
CARD_HOLDER = os.getenv("CARD_HOLDER", "KARTA EGASI")

GOLD_PRICE = 110
DELIVERY_TEXT = "Gold 24 soat ichida hisobingizga tushadi."

PASS_PRICES = {
    "GOLD PASS": 139999,
    "GOLD PASS+": 229999,
    "+1 LVL": 19000,
    "+10 LVL": 135000,
    "+20 LVL": 259000,
    "+45 LVL": 449000,
}

EMOJI = {
    "fire": ("5424972470023104089", "🔥"),
    "gold": ("5391043405205759499", "💰"),
    "check": ("5206607081334906820", "✔️"),
    "promo": ("5285423837205260312", "🎟️"),
    "message": ("5253742260054409879", "✉️"),
    "pass": ("5474447332177104472", "〽️"),
    "payment": ("4967518033061872209", "💳"),
    "wait": ("5451732530048802485", "⏳"),
    "delivery": ("5188481279963715781", "🚀"),
    "cancel": ("5465665476971471368", "❌"),
    "receipt": ("5444856076954520455", "🧾"),
}

def e(name):
    emoji_id, fallback = EMOJI[name]
    return (
        f'<tg-emoji emoji-id="{emoji_id}">{fallback}</tg-emoji>'
    )

GOLD = e("gold")
RECEIPT = e("receipt")
CHECK = e("check")
WAIT = e("wait")
PAYMENT = e("payment")
PASS = e("pass")
CANCEL = e("cancel")
DELIVERY = e("delivery")
PROMO = e("promo")

# ================= DATABASE =================

db = sqlite3.connect("shop.db", check_same_thread=False)
db.row_factory = sqlite3.Row

def init_db():
    db.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            username TEXT,
            order_type TEXT NOT NULL,
            item TEXT NOT NULL,
            quantity INTEGER DEFAULT 0,
            total INTEGER NOT NULL,
            promo TEXT,
            status TEXT NOT NULL,
            created_at TEXT
        )
    """)

    db.execute("""
        CREATE TABLE IF NOT EXISTS promos (
            code TEXT PRIMARY KEY,
            discount INTEGER NOT NULL,
            max_uses INTEGER NOT NULL,
            used INTEGER DEFAULT 0
        )
    """)

    db.execute("""
        CREATE TABLE IF NOT EXISTS promo_claims (
            user_id INTEGER NOT NULL,
            code TEXT NOT NULL,
            PRIMARY KEY (user_id, code)
        )
    """)

    promos = [
        ("ESPUZ", 5, 20),
        ("01G", 5, 20),
        ("BAXA", 5, 77),
    ]

    for code, discount, maximum in promos:
        db.execute("""
            INSERT OR IGNORE INTO promos
            (code, discount, max_uses)
            VALUES (?, ?, ?)
        """, (code, discount, maximum))

    db.commit()

def create_order(user, order_type, item, quantity, total, promo=None):
    cur = db.execute("""
        INSERT INTO orders
        (user_id, username, order_type, item, quantity,
         total, promo, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        user.id,
        user.username or "",
        order_type,
        item,
        quantity,
        total,
        promo,
        "waiting_payment",
        datetime.now().isoformat()
    ))
    db.commit()
    return cur.lastrowid

def get_order(order_id):
    return db.execute(
        "SELECT * FROM orders WHERE id=?",
        (order_id,)
    ).fetchone()

def set_status(order_id, status):
    db.execute(
        "UPDATE orders SET status=? WHERE id=?",
        (status, order_id)
    )
    db.commit()

# ================= PROMOKOD =================

def check_promo(user_id, code):
    code = code.upper().strip()

    promo = db.execute(
        "SELECT * FROM promos WHERE code=?",
        (code,)
    ).fetchone()

    if not promo:
        return None, "Promokod topilmadi."

    if promo["used"] >= promo["max_uses"]:
        return None, "Bu promokoddan foydalanish limiti tugagan."

    claimed = db.execute("""
        SELECT 1 FROM promo_claims
        WHERE user_id=? AND code=?
    """, (user_id, code)).fetchone()

    if claimed:
        return None, "Siz bu promokoddan avval foydalangansiz."

    return promo, None

def use_promo(user_id, code):
    code = code.upper().strip()

    promo, error = check_promo(user_id, code)
    if error:
        return False

    db.execute("""
        INSERT INTO promo_claims (user_id, code)
        VALUES (?, ?)
    """, (user_id, code))

    db.execute("""
        UPDATE promos SET used=used+1
        WHERE code=? AND used<max_uses
    """, (code,))

    db.commit()
    return True

# ================= KLAVIATURALAR =================

def main_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🪙 Gold xarid qilish", callback_data="gold")],
        [InlineKeyboardButton("〽️ Gold Pass", callback_data="passes")],
        [InlineKeyboardButton("📞 Admin", callback_data="admin")],
    ])

def payment_keyboard(order_id):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(
            "✅ To‘lov chekini yuborish",
            callback_data=f"receipt_{order_id}"
        )],
        [InlineKeyboardButton(
            "❌ Bekor qilish",
            callback_data=f"cancel_{order_id}"
        )]
    ])

def admin_keyboard(order_id):
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "✅ Tasdiqlash",
                callback_data=f"approve_{order_id}"
            ),
            InlineKeyboardButton(
                "❌ Rad etish",
                callback_data=f"reject_{order_id}"
            )
        ]
    ])

# ================= /START =================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()

    await update.message.reply_text(
        f"🔥 <b>eSPORTSuz GOLD SHOP</b>\n\n"
        f"Xush kelibsiz!\n"
        f"Botimiz orqali Gold va Gold Pass xarid qilishingiz mumkin.\n\n"
        f"{DELIVERY} {DELIVERY_TEXT}",
        parse_mode=ParseMode.HTML,
        reply_markup=main_keyboard()
    )

# ================= GOLD BUYURTMA =================

async def gold_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    context.user_data["step"] = "gold_quantity"

    await query.message.reply_text(
        f"{GOLD} <b>Gold xarid qilish</b>\n\n"
        f"1 Gold = {GOLD_PRICE} so‘m\n\n"
        f"Qancha Gold olmoqchisiz?\n\n"
        f"Masalan: 1000",
        parse_mode=ParseMode.HTML
    )

async def create_gold_order(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()

    try:
        quantity = int(text)
        if quantity < 1 or quantity > 1000000:
            raise ValueError
    except ValueError:
        await update.message.reply_text("Iltimos, Gold miqdorini raqam bilan kiriting.")
        return

    total = quantity * GOLD_PRICE

    context.user_data["pending_quantity"] = quantity
    context.user_data["pending_total"] = total
    context.user_data["step"] = "promo"

    await update.message.reply_text(
        f"{GOLD} Miqdor: {quantity:,} Gold\n"
        f"Narxi: {total:,} so‘m\n\n"
        f"Promokodingiz bormi?\n"
        f"Bo‘lmasa <b>YO‘Q</b> deb yozing.",
        parse_mode=ParseMode.HTML
    )

async def promo_step(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    code = update.message.text.strip().upper()

    quantity = context.user_data["pending_quantity"]
    total = context.user_data["pending_total"]
    promo_code = None

    if code != "YO‘Q":
        promo, error = check_promo(user.id, code)

        if error:
            await update.message.reply_text(error)
            return

        total = int(total * (100 - promo["discount"]) / 100)
        promo_code = code

        if not use_promo(user.id, code):
            await update.message.reply_text("Promokoddan foydalanib bo‘lmadi. Qayta urinib ko‘ring.")
            return

    order_id = create_order(
        user, "gold", "Gold", quantity, total, promo_code
    )

    context.user_data.clear()

    await update.message.reply_text(
        f"{RECEIPT} <b>BUYURTMA #{order_id}</b>\n\n"
        f"{GOLD} Miqdor: {quantity:,} Gold\n"
        f"💰 Narx: {total:,} so‘m\n\n"
        f"{PAYMENT} Karta: <code>{UZCARD_NUMBER}</code>\n"
        f"👤 Karta egasi: {CARD_HOLDER}\n\n"
        f"To‘lovni amalga oshirib, chekni yuboring.",
        parse_mode=ParseMode.HTML,
        reply_markup=payment_keyboard(order_id)
    )

# ================= GOLD PASS =================

async def passes_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    buttons = []
    for name, price in PASS_PRICES.items():
        buttons.append([
            InlineKeyboardButton(
                f"{name} — {price:,} so‘m",
                callback_data=f"pass_{name}"
            )
        ])

    await query.message.reply_text(
        "〽️ <b>GOLD PASS BO‘LIMI</b>\n\nKerakli xizmatni tanlang:",
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup(buttons)
    )

async def pass_order(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    item = query.data.replace("pass_", "", 1)
    price = PASS_PRICES.get(item)

    if price is None:
        return

    order_id = create_order(
        query.from_user, "pass", item, 0, price
    )

    await query.message.reply_text(
        f"{RECEIPT} <b>BUYURTMA #{order_id}</b>\n\n"
        f"〽️ Xizmat: {item}\n"
        f"💰 Narx: {price:,} so‘m\n\n"
        f"{PAYMENT} Karta: <code>{UZCARD_NUMBER}</code>\n"
        f"👤 Karta egasi: {CARD_HOLDER}\n\n"
        f"To‘lovni amalga oshirib, chekni yuboring.",
        parse_mode=ParseMode.HTML,
        reply_markup=payment_keyboard(order_id)
    )

# ================= CHEK QABUL QILISH =================

async def receipt_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    order_id = int(query.data.split("_")[1])
    order = get_order(order_id)

    if not order or order["user_id"] != query.from_user.id:
        await query.message.reply_text("Buyurtma topilmadi.")
        return

    if order["status"] != "waiting_payment":
        await query.message.reply_text("Bu buyurtma uchun chek qabul qilinmaydi.")
        return

    context.user_data["step"] = "send_receipt"
    context.user_data["receipt_order"] = order_id

    await query.message.reply_text("📸 To‘lov chekini rasm ko‘rinishida yuboring.")

async def photo_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    step = context.user_data.get("step")

    if step == "send_receipt":
        order_id = context.user_data.get("receipt_order")
        order = get_order(order_id)

        if not order or order["user_id"] != user.id:
            await update.message.reply_text("Buyurtma topilmadi.")
            return

        set_status(order_id, "payment_review")
        context.user_data.clear()

        caption = (
            f"{RECEIPT} <b>YANGI TO‘LOV CHEKI</b>\n\n"
            f"Buyurtma: #{order_id}\n"
            f"Foydalanuvchi: {user.id}\n"
            f"Username: @{user.username or 'yo‘q'}\n"
            f"Buyurtma: {order['item']}\n"
            f"Summa: {order['total']:,} so‘m"
        )

        await context.bot.send_photo(
            chat_id=ADMIN_ID,
            photo=update.message.photo[-1].file_id,
            caption=caption,
            parse_mode=ParseMode.HTML,
            reply_markup=admin_keyboard(order_id)
        )

        await update.message.reply_text(
            f"{WAIT} Chekingiz adminga yuborildi. Tekshiruvni kuting."
        )
        return

    if step == "market_screenshot":
        order_id = context.user_data.get("market_order")
        order = get_order(order_id)

        if not order or order["user_id"] != user.id:
            await update.message.reply_text("Buyurtma topilmadi.")
            return

        set_status(order_id, "waiting_purchase")

        await context.bot.send_photo(
            chat_id=ADMIN_ID,
            photo=update.message.photo[-1].file_id,
            caption=f"📸 MARKET SKRINSHOT\nBuyurtma: #{order_id}\nUser: {user.id}",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton(
                    "🚀 Yetkazildi",
                    callback_data=f"deliver_{order_id}"
                ),
                InlineKeyboardButton(
                    "❌ Rad etish",
                    callback_data=f"reject_{order_id}"
                )
            ]])
        )

        context.user_data.clear()
        await update.message.reply_text("Skrinshot adminga yuborildi.")
        return

    if step == "pass_details":
        order_id = context.user_data.get("pass_order")
        order = get_order(order_id)

        if not order or order["user_id"] != user.id:
            await update.message.reply_text("Buyurtma topilmadi.")
            return

        await update.message.reply_text(
            "Gold Pass uchun Game ID va nickname ma’lumotlarini matn ko‘rinishida yuboring."
        )
        return

    await update.message.reply_text("Rasm qabul qilindi.")

# ================= MATN QABUL QILISH =================

async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    step = context.user_data.get("step")

    if step == "gold_quantity":
        await create_gold_order(update, context)
        return

    if step == "promo":
        await promo_step(update, context)
        return

    if step == "pass_details":
        order_id = context.user_data.get("pass_order")
        order = get_order(order_id)

        if order:
            await context.bot.send_message(
                ADMIN_ID,
                f"〽️ PASS MA’LUMOTLARI\n"
                f"Buyurtma: #{order_id}\n"
                f"User: {update.effective_user.id}\n"
                f"Ma’lumot: {update.message.text}"
            )
            set_status(order_id, "waiting_purchase")

        context.user_data.clear()
        await update.message.reply_text("Ma’lumotlar adminga yuborildi.")
        return

    await update.message.reply_text(
        "Kerakli bo‘limni tanlang:",
        reply_markup=main_keyboard()
    )

# ================= ADMIN AMALLARI =================

async def admin_action(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.from_user.id != ADMIN_ID:
        await query.message.reply_text("Sizda admin huquqi yo‘q.")
        return

    action, order_id = query.data.split("_", 1)
    order_id = int(order_id)
    order = get_order(order_id)

    if not order:
        await query.message.reply_text("Buyurtma topilmadi.")
        return

    if action == "approve":
        if order["status"] != "payment_review":
            await query.message.reply_text("Bu buyurtma tekshiruv holatida emas.")
            return

        if order["order_type"] == "gold":
            set_status(order_id, "waiting_market")

            market_gold = int(order["quantity"] * 1.25 + 0.33)

            await context.bot.send_message(
                order["user_id"],
                f"{CHECK} To‘lov tasdiqlandi!\n\n"
                f"{GOLD} Buyurtma: #{order_id}\n"
                f"Marketdan {market_gold} Gold qiymatidagi "
                f"{'skin' if market_gold == 1 else 'skinlar'} xarid qiling.\n\n"
                f"Xarid skrinshotini shu yerga yuboring.",
                parse_mode=ParseMode.HTML
            )

            await context.bot.send_message(
                order["user_id"],
                "Market skrinshotini yuborish uchun rasm jo‘nating."
            )

        else:
            set_status(order_id, "waiting_purchase")

            await context.bot.send_message(
                order["user_id"],
                f"{CHECK} To‘lov tasdiqlandi!\n\n"
                f"〽️ {order['item']} buyurtmangiz qabul qilindi.\n"
                f"Game ID va nickname ma’lumotlarini yuboring."
            )

            # Keyingi matnli ma'lumotni qabul qilish uchun
            # foydalanuvchi kontekstini alohida belgilash kerak.
            # Quyidagi holat matn handlerida tekshiriladi.

        await query.message.reply_text("To‘lov tasdiqlandi.")

    elif action == "reject":
        set_status(order_id, "rejected")

        await context.bot.send_message(
            order["user_id"],
            f"{CANCEL} Buyurtma #{order_id} rad etildi. "
            f"Yordam uchun admin bilan bog‘laning.",
            parse_mode=ParseMode.HTML
        )

        await query.message.reply_text("Buyurtma rad etildi.")

    elif action == "deliver":
        set_status(order_id, "completed")

        await context.bot.send_message(
            order["user_id"],
            f"{DELIVERY} Buyurtma #{order_id} yetkazildi. "
            f"Xaridingiz uchun rahmat!",
            parse_mode=ParseMode.HTML
        )

        await query.message.reply_text("Buyurtma yakunlandi.")

# ================= BEKOR QILISH =================

async def cancel_order(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    order_id = int(query.data.split("_")[1])
    order = get_order(order_id)

    if not order or order["user_id"] != query.from_user.id:
        await query.message.reply_text("Buyurtma topilmadi.")
        return

    if order["status"] != "waiting_payment":
        await query.message.reply_text("Bu buyurtmani bekor qilib bo‘lmaydi.")
        return

    set_status(order_id, "cancelled")
    await query.message.reply_text("Buyurtma bekor qilindi.")

async def bekor_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text(
        "Amal bekor qilindi.",
        reply_markup=main_keyboard()
    )

# ================= ADMIN TUGMASI =================

async def admin_info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    await query.message.reply_text(
        "Admin: @qzumasnxy\n"
        "Takliflar va reklama uchun.\n\n"
        "Muhim eslatma: Gold reklamasi qabul qilinmaydi."
    )

# ================= CALLBACK =================

async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    data = update.callback_query.data

    if data == "gold":
        await gold_start(update, context)

    elif data == "passes":
        await passes_start(update, context)

    elif data == "admin":
        await admin_info(update, context)

    elif data.startswith("pass_"):
        await pass_order(update, context)

    elif data.startswith("receipt_"):
        await receipt_button(update, context)

    elif data.startswith("approve_") or data.startswith("reject_") or data.startswith("deliver_"):
        await admin_action(update, context)

    elif data.startswith("cancel_"):
        await cancel_order(update, context)

# ================= ISHGA TUSHIRISH =================

def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN Environment Variables ichida kiritilmagan.")

    init_db()

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("bekor", bekor_command))

    app.add_handler(CallbackQueryHandler(callback_handler))

    app.add_handler(MessageHandler(
        filters.PHOTO, photo_handler
    ))

    app.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND, text_handler
    ))

    print("eSPORTSuz bot ishga tushdi!")
    app.run_polling()

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
