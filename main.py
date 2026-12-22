
import os
import sqlite3
import logging
import html
from pathlib import Path
from datetime import datetime

from telegram import (
    Update,
    ReplyKeyboardMarkup,
    InlineKeyboardMarkup,
    InlineKeyboardButton
)
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    Defaults,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters
)

# ==================================================
# SOZLAMALAR
# ==================================================

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_CHAT_ID", "8444511271"))

UZCARD_NUMBER = os.getenv("UZCARD_NUMBER", "")
CARD_HOLDER = os.getenv("CARD_HOLDER", "")

GOLD_PRICE = 110

DB_FILE = Path(__file__).with_name("shop.db")
PASS_IMAGE = Path(__file__).with_name("IMG_3508.jpeg")

G22_IMAGE = (
    "https://raw.githubusercontent.com/"
    "nurmuhammadjonrsnt-commits/Grob7/"
    "7107500cd5121aa1879f9c5e096d353200b3fbfe/"
    "IMG_3542.jpeg"
)

PROMO_LIMITS = {
    "ESPUZ": 20,
    "01G": 20,
    "BAXA": 77
}

PROMO_CODES = list(PROMO_LIMITS.keys())
PROMO_DISCOUNT = 5

PASS_PRICES = {
    "GOLD PASS": 139999,
    "GOLD PASS+": 229999,
    "+1 LVL": 19000,
    "+10 LVL": 135000,
    "+20 LVL": 259000,
    "+45 LVL": 449000
}

# ==================================================
# PREMIUM CUSTOM EMOJI ID'LARI
# ==================================================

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
    "cancel": ("5465665476971471368", "❌")
}


def e(name):
    emoji_id, fallback = EMOJI[name]
    return f'<tg-emoji emoji-id="{emoji_id}">{fallback}</tg-emoji>'


GOLD = e("gold")
CHECK = e("check")
PROMO = e("promo")
PASS = e("pass")
PAYMENT = e("payment")
WAIT = e("wait")
DELIVERY = e("delivery")
CANCEL = e("cancel")
FIRE = e("fire")
MESSAGE = e("message")

# ==================================================
# LOGGING
# ==================================================

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

logger = logging.getLogger(__name__)


