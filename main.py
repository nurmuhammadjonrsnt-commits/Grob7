
import os
import sqlite3
import logging
from pathlib import Path
from datetime import datetime

from telegram import (
    Update, ReplyKeyboardMarkup, InlineKeyboardMarkup,
    InlineKeyboardButton
)
from telegram.ext import (
    Application, CommandHandler, MessageHandler, CallbackQueryHandler,
    ContextTypes, filters
)

# ================= SOZLAMALAR =================

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_CHAT_ID", "8444511271"))
UZCARD_NUMBER = os.getenv("UZCARD_NUMBER", "")
CARD_HOLDER = os.getenv("CARD_HOLDER", "")

GOLD_PRICE = 110
DB_FILE = Path(__file__).with_name("shop.db")
PASS_IMAGE = Path(__file__).with_name("IMG_3508.jpeg")

PASS_PRICES = {
    "GOLD PASS": 139999,
    "GOLD PASS+": 229999,
    "+1 LVL": 19000,
    "+10 LVL": 135000,
    "+20 LVL": 259000,
    "+45 LVL": 449000,
}

PROMO_CODES = ("ESPUZ", "01G")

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
                market_message_id INTEGER,
                details TEXT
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
            "SELECT * FROM orders WHERE id=?", (order_id,)
        ).fetchone()


def update_order(order_id, **values):
    if not values:
        return
    columns = ", ".join(f"{key}=?" for key in values)
    params = list(values.values()) + [order_id]
    with db() as con:
        con.execute(
            f"UPDATE orders SET {columns} WHERE id=?", params
        )


def release_promo(order_id):
    """Buyurtma bekor qilinsa yoki to'lov rad etilsa, rezervni qaytaradi."""
    with db() as con:
        order = con.execute(
            "SELECT * FROM orders WHERE id=?", (order_id,)
        ).fetchone()
        if order and order["promo_reserved"] and order["promo_code"]:
            con.execute("""
                UPDATE promos SET reserved = MAX(0, reserved - 1)
                WHERE code=?
            """, (order["promo_code"],))
            con.execute("""
                UPDATE orders SET promo_reserved=0 WHERE id=?
            """, (order_id,))


def complete_promo(order_id):
    """Promokod faqat Gold mijozga yetkazilgandan keyin ishlatilgan hisoblanadi."""
    with db() as con:
        order = con.execute(
            "SELECT * FROM orders WHERE id=?", (order_id,)
        ).fetchone()

        if order and order["promo_reserved"] and order["promo_code"]:
            con.execute("""
                UPDATE promos
                SET reserved = MAX(0, reserved - 1),
                    used = used + 1
                WHERE code=?
            """, (order["promo_code"],))
            con.execute("""
                UPDATE orders SET promo_reserved=0 WHERE id=?
            """, (order_id,))


def reserve_promo(code):
    """20 ta limitni bir vaqtda ikki buyurtmaga berib yubormaslik uchun rezerv qiladi."""
    with db() as con:
        con.execute("BEGIN IMMEDIATE")
        promo = con.execute(
            "SELECT * FROM promos WHERE code=?", (code,)
        ).fetchone()

        if not promo or promo["used"] + promo["reserved"] >= promo["max_uses"]:
            return False

        con.execute(
            "UPDATE promos SET reserved=reserved+1 WHERE code=?", (code,)
        )
        return True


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


def set_order_promo(order_id, code):
    with db() as con:
        con.execute("""
            UPDATE orders
            SET promo_code=?, promo_reserved=1
            WHERE id=?
        """, (code, order_id))


def promo_status(code):
    with db() as con:
        p = con.execute(
            "SELECT * FROM promos WHERE code=?", (code,)
        ).fetchone()
        if not p:
            return None
        return p["max_uses"] - p["used"] - p["reserved"]


# ================= KEYBOARDS =================

MAIN_MENU = ReplyKeyboardMarkup(
    [
        ["🪙 Gold xarid qilish"],
        ["🎟️ Gold Pass sotib olish"]
    ],
    resize_keyboard=True,
    is_persistent=True
)


