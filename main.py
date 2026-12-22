
import os
import logging
import sqlite3
from datetime import datetime

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

# ==================================================
# SOZLAMALAR
# ==================================================

BOT_TOKEN = (
    os.getenv("TELEGRAM_BOT_TOKEN")
    or os.getenv("BOT_TOKEN")
    or os.getenv("TELEGRAM_TOKEN")
    or os.getenv("TOKEN")
)

ADMIN_ID = int(os.getenv("ADMIN_CHAT_ID", "8444511271"))

CARD_NUMBER = os.getenv("UZCARD_NUMBER", "KARTA_RAQAMI")
CARD_HOLDER = os.getenv("CARD_HOLDER", "KARTA EGASI")

GOLD_PRICE = 110
DATABASE = "shop.db"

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
        f'<tg-emoji emoji-id="{emoji_id}">'
        f'{fallback}</tg-emoji>'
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


# ==================================================
# DATABASE
# ==================================================

db = sqlite3.connect(
    DATABASE,
    check_same_thread=False
)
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
            discount INTEGER NOT NULL DEFAULT 0,
            max_uses INTEGER NOT NULL DEFAULT 0,
            used INTEGER DEFAULT 0
        )
    """)

    # Eski database bilan moslashtirish
    columns = [
        row[1]
        for row in db.execute(
            "PRAGMA table_info(promos)"
        ).fetchall()
    ]

    if "discount" not in columns:
        db.execute("""
            ALTER TABLE promos
            ADD COLUMN discount INTEGER NOT NULL DEFAULT 0
        """)

    if "max_uses" not in columns:
        db.execute("""
            ALTER TABLE promos
            ADD COLUMN max_uses INTEGER NOT NULL DEFAULT 0
        """)

    if "used" not in columns:
        db.execute("""
            ALTER TABLE promos
            ADD COLUMN used INTEGER DEFAULT 0
        """)

    db.execute("""
        CREATE TABLE IF NOT EXISTS promo_claims (
            user_id INTEGER NOT NULL,
            code TEXT NOT NULL,
            PRIMARY KEY (user_id, code)
        )
    """)

    promo_list = [
        ("ESPUZ", 5, 20),
        ("01G", 5, 20),
        ("BAXA", 5, 77),
    ]

    for code, discount, maximum in promo_list:
        db.execute("""
            INSERT OR IGNORE INTO promos
            (code, discount, max_uses, used)
            VALUES (?, ?, ?, 0)
        """, (code, discount, maximum))

    # Eski promokodlarning sozlamalarini yangilash
    for code, discount, maximum in promo_list:
        db.execute("""
            UPDATE promos
            SET discount=?, max_uses=?
            WHERE code=?
        """, (discount, maximum, code))

    db.commit()


def create_order(user, order_type, item, quantity, total, promo=None):
    cur = db.execute("""
        INSERT INTO orders (
            user_id, username, order_type,
            item, quantity, total, promo,
            status, created_at
        )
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
        datetime.now().isoformat(),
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


# ==================================================
# PROMOKOD
# ==================================================

def check_promo(user_id, code):
    code = code.upper().strip()

    promo = db.execute(
        "SELECT * FROM promos WHERE code=?",
        (code,)
    ).fetchone()

    if not promo:
        return None, "Promokod topilmadi."

    if promo["used"] >= promo["max_uses"]:
        return None, "Promokoddan foydalanish limiti tugagan."

    claimed = db.execute("""
        SELECT 1 FROM promo_claims
        WHERE user_id=? AND code=?
    """, (user_id, code)).fetchone()

    if claimed:
        return None, "Siz bu promokoddan avval foydalangansiz."

    return promo, None


def use_promo(user_id, code):
    promo, error = check_promo(user_id, code)

    if error:
        return False

    try:
        with db:
            db.execute("""
                INSERT INTO promo_claims (user_id, code)
                VALUES (?, ?)
            """, (user_id, code.upper()))

            cur = db.execute("""
                UPDATE promos
                SET used=used+1
                WHERE code=? AND used<max_uses
            """, (code.upper(),))

            if cur.rowcount != 1:
                raise ValueError("Promokod limiti tugagan.")

        return True

    except (sqlite3.IntegrityError, ValueError):
        return False


# ==================================================
# KLAVIATURALAR
# ==================================================

def main_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "🪙 Gold xarid qilish",
                callback_data="gold"
            )
        ],
        [
            InlineKeyboardButton(
                "〽️ Gold Pass",
                callback_data="passes"
            )
        ],
        [
            InlineKeyboardButton(
                "📞 Admin",
                callback_data="admin"
            )
        ],
    ])