# ==================================================
# DATABASE
# ==================================================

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

        con.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
        """)

        for code, max_uses in PROMO_LIMITS.items():
            con.execute("""
                INSERT INTO promos(code, max_uses)
                VALUES (?, ?)
                ON CONFLICT(code) DO UPDATE SET
                    max_uses=excluded.max_uses
            """, (code, max_uses))


def get_setting(key):
    with db() as con:
        result = con.execute(
            "SELECT value FROM settings WHERE key=?",
            (key,)
        ).fetchone()

    return result["value"] if result else None


def set_setting(key, value):
    with db() as con:
        con.execute("""
            INSERT INTO settings(key, value)
            VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value=excluded.value
        """, (key, value))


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


# ==================================================
# PROMOKOD TIZIMI
# ==================================================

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


# ==================================================
# YORDAMCHI FUNKSIYALAR
# ==================================================

def money(value):
    return f"{int(value):,}".replace(",", " ")


async def send_order_sticker(bot, user_id):
    sticker_id = get_setting("order_sticker")

    if not sticker_id:
        return

    try:
        await bot.send_sticker(
            chat_id=user_id,
            sticker=sticker_id
        )
    except Exception:
        logger.exception("Stiker yuborilmadi.")


# ==================================================
# MENYU
# ==================================================

MAIN_MENU = ReplyKeyboardMarkup(
    [
        ["🪙 Gold xarid qilish"],
        ["🎟️ Gold Pass sotib olish"]
    ],
    resize_keyboard=True,
    is_persistent=True
)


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


# ==================================================
# START VA YORDAM
# ==================================================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()

    await update.message.reply_text(
        f"💎 STANDOFF 2 GOLD SHOP 💎\n\n"
        f"Assalomu alaykum! Botimizga xush kelibsiz! 👋\n\n"
        f"{GOLD} Bu yerda Standoff 2 Gold va Gold Pass xarid qilishingiz mumkin.\n\n"
        f"{FIRE} Tezkor buyurtma\n"
        f"{GOLD} Qulay narxlar\n"
        f"{CHECK} Ishonchli xizmat\n\n"
        f"👇 Xarid qilish uchun quyidagi tugmalardan birini tanlang.\n\n"
        f"{MESSAGE} Yordam: @Nurmuhammad_33",
        reply_markup=MAIN_MENU
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        f"{MESSAGE} YORDAM\n\n"
        "Savollaringiz bo'lsa, admin bilan bog'laning:\n"
        "@Nurmuhammad_33",
        reply_markup=MAIN_MENU
    )


# ==================================================
# GOLD XARID
# ==================================================

async def gold_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    context.user_data["state"] = "gold_quantity"

    await update.message.reply_text(
        f"{GOLD} GOLD XARID QILISH\n\n"
        f"1 Gold = {GOLD_PRICE} so'm\n\n"
        "Qancha Gold olmoqchisiz?\n"
        "Gold miqdorini raqam bilan yuboring."
    )


async def create_gold_order(update, context, quantity):
    if quantity <= 0 or quantity > 1000000:
        await update.message.reply_text(
            f"{CANCEL} Gold miqdorini to'g'ri kiriting."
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
            f"\n{PROMO} Promokod: {html.escape(order['promo_code'])}"
            f"\n{FIRE} Chegirma: {PROMO_DISCOUNT}%"
        )

    await message.reply_text(
        f"🧾 BUYURTMA #{order['id']}\n\n"
        f"{GOLD} Gold: {order['quantity']} G\n"
        f"💵 Asl narx: {money(order['original_price'])} so'm"
        f"{promo_text}\n\n"
        f"{PAYMENT} To'lov: {money(order['price'])} so'm",
        reply_markup=order_keyboard(order["id"])
    )


# ==================================================
# GOLD PASS
# ==================================================

async def pass_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()

    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "🎟️ GOLD PASS — 139 999 so'm",
                callback_data="pass:GOLD PASS"
            )
        ],
        [
            InlineKeyboardButton(
                "🎟️ GOLD PASS+ — 229 999 so'm",
                callback_data="pass:GOLD PASS+"
            )
        ],
        [
            InlineKeyboardButton(
                "⭐ LVL PASS",
                callback_data="pass:LVL MENU"
            )
        ]
    ])

    if PASS_IMAGE.exists():
        with open(PASS_IMAGE, "rb") as photo:
            await update.message.reply_photo(
                photo=photo,
                caption=f"{PASS} GOLD PASS VA LVL PASS",
                reply_markup=keyboard
            )
    else:
        await update.message.reply_text(
            f"{PASS} GOLD PASS VA LVL PASS",
            reply_markup=keyboard
        )


async def create_pass_order(query, item):
    price = PASS_PRICES[item]

    order_id = create_order(
        query.from_user,
        "pass",
        item,
        0,
        price,
        price
    )

    await query.message.reply_text(
        f"🧾 BUYURTMA #{order_id}\n\n"
        f"{PASS} Mahsulot: {html.escape(item)}\n"
        f"{GOLD} Narx: {money(price)} so'm\n\n"
        "To'lov qilish uchun tugmani bosing.",
        reply_markup=InlineKeyboardMarkup([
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
    )


# ==================================================
# TO'LOV
# ==================================================

async def send_payment_info(message, order):
    if not UZCARD_NUMBER or not CARD_HOLDER:
        await message.reply_text(
            "⚠️ To'lov ma'lumotlari sozlanmagan.\n"
            "Admin bilan bog'laning: @Nurmuhammad_33"
        )
        return

    await message.reply_text(
        f"{PAYMENT} TO'LOV MA'LUMOTLARI\n\n"
        f"🧾 Buyurtma: #{order['id']}\n"
        f"{GOLD} To'lov: {money(order['price'])} so'm\n\n"
        f"💳 Karta: {html.escape(UZCARD_NUMBER)}\n"
        f"👤 Karta egasi: {html.escape(CARD_HOLDER)}\n\n"
        "To'lovni amalga oshirgach, chek rasmini shu yerga yuboring.\n\n"
        "Bekor qilish: /bekor"
    )


# ==================================================
# CALLBACK HANDLER
# ==================================================

async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    data = query.data

    # PASS TANLASH
    if data.startswith("pass:"):
        item = data.split(":", 1)[1]

        if item == "LVL MENU":
            await query.message.reply_text(
                f"{PASS} LVL PASS TANLANG",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("+1 LVL — 19 000 so'm", callback_data="pass:+1 LVL")],
                    [InlineKeyboardButton("+10 LVL — 135 000 so'm", callback_data="pass:+10 LVL")],
                    [InlineKeyboardButton("+20 LVL — 259 000 so'm", callback_data="pass:+20 LVL")],
                    [InlineKeyboardButton("+45 LVL — 449 000 so'm", callback_data="pass:+45 LVL")]
                ])
            )
            return

        if item in PASS_PRICES:
            await create_pass_order(query, item)
        return

    # PROMOKOD
    if data.startswith("promo:"):
        try:
            order_id = int(data.split(":")[1])
        except ValueError:
            return

        order = get_order(order_id)

        if not order or order["user_id"] != query.from_user.id:
            return

        if order["kind"] != "gold":
            await query.message.reply_text("Promokod faqat Gold xaridida ishlaydi.")
            return

        if order["status"] != "awaiting_receipt" or order["promo_code"]:
            await query.message.reply_text("Bu buyurtmaga promokod qo'shib bo'lmaydi.")
            return

        context.user_data["state"] = "promo_code"
        context.user_data["promo_order_id"] = order_id

        await query.message.reply_text(
            f"{PROMO} Promokodingizni kiriting:\n\nBekor qilish: /bekor"
        )
        return

    # TO'LOV
    if data.startswith("pay:"):
        try:
            order_id = int(data.split(":")[1])
        except ValueError:
            return

        order = get_order(order_id)

        if not order or order["user_id"] != query.from_user.id:
            return

        if order["status"] != "awaiting_receipt":
            await query.message.reply_text("Bu buyurtma to'lov kutmayapti.")
            return

        await send_payment_info(query.message, order)
        return

    # BEKOR QILISH
    if data.startswith("cancel:"):
        try:
            order_id = int(data.split(":")[1])
        except ValueError:
            return

        order = get_order(order_id)

        if not order or order["user_id"] != query.from_user.id:
            return

        if order["status"] != "awaiting_receipt":
            await query.message.reply_text("Bu buyurtmani hozir bekor qilib bo'lmaydi.")
            return

        release_promo(order_id)
        update_order(order_id, status="cancelled")
        context.user_data.clear()

        await query.message.reply_text(
            f"{CANCEL} #{order_id} buyurtma bekor qilindi.",
            reply_markup=MAIN_MENU
        )
        return

    # ADMIN TUGMALARI
    if query.from_user.id != ADMIN_ID:
        return

    # TO'LOVNI TASDIQLASH
    if data.startswith("approve:"):
        try:
            order_id = int(data.split(":")[1])
        except ValueError:
            return

        order = get_order(order_id)

        if not order or order["status"] != "payment_review":
            return

        await send_order_sticker(context.bot, order["user_id"])

        if order["kind"] == "gold":
            update_order(order_id, status="awaiting_market")

            market_price = order["quantity"] * 1.25 + 0.33

            await context.bot.send_photo(
                chat_id=order["user_id"],
                photo=G22_IMAGE,
                caption=(
                    f"{CHECK} To'lovingiz tasdiqlandi!\n\n"
                    "🎮 Endi Marketga quyidagi skinni qo'ying:\n\n"
                    "🔫 G22 Adam (Nakleykali)\n"
                    f"{GOLD} Narx: {market_price:.2f}\n\n"
                    "Skinni qo'yganingizdan keyin screenshot yuboring."
                )
            )

            await query.message.reply_text(f"{CHECK} #{order_id} Gold to'lovi tasdiqlandi.")

        else:
            update_order(order_id, status="awaiting_game_details")

            await context.bot.send_message(
                order["user_id"],
                f"{CHECK} To'lovingiz tasdiqlandi!\n\n"
                "🎮 Iltimos, o'yindagi hisob ID raqamingiz va nikingizni bitta xabarda yuboring.\n\n"
                "⚠️ Ma'lumotlarni xatosiz kiriting."
            )

            await query.message.reply_text(f"{CHECK} #{order_id} Pass to'lovi tasdiqlandi.")

        return

    # TO'LOVNI RAD ETISH
    if data.startswith("reject:"):
        try:
            order_id = int(data.split(":")[1])
        except ValueError:
            return

        order = get_order(order_id)

        if not order or order["status"] != "payment_review":
            return

        release_promo(order_id)
        update_order(order_id, status="rejected")

        await context.bot.send_message(
            order["user_id"],
            f"{CANCEL} To'lovingiz tasdiqlanmadi.\n\n"
            "Yordam uchun: @Nurmuhammad_33"
        )

        await query.message.reply_text(f"{CANCEL} #{order_id} to'lov rad etildi.")
        return

    # MARKET FEYK
    if data.startswith("fake:"):
        try:
            order_id = int(data.split(":")[1])
        except ValueError:
            return

        order = get_order(order_id)

        if not order or order["status"] != "market_review":
            return

        update_order(order_id, status="awaiting_market")
        market_price = order["quantity"] * 1.25 + 0.33

        await context.bot.send_message(
            order["user_id"],
            f"{CANCEL} Screenshot qabul qilinmadi.\n\n"
            "Iltimos, quyidagi skinni qo'ying:\n"
            "🔫 USP Corrode (Nakleykali)\n"
            f"{GOLD} Narx: {market_price:.2f}\n\n"
            "Yangi screenshot yuboring."
        )

        await query.message.reply_text(f"{CANCEL} #{order_id} screenshot qayta so'raldi.")
        return

    # MIJOZGA RASM YUBORISH
    if data.startswith("deliver:"):
        try:
            order_id = int(data.split(":")[1])
        except ValueError:
            return

        order = get_order(order_id)

        if not order:
            return

        if order["kind"] == "gold" and order["status"] != "market_review":
            return

        if order["kind"] == "pass" and order["status"] != "details_sent":
            return

        context.user_data["admin_delivery_order"] = order_id

        await query.message.reply_text(
            f"📸 #{order_id} buyurtma uchun mijozga yuboriladigan rasmni yuboring."
        )
        return


# ==================================================
# STIKER QABUL QILISH
# ==================================================

async def sticker_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return

    sticker_id = update.message.sticker.file_id
    set_setting("order_sticker", sticker_id)

    await update.message.reply_text(
        f"{CHECK} Buyurtma stikeri muvaffaqiyatli saqlandi!\n\n"
        "Endi har bir to'lov tasdiqlanganda mijozga shu stiker yuboriladi."
    )


# ==================================================
# RASMLAR
# ==================================================

async def photo_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    message = update.message

    # ADMIN MIJOZGA RASM YUBORADI
    if user.id == ADMIN_ID:
        order_id = context.user_data.get("admin_delivery_order")

        if not order_id:
            await message.reply_text("Avval buyurtmadagi Skinni yuborish tugmasini bosing.")
            return

        order = get_order(order_id)

        if not order:
            context.user_data.pop("admin_delivery_order", None)
            await message.reply_text("Buyurtma topilmadi.")
            return

        try:
            await context.bot.copy_message(
                chat_id=order["user_id"],
                from_chat_id=message.chat_id,
                message_id=message.message_id
            )
        except Exception:
            logger.exception("Mijozga rasm yuborilmadi.")
            await message.reply_text("Rasm yuborilmadi. Qayta urinib ko'ring.")
            return

        update_order(order_id, status="delivered")

        if order["kind"] == "gold":
            complete_promo(order_id)
            success_text = f"{DELIVERY} Gold buyurtmangiz muvaffaqiyatli yetkazib berildi!"
        else:
            success_text = f"{DELIVERY} Gold Pass hisobingizga muvaffaqiyatli yetkazib berildi!"

        await context.bot.send_message(
            order["user_id"],
            success_text + "\n\nXaridingiz uchun rahmat! ❤️",
            reply_markup=MAIN_MENU
        )

        context.user_data.pop("admin_delivery_order", None)

        await message.reply_text(f"{CHECK} #{order_id} buyurtma yetkazib berildi.")
        return

    # MIJOZNING FAOL BUYURTMASI
    with db() as con:
        order = con.execute("""
            SELECT * FROM orders
            WHERE user_id=?
            AND status IN ('awaiting_receipt', 'awaiting_market')
            ORDER BY id DESC
            LIMIT 1
        """, (user.id,)).fetchone()

    if not order:
        await message.reply_text("Faol buyurtmangiz topilmadi.", reply_markup=MAIN_MENU)
        return

    # TO'LOV CHEKI
    if order["status"] == "awaiting_receipt":
        update_order(order["id"], status="payment_review")

        if order["promo_code"]:
            promo_info = (
                f"{PROMO} Promokod: {html.escape(order['promo_code'])}\n"
                f"{FIRE} Chegirma: {PROMO_DISCOUNT}%\n"
            )
        else:
            promo_info = f"{PROMO} Promokod: ishlatilmagan\n"

        caption = (
            f"🧾 YANGI TO'LOV CHEKI\n\n"
            f"Buyurtma: #{order['id']}\n"
            f"Xaridor ID: {order['user_id']}\n"
            f"Username: @{html.escape(order['username'] or 'yoq')}\n"
            f"Mahsulot: {html.escape(order['item'])}\n"
            f"{promo_info}"
            f"{GOLD} To'lov: {money(order['price'])} so'm"
        )

        await context.bot.send_photo(
            chat_id=ADMIN_ID,
            photo=message.photo[-1].file_id,
            caption=caption,
            reply_markup=admin_payment_keyboard(order["id"])
        )

        await message.reply_text(
            f"{CHECK} Chekingiz adminga yuborildi.\n"
            f"{WAIT} To'lov tekshirilmoqda. Iltimos, kuting."
        )
        return

    # GOLD MARKET SCREENSHOT
    if order["status"] == "awaiting_market":
        update_order(order["id"], status="market_review")

        await context.bot.send_photo(
            chat_id=ADMIN_ID,
            photo=message.photo[-1].file_id,
            caption=(
                "📸 MARKET SCREENSHOT\n\n"
                f"Buyurtma: #{order['id']}\n"
                f"Mijoz ID: {order['user_id']}\n"
                f"Gold: {order['quantity']} G\n\n"
                "Screenshotni tekshiring."
            ),
            reply_markup=admin_market_keyboard(order["id"])
        )

        await message.reply_text(
            f"{CHECK} Screenshot adminga yuborildi. Tekshiruvni kuting."
        )
        return


# ==================================================
# MATN XABARLARI
# ==================================================

async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.message
    user = update.effective_user
    text_value = message.text.strip()

    # ADMIN FEYK DEB YOZSA
    if user.id == ADMIN_ID and text_value.lower() == "feyk":
        with db() as con:
            order = con.execute("""
                SELECT * FROM orders
                WHERE status='market_review'
                ORDER BY id DESC LIMIT 1
            """).fetchone()

        if order:
            update_order(order["id"], status="awaiting_market")
            market_price = order["quantity"] * 1.25 + 0.33

            await context.bot.send_message(
                order["user_id"],
                f"{CANCEL} Screenshot qabul qilinmadi.\n\n"
                "🔫 USP Corrode (Nakleykali) skinini qo'ying.\n"
                f"{GOLD} Narx: {market_price:.2f}\n\n"
                "Yangi screenshot yuboring."
            )

            await message.reply_text(f"{CANCEL} #{order['id']} screenshot qayta so'raldi.")
        else:
            await message.reply_text("Tekshirilayotgan screenshot topilmadi.")

        return

    # GOLD PASS ID VA NICKNAME
    if user.id != ADMIN_ID:
        with db() as con:
            pass_order = con.execute("""
                SELECT * FROM orders
                WHERE user_id=?
                AND status='awaiting_game_details'
                ORDER BY id DESC LIMIT 1
            """, (user.id,)).fetchone()

        if pass_order:
            update_order(
                pass_order["id"],
                status="details_sent",
                details=text_value
            )

            await context.bot.send_message(
                ADMIN_ID,
                f"{PASS} PASS BUYURTMASI\n\n"
                f"Buyurtma: #{pass_order['id']}\n"
                f"Mijoz ID: {user.id}\n"
                f"Mahsulot: {html.escape(pass_order['item'])}\n"
                f"To'lov: {money(pass_order['price'])} so'm\n\n"
                f"Game ID va nickname:\n{html.escape(text_value)}",
                reply_markup=InlineKeyboardMarkup([
                    [
                        InlineKeyboardButton(
                            "📤 Yetkazib berish",
                            callback_data=f"deliver:{pass_order['id']}"
                        )
                    ]
                ])
            )

            await message.reply_text(
                f"{CHECK} Ma'lumotlaringiz adminga yuborildi. Kuting."
            )
            return

    # PROMOKOD
    if context.user_data.get("state") == "promo_code":
        order_id = context.user_data.get("promo_order_id")
        order = get_order(order_id) if order_id else None

        if not order or order["status"] != "awaiting_receipt":
            context.user_data.clear()
            await message.reply_text("Buyurtma topilmadi. Qaytadan boshlang.")
            return

        code = text_value.upper().replace(" ", "")

        if code not in PROMO_CODES:
            await message.reply_text("Promokod noto'g'ri yoki mavjud emas. Qaytadan urinib ko'ring.")
            return

        result = reserve_promo(code, user.id)

        if result == "already_used":
            await message.reply_text("Siz bu promokoddan avval foydalanib bo'lgansiz.")
            return

        if result == "finished":
            await message.reply_text("Bu promokodning barcha aktivatsiyalari tugagan.")
            return

        if result != "ok":
            await message.reply_text("Promokod noto'g'ri yoki mavjud emas.")
            return

        discounted_price = (
            order["original_price"] * (100 - PROMO_DISCOUNT) + 50
        ) // 100

        set_order_promo(order_id, code)
        update_order(order_id, price=discounted_price)

        context.user_data.clear()

        await show_order_summary(message, get_order(order_id))
        return

    # MENYU
    if text_value == "🪙 Gold xarid qilish":
        await gold_start(update, context)
        return

    if text_value == "🎟️ Gold Pass sotib olish":
        await pass_start(update, context)
        return

    # GOLD MIQDORI
    if context.user_data.get("state") == "gold_quantity":
        try:
            quantity = int(text_value)
        except ValueError:
            await message.reply_text("Gold miqdorini faqat raqam bilan yuboring.")
            return

        await create_gold_order(update, context, quantity)
        return

    await message.reply_text(
        "Kerakli bo'limni menyudan tanlang.",
        reply_markup=MAIN_MENU
    )


# ==================================================
# BEKOR QILISH
# ==================================================

async def cancel_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user

    if context.user_data.get("state") == "promo_code":
        context.user_data.clear()

        await update.message.reply_text(
            "Promokod kiritish bekor qilindi.",
            reply_markup=MAIN_MENU
        )
        return

    with db() as con:
        order = con.execute("""
            SELECT * FROM orders
            WHERE user_id=?
            AND status='awaiting_receipt'
            ORDER BY id DESC LIMIT 1
        """, (user.id,)).fetchone()

    if order:
        release_promo(order["id"])
        update_order(order["id"], status="cancelled")
        context.user_data.clear()

        await update.message.reply_text(
            f"{CANCEL} #{order['id']} buyurtma bekor qilindi.",
            reply_markup=MAIN_MENU
        )
    else:
        context.user_data.clear()

        await update.message.reply_text(
            "Bekor qilinadigan buyurtma topilmadi.",
            reply_markup=MAIN_MENU
        )


# ==================================================
# ADMIN PROMOKOD HOLATI
# ==================================================

async def promo_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return

    with db() as con:
        promos = con.execute(
            "SELECT * FROM promos ORDER BY code"
        ).fetchall()

    lines = [f"{PROMO} PROMOKODLAR HOLATI\n"]

    for p in promos:
        remaining = p["max_uses"] - p["used"] - p["reserved"]

        lines.append(
            f"{html.escape(p['code'])}\n"
            f"{CHECK} Ishlatilgan: {p['used']}\n"
            f"{WAIT} Kutilayotgan: {p['reserved']}\n"
            f"🟢 Qolgan: {remaining}\n"
        )

    await update.message.reply_text("\n".join(lines))


# ==================================================
# XATOLIKLAR
# ==================================================

async def error_handler(update, context):
    logger.error(
        "Botda xatolik yuz berdi:",
        exc_info=context.error
    )


# ==================================================
# BOTNI ISHGA TUSHIRISH
# ==================================================

def main():
    if not BOT_TOKEN:
        raise RuntimeError(
            "BOT_TOKEN Environment Variables ichida topilmadi."
        )

    init_db()

    app = (
        Application.builder()
        .token(BOT_TOKEN)
        .defaults(Defaults(parse_mode=ParseMode.HTML))
        .build()
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("bekor", cancel_command))
    app.add_handler(CommandHandler("promolar", promo_admin))

    app.add_handler(CallbackQueryHandler(callback_handler))

    app.add_handler(
        MessageHandler(filters.Sticker.ALL, sticker_handler)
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

    logger.info("eSPORTSuz bot ishga tushdi.")
    app.run_polling(drop_pending_updates=False)


if __name__ == "__main__":
    main()