def order_keyboard(order_id, promo_button=True):
    buttons = []
    if promo_button:
        buttons.append([
            InlineKeyboardButton(
                "🎟 Promokod kiritish",
                callback_data=f"promo:{order_id}"
            )
        ])
    buttons.append([
        InlineKeyboardButton(
            "💳 To'lovga o'tish",
            callback_data=f"pay:{order_id}"
        )
    ])
    buttons.append([
        InlineKeyboardButton(
            "❌ Bekor qilish",
            callback_data=f"cancel:{order_id}"
        )
    ])
    return InlineKeyboardMarkup(buttons)


def admin_payment_keyboard(order_id):
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "✅ To'lov tasdiqlandi",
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


# ================= YORDAMCHI =================

def money(value):
    return f"{int(value):,}".replace(",", " ")


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text(
        "💎 STANDOFF 2 GOLD SHOP 💎\n\n"
        "🪙 Bu yerda Standoff 2 Gold va Gold Pass xarid qilishingiz mumkin.\n\n"
        "📩 Yordam: @Nurmuhammad_33",
        reply_markup=MAIN_MENU
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🆘 YORDAM\n\n"
        "Buyurtma yoki to'lov bo'yicha savol bo'lsa:\n"
        "@Nurmuhammad_33",
        reply_markup=MAIN_MENU
    )


async def send_payment_info(message, order):
    if not UZCARD_NUMBER or not CARD_HOLDER:
        await message.reply_text(
            "⚠️ To'lov ma'lumotlari hozircha sozlanmagan. "
            "Admin bilan bog'laning: @Nurmuhammad_33"
        )
        return

    await message.reply_text(
        f"💳 TO'LOV MA'LUMOTLARI\n\n"
        f"🧾 Buyurtma: #{order['id']}\n"
        f"💰 To'lov: {money(order['price'])} so'm\n\n"
        f"💳 Karta: {UZCARD_NUMBER}\n"
        f"👤 Karta egasi: {CARD_HOLDER}\n\n"
        f"To'lovni amalga oshirgach, chek rasmini shu yerga yuboring.\n"
        f"Bekor qilish: /bekor"
    )


async def show_order_summary(message, order):
    discount_text = ""
    if order["promo_code"]:
        discount_text = (
            f"\n🎟 Promokod: {order['promo_code']}"
            f"\n🎉 Chegirma: 5%"
            f"\n"
        )

    await message.reply_text(
        f"🧾 BUYURTMA #{order['id']}\n\n"
        f"🪙 Gold: {order['quantity']} G\n"
        f"💵 Asl narx: {money(order['original_price'])} so'm"
        f"{discount_text}\n"
        f"💰 To'lov: {money(order['price'])} so'm\n\n"
        f"Promokod kiritishingiz yoki to'lovga o'tishingiz mumkin.",
        reply_markup=order_keyboard(order["id"])
    )


# ================= GOLD BUYURTMA =================

async def gold_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    context.user_data["state"] = "gold_quantity"
    await update.message.reply_text(
        "🪙 Qancha Gold xarid qilmoqchisiz?\n\n"
        f"1 Gold = {GOLD_PRICE} so'm\n\n"
        "Gold miqdorini raqam bilan yuboring."
    )


async def create_gold_order(update, context, quantity):
    if quantity <= 0 or quantity > 1000000:
        await update.message.reply_text("❌ Gold miqdorini to'g'ri kiriting.")
        return

    user = update.effective_user
    original = quantity * GOLD_PRICE
    order_id = create_order(
        user, "gold", f"{quantity} Gold", quantity, original, original
    )
    context.user_data.clear()
    order = get_order(order_id)
    await show_order_summary(update.message, order)


# ================= PASS BUYURTMA =================