def payment_keyboard(order_id):
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "📸 Chek yuborish",
                callback_data=f"receipt_{order_id}"
            )
        ],
        [
            InlineKeyboardButton(
                "❌ Bekor qilish",
                callback_data=f"cancel_{order_id}"
            )
        ],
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
            ),
        ]
    ])


# ==================================================
# START
# ==================================================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()

    await update.message.reply_text(
        f"🔥 <b>eSPORTSuz GOLD SHOP</b>\n\n"
        f"Botimizga xush kelibsiz!\n\n"
        f"Bu yerdan Gold va Gold Pass xarid qilishingiz mumkin.\n\n"
        f"{DELIVERY} {DELIVERY_TEXT}",
        parse_mode=ParseMode.HTML,
        reply_markup=main_keyboard()
    )


# ==================================================
# GOLD XARID
# ==================================================

async def gold_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    context.user_data.clear()
    context.user_data["step"] = "gold_quantity"

    await query.message.reply_text(
        f"{GOLD} <b>GOLD XARID QILISH</b>\n\n"
        f"1 Gold = {GOLD_PRICE} so‘m\n\n"
        f"Qancha Gold olmoqchisiz?\n"
        f"Masalan: 1000",
        parse_mode=ParseMode.HTML
    )


async def gold_quantity(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        quantity = int(update.message.text.strip())

        if quantity <= 0 or quantity > 1000000:
            raise ValueError

    except ValueError:
        await update.message.reply_text(
            "Gold miqdorini to‘g‘ri kiriting."
        )
        return

    context.user_data["quantity"] = quantity
    context.user_data["total"] = quantity * GOLD_PRICE
    context.user_data["step"] = "promo"

    await update.message.reply_text(
        f"{GOLD} Miqdor: {quantity:,} Gold\n"
        f"Narxi: {quantity * GOLD_PRICE:,} so‘m\n\n"
        f"Promokodingiz bormi?\n"
        f"Bo‘lmasa YO‘Q deb yozing."
    )


async def promo_step(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    code = update.message.text.strip().upper()

    quantity = context.user_data["quantity"]
    total = context.user_data["total"]
    promo_code = None

    if code != "YO‘Q":
        promo, error = check_promo(user.id, code)

        if error:
            await update.message.reply_text(error)
            return

        total = total * (100 - promo["discount"]) // 100
        promo_code = code

    order_id = create_order(
        user,
        "gold",
        "Gold",
        quantity,
        total,
        promo_code
    )

    if promo_code and not use_promo(user.id, promo_code):
        db.execute(
            "DELETE FROM orders WHERE id=?",
            (order_id,)
        )
        db.commit()

        await update.message.reply_text(
            "Promokoddan foydalanib bo‘lmadi. Qaytadan urinib ko‘ring."
        )
        return

    context.user_data.clear()

    await send_payment_details(
        update.message.chat_id,
        context,
        order_id
    )


# ==================================================
# PASS XARID
# ==================================================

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
        "〽️ <b>GOLD PASS BO‘LIMI</b>\n\n"
        "Kerakli xizmatni tanlang:",
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup(buttons)
    )


async def pass_order(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    item = query.data[len("pass_"):]
    price = PASS_PRICES.get(item)

    if price is None:
        return

    order_id = create_order(
        query.from_user,
        "pass",
        item,
        0,
        price
    )

    await send_payment_details(
        query.message.chat_id,
        context,
        order_id
    )


# ==================================================
# TO‘LOV MA’LUMOTLARI
# ==================================================

async def send_payment_details(chat_id, context, order_id):
    order = get_order(order_id)

    if not order:
        return

    if order["order_type"] == "gold":
        item_text = f"{GOLD} Miqdor: {order['quantity']:,} Gold"
    else:
        item_text = f"〽️ Xizmat: {order['item']}"

    await context.bot.send_message(
        chat_id=chat_id,
        text=(
            f"{RECEIPT} <b>BUYURTMA #{order_id}</b>\n\n"
            f"{item_text}\n"
            f"💰 Narx: {order['total']:,} so‘m\n\n"
            f"{PAYMENT} Karta: <code>{CARD_NUMBER}</code>\n"
            f"👤 Karta egasi: {CARD_HOLDER}\n\n"
            f"To‘lovni amalga oshirib, chekni yuboring."
        ),
        parse_mode=ParseMode.HTML,
        reply_markup=payment_keyboard(order_id)
    )


# ==================================================
# CHEK YUBORISH
# ==================================================

async def receipt_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    order_id = int(query.data.split("_")[1])
    order = get_order(order_id)

    if not order or order["user_id"] != query.from_user.id:
        await query.message.reply_text("Buyurtma topilmadi.")
        return

    if order["status"] != "waiting_payment":
        await query.message.reply_text(
            "Bu buyurtma uchun chek qabul qilinmaydi."
        )
        return

    context.user_data.clear()
    context.user_data["step"] = "send_receipt"
    context.user_data["receipt_order"] = order_id

    await query.message.reply_text(
        "📸 To‘lov chekini rasm ko‘rinishida yuboring."
    )


async def photo_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    step = context.user_data.get("step")

    if step == "send_receipt":
        order_id = context.user_data.get("receipt_order")
        order = get_order(order_id)

        if not order or order["user_id"] != user.id:
            await update.message.reply_text("Buyurtma topilmadi.")
            return

        if order["status"] != "waiting_payment":
            await update.message.reply_text(
                "Bu buyurtma uchun chek qabul qilinmaydi."
            )
            return

        set_status(order_id, "payment_review")
        context.user_data.clear()

        caption = (
            f"{RECEIPT} <b>YANGI TO‘LOV CHEKI</b>\n\n"
            f"Buyurtma: #{order_id}\n"
            f"Foydalanuvchi: {user.id}\n"
            f"Username: @{user.username or 'yo‘q'}\n"
            f"Mahsulot: {order['item']}\n"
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

        if order["status"] != "waiting_market":
            await update.message.reply_text(
                "Bu buyurtma uchun skrinshot qabul qilinmaydi."
            )
            return

        set_status(order_id, "waiting_purchase")

        await context.bot.send_photo(
            chat_id=ADMIN_ID,
            photo=update.message.photo[-1].file_id,
            caption=(
                f"📸 MARKET SKRINSHOT\n"
                f"Buyurtma: #{order_id}\n"
                f"Foydalanuvchi: {user.id}"
            ),
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton(
                    "🚀 Yetkazildi",
                    callback_data=f"deliver_{order_id}"
                ),
                InlineKeyboardButton(
                    "❌ Rad etish",
                    callback_data=f"reject_{order_id}"
                ),
            ]])
        )

        context.user_data.clear()

        await update.message.reply_text(
            "Skrinshot adminga yuborildi."
        )
        return

    await update.message.reply_text(
        "Avval kerakli bo‘limni tanlang.",
        reply_markup=main_keyboard()
    )