async def pass_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()

    keyboard = [
        [InlineKeyboardButton(
            "🎟️ GOLD PASS — 139 999 so'm",
            callback_data="pass:GOLD PASS"
        )],
        [InlineKeyboardButton(
            "🎟️ GOLD PASS+ — 229 999 so'm",
            callback_data="pass:GOLD PASS+"
        )],
        [InlineKeyboardButton(
            "⭐ LVL PASS",
            callback_data="pass:LVL MENU"
        )]
    ]

    if PASS_IMAGE.exists():
        with open(PASS_IMAGE, "rb") as photo:
            await update.message.reply_photo(
                photo=photo,
                caption="🎟️ GOLD PASS VA LVL PASS",
                reply_markup=InlineKeyboardMarkup(keyboard)
            )
    else:
        await update.message.reply_text(
            "🎟️ GOLD PASS VA LVL PASS",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )


async def create_pass_order(query, context, item):
    price = PASS_PRICES[item]
    user = query.from_user
    order_id = create_order(
        user, "pass", item, 0, price, price
    )
    order = get_order(order_id)

    await query.message.reply_text(
        f"🧾 BUYURTMA #{order_id}\n\n"
        f"🎟️ Mahsulot: {item}\n"
        f"💰 Narx: {money(price)} so'm\n\n"
        f"To'lovga o'tish uchun tugmani bosing.",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton(
                "💳 To'lovga o'tish",
                callback_data=f"pay:{order_id}"
            )],
            [InlineKeyboardButton(
                "❌ Bekor qilish",
                callback_data=f"cancel:{order_id}"
            )]
        ])
    )


# ================= CALLBACKLAR =================

async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data

    if data.startswith("pass:"):
        item = data.split(":", 1)[1]

        if item == "LVL MENU":
            await query.message.reply_text(
                "⭐ LVL PASS TANLANG",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton(
                        "+1 LVL — 19 000 so'm", callback_data="pass:+1 LVL"
                    )],
                    [InlineKeyboardButton(
                        "+10 LVL — 135 000 so'm", callback_data="pass:+10 LVL"
                    )],
                    [InlineKeyboardButton(
                        "+20 LVL — 259 000 so'm", callback_data="pass:+20 LVL"
                    )],
                    [InlineKeyboardButton(
                        "+45 LVL — 449 000 so'm", callback_data="pass:+45 LVL"
                    )]
                ])
            )
            return

        await create_pass_order(query, context, item)
        return

    if data.startswith("promo:"):
        order_id = int(data.split(":")[1])
        order = get_order(order_id)

        if not order or order["user_id"] != query.from_user.id:
            return
        if order["kind"] != "gold" or order["status"] != "awaiting_receipt":
            await query.message.reply_text("Bu buyurtmaga promokod qo'shib bo'lmaydi.")
            return
        if order["promo_code"]:
            await query.message.reply_text("Bu buyurtmada promokod allaqachon qo'llangan.")
            return

        context.user_data["state"] = "promo_code"
        context.user_data["promo_order_id"] = order_id
        await query.message.reply_text(
            "🎟 Promokodingizni yuboring.\n\n"
            "Mavjud promokodlar: ESPUZ yoki 01G\n"
            "Bekor qilish: /bekor"
        )
        return

    if data.startswith("pay:"):
        order_id = int(data.split(":")[1])
        order = get_order(order_id)

        if not order or order["user_id"] != query.from_user.id:
            return
        if order["status"] != "awaiting_receipt":
            await query.message.reply_text("Bu buyurtma to'lov kutmayapti.")
            return

        await send_payment_info(query.message, order)
        return

    if data.startswith("cancel:"):
        order_id = int(data.split(":")[1])
        order = get_order(order_id)

        if not order or order["user_id"] != query.from_user.id:
            return
        if order["status"] != "awaiting_receipt":
            await query.message.reply_text(
                "Bu buyurtmani hozir bekor qilib bo'lmaydi."
            )
            return

        release_promo(order_id)
        update_order(order_id, status="cancelled")
        context.user_data.clear()
        await query.message.reply_text(
            f"❌ #{order_id} buyurtma bekor qilindi.",
            reply_markup=MAIN_MENU
        )
        return

    # Admin tugmalari
    if query.from_user.id != ADMIN_ID:
        return

    if data.startswith("approve:"):
        order_id = int(data.split(":")[1])
        order = get_order(order_id)
        if not order or order["status"] != "payment_review":
            return

        if order["kind"] == "gold":
            update_order(order_id, status="awaiting_market")
            market_price = order["quantity"] * 1.25 + 0.33

            await context.bot.send_message(
                order["user_id"],
                f"✅ To'lovingiz tasdiqlandi!\n\n"
                f"Endi Marketga quyidagi skinni qo'ying:\n\n"
                f"🔫 G22 Adam (Nakleykali)\n"
                f"💰 Narx: {market_price:.2f}\n\n"
                f"Skinni qo'yganingizdan keyin screenshot yuboring."
            )
            await query.message.reply_text(
                f"✅ #{order_id} Gold to'lovi tasdiqlandi."
            )
        else:
            update_order(order_id, status="awaiting_game_details")
            await context.bot.send_message(
                order["user_id"],
                "✅ To'lovingiz tasdiqlandi!\n\n"
                "Iltimos, Game ID va nickname ma'lumotlaringizni "
                "bitta xabarda yuboring."
            )
            await query.message.reply_text(
                f"✅ #{order_id} Pass to'lovi tasdiqlandi."
            )
        return

    if data.startswith("reject:"):
        order_id = int(data.split(":")[1])
        order = get_order(order_id)
        if not order or order["status"] != "payment_review":
            return

        release_promo(order_id)
        update_order(order_id, status="rejected")
        await context.bot.send_message(
            order["user_id"],
            f"❌ #{order_id} buyurtmangiz to'lovi tasdiqlanmadi.\n"
            "Yordam uchun: @Nurmuhammad_33"
        )
        await query.message.reply_text(
            f"❌ #{order_id} to'lov rad etildi."
        )
        return

    if data.startswith("fake:"):
        order_id = int(data.split(":")[1])
        order = get_order(order_id)
        if not order or order["status"] != "market_review":
            return

        update_order(order_id, status="awaiting_market")
        market_price = order["quantity"] * 1.25 + 0.33
        await context.bot.send_message(
            order["user_id"],
            "❌ Screenshot qabul qilinmadi.\n\n"
            "Iltimos, quyidagi skinni qaytadan qo'ying:\n"
            "🔫 USP Corrode (Nakleykali)\n"
            f"💰 Narx: {market_price:.2f}\n\n"
            "Yangi screenshot yuboring."
        )
        await query.message.reply_text(
            f"❌ #{order_id} screenshot qayta so'raldi."
        )
        return

    if data.startswith("deliver:"):
        order_id = int(data.split(":")[1])
        order = get_order(order_id)
        if not order:
            return

        if order["kind"] == "gold" and order["status"] != "market_review":
            return
        if order["kind"] == "pass" and order["status"] != "details_sent":
            return

        context.user_data["admin_delivery_order"] = order_id
        await query.message.reply_text(
            f"📤 #{order_id} buyurtma uchun mijozga yuboriladigan "
            "skin yoki yetkazib berish rasmini yuboring."
        )
        return


# ================= RASMLAR =================