# ==================================================
# PASS MA’LUMOTLARI
# ==================================================

async def pass_details(update: Update, context: ContextTypes.DEFAULT_TYPE):
    order_id = context.user_data.get("pass_order")
    order = get_order(order_id)

    if not order or order["user_id"] != update.effective_user.id:
        context.user_data.clear()
        await update.message.reply_text("Buyurtma topilmadi.")
        return

    if order["status"] != "waiting_details":
        await update.message.reply_text(
            "Bu buyurtma hozir ma’lumot qabul qilmaydi."
        )
        return

    details = update.message.text.strip()

    await context.bot.send_message(
        ADMIN_ID,
        f"〽️ <b>GOLD PASS MA’LUMOTLARI</b>\n\n"
        f"Buyurtma: #{order_id}\n"
        f"User ID: {update.effective_user.id}\n"
        f"Mahsulot: {order['item']}\n"
        f"Ma’lumot: {details}",
        parse_mode=ParseMode.HTML
    )

    set_status(order_id, "waiting_purchase")
    context.user_data.clear()

    await update.message.reply_text(
        "Ma’lumotlaringiz adminga yuborildi."
    )


# ==================================================
# MATN QABUL QILISH
# ==================================================

async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    step = context.user_data.get("step")

    if step == "gold_quantity":
        await gold_quantity(update, context)

    elif step == "promo":
        await promo_step(update, context)

    elif step == "pass_details":
        await pass_details(update, context)

    else:
        await update.message.reply_text(
            "Kerakli bo‘limni tanlang:",
            reply_markup=main_keyboard()
        )


# ==================================================
# ADMIN
# ==================================================