async def photo_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    message = update.message

    # Admin mijozga skin/rasm yuboradi
    if user.id == ADMIN_ID:
        order_id = context.user_data.get("admin_delivery_order")
        if not order_id:
            await message.reply_text(
                "Avval admin xabaridagi 📤 Skinni yuborish tugmasini bosing."
            )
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
                message_id=message.message_id,
                caption="🎉 Buyurtmangiz yetkazib berildi!"
            )
        except Exception:
            await message.reply_text("Rasm mijozga yuborilmadi. Qayta urinib ko'ring.")
            return

        update_order(order_id, status="delivered")
        if order["kind"] == "gold":
            complete_promo(order_id)
            await context.bot.send_message(
                order["user_id"],
                "🎉 Gold buyurtmangiz muvaffaqiyatli yetkazib berildi!\n\n"
                "Xaridingiz uchun rahmat! ❤️",
                reply_markup=MAIN_MENU
            )
        else:
            await context.bot.send_message(
                order["user_id"],
                "🎉 Gold Pass hisobingizga muvaffaqiyatli yetkazib berildi!\n\n"
                "Xaridingiz uchun rahmat! ❤️",
                reply_markup=MAIN_MENU
            )

        context.user_data.pop("admin_delivery_order", None)
        await message.reply_text(f"✅ #{order_id} buyurtma yetkazib berildi.")
        return

    # Mijozning faol buyurtmasini topish
    with db() as con:
        order = con.execute("""
            SELECT * FROM orders
            WHERE user_id=? AND status IN (
                'awaiting_receipt', 'awaiting_market'
            )
            ORDER BY id DESC LIMIT 1
        """, (user.id,)).fetchone()

    if not order:
        await message.reply_text(
            "Faol buyurtmangiz topilmadi. Menyudan buyurtma bering.",
            reply_markup=MAIN_MENU
        )
        return

    # To'lov cheki
    if order["status"] == "awaiting_receipt":
        update_order(order["id"], status="payment_review")

        caption = (
            f"🧾 YANGI TO'LOV CHEKI\n\n"
            f"Buyurtma: #{order['id']}\n"
            f"Xaridor ID: {order['user_id']}\n"
            f"Username: @{order['username'] or 'yoq'}\n"
            f"Mahsulot: {order['item']}\n"
            f"To'lov: {money(order['price'])} so'm\n"
        )

        await context.bot.send_photo(
            chat_id=ADMIN_ID,
            photo=message.photo[-1].file_id,
            caption=caption,
            reply_markup=admin_payment_keyboard(order["id"])
        )
        await message.reply_text(
            "✅ Chekingiz adminga yuborildi.\n"
            "To'lov tekshirilmoqda. Iltimos, kuting."
        )
        return

    # Gold Market screenshot
    if order["status"] == "awaiting_market":
        update_order(order["id"], status="market_review")

        admin_message = await context.bot.send_photo(
            chat_id=ADMIN_ID,
            photo=message.photo[-1].file_id,
            caption=(
                f"📸 MARKET SCREENSHOT\n\n"
                f"Buyurtma: #{order['id']}\n"
                f"Mijoz ID: {order['user_id']}\n"
                f"Gold: {order['quantity']} G\n\n"
                "Screenshotni tekshiring. Skinni yuborish uchun "
                "📤 tugmasini bosing."
            ),
            reply_markup=admin_market_keyboard(order["id"])
        )
        update_order(
            order["id"],
            market_message_id=admin_message.message_id
        )
        await message.reply_text(
            "✅ Screenshot adminga yuborildi. Tekshiruvni kuting."
        )
        return


# ================= MATN XABARLARI =================

async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.message
    user = update.effective_user
    text_value = message.text.strip()

    # Admin "feyk" deb yozsa, oxirgi tekshirilayotgan Market buyurtmasini rad etadi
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
                "❌ Screenshot qabul qilinmadi.\n\n"
                "USP Corrode (Nakleykali) skinini "
                f"{market_price:.2f} narxda qo'ying va yangi screenshot yuboring."
            )
            await message.reply_text(
                f"❌ #{order['id']} screenshot qayta so'raldi."
            )
        else:
            await message.reply_text("Tekshirilayotgan Market screenshot topilmadi.")
        return

    # Gold Pass mijozidan Game ID va nickname
    if user.id != ADMIN_ID:
        with db() as con:
            pass_order = con.execute("""
                SELECT * FROM orders
                WHERE user_id=? AND status='awaiting_game_details'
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
                f"🎟️ PASS BUYURTMASI MA'LUMOTLARI\n\n"
                f"Buyurtma: #{pass_order['id']}\n"
                f"Mijoz ID: {user.id}\n"
                f"Mahsulot: {pass_order['item']}\n"
                f"To'lov: {money(pass_order['price'])} so'm\n\n"
                f"Game ID va nickname:\n{text_value}",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton(
                        "📤 Yetkazib berish",
                        callback_data=f"deliver:{pass_order['id']}"
                    )
                ]])
            )
            await message.reply_text(
                "✅ Ma'lumotlaringiz adminga yuborildi. Kuting."
            )
            return

    # Promokod kiritish
    if context.user_data.get("state") == "promo_code":
        order_id = context.user_data.get("promo_order_id")
        order = get_order(order_id) if order_id else None
        code = text_value.upper().replace(" ", "")

        if not order or order["status"] != "awaiting_receipt":
            context.user_data.clear()
            await message.reply_text("Buyurtma topilmadi. Qaytadan boshlang.")
            return

        if code not in PROMO_CODES:
            await message.reply_text(
                "❌ Bunday promokod mavjud emas.\n"
                "ESPUZ yoki 01G kodini qayta kiriting."
            )
            return

        if promo_status(code) <= 0 or not reserve_promo(code):
            await message.reply_text(
                "❌ Bu promokodning 20 ta aktivatsiyasi tugagan."
            )
            return

        discounted_price = round(order["original_price"] * 0.95)
        set_order_promo(order_id, code)
        update_order(order_id, price=discounted_price)

        context.user_data.clear()
        updated = get_order(order_id)
        await show_order_summary(message, updated)
        return

    # Menyu tugmalari
    if text_value == "🪙 Gold xarid qilish":
        await gold_start(update, context)
        return

    if text_value == "🎟️ Gold Pass sotib olish":
        await pass_start(update, context)
        return

    # Gold miqdori
    if context.user_data.get("state") == "gold_quantity":
        try:
            quantity = int(text_value)
        except ValueError:
            await message.reply_text("❌ Gold miqdorini faqat raqam bilan yuboring.")
            return

        await create_gold_order(update, context, quantity)
        return

    await message.reply_text(
        "Kerakli bo'limni menyudan tanlang.",
        reply_markup=MAIN_MENU
    )


# ================= BEKOR QILISH =================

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
            WHERE user_id=? AND status='awaiting_receipt'
            ORDER BY id DESC LIMIT 1
        """, (user.id,)).fetchone()

    if order:
        release_promo(order["id"])
        update_order(order["id"], status="cancelled")
        context.user_data.clear()
        await update.message.reply_text(
            f"❌ #{order['id']} buyurtma bekor qilindi.",
            reply_markup=MAIN_MENU
        )
    else:
        context.user_data.clear()
        await update.message.reply_text(
            "Bekor qilinadigan buyurtma topilmadi.",
            reply_markup=MAIN_MENU
        )


# ================= ADMIN PROMO HOLATI =================

async def promo_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return

    with db() as con:
        promos = con.execute(
            "SELECT * FROM promos ORDER BY code"
        ).fetchall()

    lines = ["🎟 PROMOKODLAR HOLATI\n"]
    for p in promos:
        remaining = p["max_uses"] - p["used"] - p["reserved"]
        lines.append(
            f"{p['code']}\n"
            f"✅ Ishlatilgan: {p['used']}\n"
            f"⏳ Kutilayotgan: {p['reserved']}\n"
            f"🟢 Bo'sh: {remaining}\n"
        )

    await update.message.reply_text("\n".join(lines))


# ================= ISHGA TUSHIRISH =================

def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN Environment Variables ichida topilmadi.")

    init_db()

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("bekor", cancel_command))
    app.add_handler(CommandHandler("promolar", promo_admin))

    app.add_handler(CallbackQueryHandler(callback_handler))
    app.add_handler(MessageHandler(filters.PHOTO, photo_handler))
    app.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND,
        text_handler
    ))

    logger.info("Bot ishga tushdi.")
    app.run_polling(drop_pending_updates=False)


if __name__ == "__main__":
    main()