async def admin_action(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.from_user.id != ADMIN_ID:
        await query.message.reply_text("Sizda admin huquqi yo‘q.")
        return

    action, order_id_text = query.data.split("_", 1)
    order_id = int(order_id_text)

    order = get_order(order_id)

    if not order:
        await query.message.reply_text("Buyurtma topilmadi.")
        return

    if action == "approve":
        if order["status"] != "payment_review":
            await query.message.reply_text(
                "Bu buyurtma to‘lov tekshiruvida emas."
            )
            return

        if order["order_type"] == "gold":
            set_status(order_id, "waiting_market")

            market_gold = order["quantity"]

            await context.bot.send_message(
                order["user_id"],
                f"{CHECK} To‘lov tasdiqlandi!\n\n"
                f"Buyurtma: #{order_id}\n"
                f"Marketdan {market_gold} Gold qiymatidagi "
                f"skin xarid qilish kerak.\n\n"
                f"Xarid skrinshotini yuboring.",
                parse_mode=ParseMode.HTML
            )

            context.user_data.clear()

            await query.message.reply_text(
                "To‘lov tasdiqlandi. Mijozga Market topshirig‘i yuborildi."
            )

        else:
            set_status(order_id, "waiting_details")

            await context.bot.send_message(
                order["user_id"],
                f"{CHECK} To‘lov tasdiqlandi!\n\n"
                f"〽️ {order['item']}\n"
                f"Game ID va nickname ma’lumotlarini yuboring."
            )

            await query.message.reply_text(
                "To‘lov tasdiqlandi."
            )

    elif action == "reject":
        if order["status"] not in (
            "payment_review",
            "waiting_purchase"
        ):
            await query.message.reply_text(
                "Bu buyurtmani rad etib bo‘lmaydi."
            )
            return

        set_status(order_id, "rejected")

        await context.bot.send_message(
            order["user_id"],
            f"{CANCEL} Buyurtma #{order_id} rad etildi.\n"
            f"Yordam uchun admin bilan bog‘laning."
        )

        await query.message.reply_text(
            "Buyurtma rad etildi."
        )

    elif action == "deliver":
        if order["status"] != "waiting_purchase":
            await query.message.reply_text(
                "Bu buyurtma yetkazish holatida emas."
            )
            return

        set_status(order_id, "completed")

        await context.bot.send_message(
            order["user_id"],
            f"{DELIVERY} Buyurtma #{order_id} yetkazildi!\n\n"
            f"Xaridingiz uchun rahmat.",
            parse_mode=ParseMode.HTML
        )

        await query.message.reply_text(
            "Buyurtma yakunlandi."
        )


# ==================================================
# BEKOR QILISH
# ==================================================

async def cancel_order(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    order_id = int(query.data.split("_")[1])
    order = get_order(order_id)

    if not order or order["user_id"] != query.from_user.id:
        await query.message.reply_text("Buyurtma topilmadi.")
        return

    if order["status"] != "waiting_payment":
        await query.message.reply_text(
            "Bu buyurtmani bekor qilib bo‘lmaydi."
        )
        return

    set_status(order_id, "cancelled")

    await query.message.reply_text(
        "Buyurtma bekor qilindi."
    )


async def bekor_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()

    await update.message.reply_text(
        "Amal bekor qilindi.",
        reply_markup=main_keyboard()
    )


# ==================================================
# ADMIN MA’LUMOTI
# ==================================================

async def admin_info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    await query.message.reply_text(
        "Admin: @qzumasnxy\n\n"
        "Takliflar va reklama uchun.\n\n"
        "Muhim eslatma:\n"
        "Gold reklamasi qabul qilinmaydi."
    )


# ==================================================
# CALLBACK
# ==================================================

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

    elif data.startswith("approve_"):
        await admin_action(update, context)

    elif data.startswith("reject_"):
        await admin_action(update, context)

    elif data.startswith("deliver_"):
        await admin_action(update, context)

    elif data.startswith("cancel_"):
        await cancel_order(update, context)


# ==================================================
# XATOLIKLAR
# ==================================================

async def error_handler(update, context):
    logging.exception(
        "Botda xatolik yuz berdi:",
        exc_info=context.error
    )


# ==================================================
# ISHGA TUSHIRISH
# ==================================================

def main():
    if not BOT_TOKEN:
        raise RuntimeError(
            "BOT_TOKEN topilmadi. FadeHost Environment Variables ni tekshiring."
        )

    init_db()

    app = (
        Application.builder()
        .token(BOT_TOKEN)
        .build()
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("bekor", bekor_command))

    app.add_handler(
        CallbackQueryHandler(callback_handler)
    )

    app.add_handler(
        MessageHandler(filters.PHOTO, photo_handler)
    )

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            text_handler
        )
    )

    app.add_error_handler(error_handler)

    logging.info("eSPORTSuz bot ishga tushdi!")

    app.run_polling()


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s"
    )

    main()
