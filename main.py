
import os
import logging
from pathlib import Path
from collections import deque

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    ReplyKeyboardMarkup,
    KeyboardButton,
)
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

# ===================== SOZLAMALAR =====================

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_ID = int(os.getenv("ADMIN_CHAT_ID", "8444511271"))

UZCARD_NUMBER = os.getenv("UZCARD_NUMBER", "").strip()
CARD_HOLDER = os.getenv("CARD_HOLDER", "").strip()

GOLD_PRICE = 110

G22_SKIN = "G22 Adam (Nakleykali)"
USP_SKIN = "USP Corrode (Nakleykali)"

PASS_PRICES = {
    "gold_pass": ("GOLD PASS", 139999),
    "gold_pass_plus": ("GOLD PASS+", 229999),
    "lvl_1": ("LVL PASS +1 LVL", 19000),
    "lvl_10": ("LVL PASS +10 LVL", 135000),
    "lvl_20": ("LVL PASS +20 LVL", 259000),
    "lvl_45": ("LVL PASS +45 LVL", 449000),
}

BASE_DIR = Path(__file__).resolve().parent
WINTER_IMAGE = BASE_DIR / "IMG_3508.jpeg"

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


# ===================== YORDAMCHI FUNKSIYALAR =====================

def orders_dict(context):
    if "orders" not in context.bot_data:
        context.bot_data["orders"] = {}
    return context.bot_data["orders"]


def new_order_id(context):
    current = context.bot_data.get("last_order_id", 1000) + 1
    context.bot_data["last_order_id"] = current
    return current


def main_keyboard():
    return ReplyKeyboardMarkup(
        [
            [KeyboardButton("🪙 Gold xarid qilish")],
            [KeyboardButton("🎟️ Gold Pass sotib olish")],
        ],
        resize_keyboard=True,
        is_persistent=True,
    )


def order_action_keyboard(order_id):
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "💳 To‘lov qilish",
                callback_data=f"pay:{order_id}",
            )
        ],
        [
            InlineKeyboardButton(
                "⬅️ Orqaga",
                callback_data=f"back_gold:{order_id}",
            ),
            InlineKeyboardButton(
                "❌ Bekor qilish",
                callback_data=f"cancel:{order_id}",
            ),
        ],
    ])


def payment_keyboard(order_id):
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "❌ Buyurtmani bekor qilish",
                callback_data=f"cancel:{order_id}",
            )
        ],
        [
            InlineKeyboardButton(
                "⬅️ Orqaga",
                callback_data=f"back_gold:{order_id}",
            )
        ],
    ])


def pass_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "🎟️ GOLD PASS — 139 999 so‘m",
                callback_data="pass:gold_pass",
            )
        ],
        [
            InlineKeyboardButton(
                "🎟️ GOLD PASS+ — 229 999 so‘m",
                callback_data="pass:gold_pass_plus",
            )
        ],
        [
            InlineKeyboardButton(
                "⭐ LVL PASS",
                callback_data="lvl_menu",
            )
        ],
        [
            InlineKeyboardButton(
                "⬅️ Orqaga",
                callback_data="back_main",
            )
        ],
    ])


def lvl_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "+1 LVL — 19 000 so‘m",
                callback_data="pass:lvl_1",
            )
        ],
        [
            InlineKeyboardButton(
                "+10 LVL — 135 000 so‘m",
                callback_data="pass:lvl_10",
            )
        ],
        [
            InlineKeyboardButton(
                "+20 LVL — 259 000 so‘m",
                callback_data="pass:lvl_20",
            )
        ],
        [
            InlineKeyboardButton(
                "+45 LVL — 449 000 so‘m",
                callback_data="pass:lvl_45",
            )
        ],
        [
            InlineKeyboardButton(
                "⬅️ Orqaga",
                callback_data="back_pass",
            )
        ],
    ])


async def show_payment_info(chat_id, order, context):
    text = (
        f"🧾 Buyurtma №{order['id']}\n\n"
        f"📦 Mahsulot: {order['product']}\n"
        f"💰 To‘lov: {order['amount']:,} so‘m\n\n"
    )

    if UZCARD_NUMBER:
        text += f"💳 Karta: {UZCARD_NUMBER}\n"

    if CARD_HOLDER:
        text += f"👤 Karta egasi: {CARD_HOLDER}\n"

    text += (
        "\nTo‘lovni amalga oshiring va chek rasmini "
        "shu chatga yuboring.\n\n"
        "⚠️ Chek yuborilgandan keyin admin to‘lovni tekshiradi."
    )

    await context.bot.send_message(
        chat_id=chat_id,
        text=text,
        reply_markup=payment_keyboard(order["id"]),
    )


async def send_pass_menu(chat_id, context):
    caption = (
        "❄️ WINTER SHINE\n\n"
        "🎟️ GOLD PASS — 139 999 so‘m\n"
        "🎟️ GOLD PASS+ — 229 999 so‘m\n\n"
        "⭐ LVL PASS uchun alohida tugmani bosing."
    )

    if WINTER_IMAGE.exists():
        with WINTER_IMAGE.open("rb") as photo:
            await context.bot.send_photo(
                chat_id=chat_id,
                photo=photo,
                caption=caption,
                reply_markup=pass_keyboard(),
            )
    else:
        await context.bot.send_message(
            chat_id=chat_id,
            text=caption,
            reply_markup=pass_keyboard(),
        )


async def create_pass_order(query, context, product_key):
    product, price = PASS_PRICES[product_key]

    order_id = new_order_id(context)
    user = query.from_user

    order = {
        "id": order_id,
        "user_id": user.id,
        "username": user.username or "",
        "name": user.full_name,
        "type": "pass",
        "product": product,
        "amount": price,
        "status": "waiting_receipt",
    }

    orders_dict(context)[order_id] = order
    context.user_data["active_order_id"] = order_id

    await query.message.reply_text(
        f"✅ Tanlangan mahsulot: {product}\n"
        f"💰 Narxi: {price:,} so‘m\n\n"
        "Buyurtmani davom ettirish uchun to‘lov tugmasini bosing.",
        reply_markup=order_action_keyboard(order_id),
    )


def admin_order_keyboard(order_id):
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "✅ To‘lov tasdiqlandi",
                callback_data=f"approve:{order_id}",
            )
        ],
        [
            InlineKeyboardButton(
                "❌ To‘lov rad etildi",
                callback_data=f"reject:{order_id}",
            )
        ],
    ])


def admin_delivery_keyboard(order_id):
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "✅ Yetkazib berildi",
                callback_data=f"delivered:{order_id}",
            )
        ]
    ])


# ===================== START VA HELP =====================

async def start(update: Update, context):
    context.user_data.clear()

    await update.message.reply_text(
        "💎 STANDOFF 2 GOLD SHOP 💎\n\n"
        "Assalomu alaykum! Botimizga xush kelibsiz! 👋\n\n"
        "🪙 Bu yerda Standoff 2 Gold va Gold Pass xarid "
        "qilishingiz mumkin.\n\n"
        "⚡ Tezkor buyurtma\n"
        "💰 Qulay narxlar\n"
        "✅ Ishonchli xizmat\n\n"
        "👇 Xarid qilish uchun quyidagi tugmalardan "
        "birini tanlang.\n\n"
        "🆘 Yordam: @Nurmuhammad_33",
        reply_markup=main_keyboard(),
    )


async def help_command(update: Update, context):
    await update.message.reply_text(
        "🆘 YORDAM\n\n"
        "Savollaringiz bo‘lsa, admin bilan bog‘laning:\n"
        "@Nurmuhammad_33",
        reply_markup=main_keyboard(),
    )


# ===================== GOLD BUYURTMA =====================

async def gold_menu(update: Update, context):
    context.user_data["state"] = "enter_gold_amount"

    await update.message.reply_text(
        "🪙 Qancha Gold olmoqchisiz?\n\n"
        "Gold miqdorini raqam bilan yuboring.\n"
        "Masalan: 500"
    )


async def calculate_gold(update: Update, context):
    if context.user_data.get("state") != "enter_gold_amount":
        return

    try:
        amount = int(update.message.text.strip())

        if amount <= 0 or amount > 1000000:
            raise ValueError

    except (ValueError, AttributeError):
        await update.message.reply_text(
            "❗ Iltimos, Gold miqdorini to‘g‘ri raqam bilan yuboring."
        )
        return

    total = amount * GOLD_PRICE
    order_id = new_order_id(context)

    order = {
        "id": order_id,
        "user_id": update.effective_user.id,
        "username": update.effective_user.username or "",
        "name": update.effective_user.full_name,
        "type": "gold",
        "gold_amount": amount,
        "product": f"{amount} Gold",
        "amount": total,
        "skin_name": G22_SKIN,
        "skin_price": amount * 1.25 + 0.33,
        "status": "waiting_receipt",
    }

    orders_dict(context)[order_id] = order
    context.user_data["active_order_id"] = order_id
    context.user_data["state"] = None

    await update.message.reply_text(
        f"🪙 Gold miqdori: {amount:,} G\n"
        f"💰 Kurs: 1 G = {GOLD_PRICE} so‘m\n"
        f"💳 Jami: {total:,} so‘m\n\n"
        "Davom etish uchun quyidagi tugmalardan foydalaning.",
        reply_markup=order_action_keyboard(order_id),
    )


# ===================== BEKOR QILISH VA ORQAGA =====================

async def cancel_order(query, context, order_id):
    order = orders_dict(context).get(order_id)

    if not order or order["user_id"] != query.from_user.id:
        await query.message.reply_text("Buyurtma topilmadi.")
        return

    if order["status"] != "waiting_receipt":
        await query.message.reply_text(
            "Bu buyurtmani hozir bekor qilib bo‘lmaydi. "
            "Admin bilan bog‘laning: @Nurmuhammad_33"
        )
        return

    order["status"] = "cancelled"

    if context.user_data.get("active_order_id") == order_id:
        context.user_data.pop("active_order_id", None)

    context.user_data["state"] = None

    await query.message.reply_text(
        f"❌ {order['product']} buyurtmasi bekor qilindi.",
        reply_markup=main_keyboard(),
    )


async def back_to_gold(query, context, order_id):
    order = orders_dict(context).get(order_id)

    if not order or order["user_id"] != query.from_user.id:
        await query.message.reply_text("Buyurtma topilmadi.")
        return

    if order["status"] != "waiting_receipt":
        await query.message.reply_text(
            "Bu buyurtmaga qaytib bo‘lmaydi."
        )
        return

    order["status"] = "cancelled"

    context.user_data["state"] = "enter_gold_amount"
    context.user_data.pop("active_order_id", None)

    await query.message.reply_text(
        "⬅️ Orqaga qaytdingiz.\n\n"
        "Yangi Gold miqdorini kiriting:"
    )


# ===================== TO‘LOV CHEKI =====================

async def photo_handler(update: Update, context):
    user = update.effective_user
    photo = update.message.photo[-1]

    # Admin yuborgan skin rasmini mijozga jo‘natish
    if user.id == ADMIN_ID:
        queue = context.bot_data.get("skin_photo_queue", deque())

        if not queue:
            await update.message.reply_text(
                "Hozir skin rasmini kutayotgan buyurtma yo‘q."
            )
            return

        order_id = queue.popleft()
        order = orders_dict(context).get(order_id)

        if not order or order["status"] != "waiting_skin_photo":
            await update.message.reply_text(
                "Bu buyurtma endi faol emas."
            )
            return

        try:
            await context.bot.send_photo(
                chat_id=order["user_id"],
                photo=photo.file_id,
                caption=(
                    f"✅ Buyurtma №{order_id}\n\n"
                    "🎉 Xaridingiz tayyor!\n"
                    "Skin skrinshoti:"
                ),
            )

            order["status"] = "completed"

            await update.message.reply_text(
                f"✅ Skin rasmi mijozga yuborildi. "
                f"Buyurtma №{order_id}"
            )

        except Exception:
            logger.exception("Skin rasmini yuborishda xatolik")
            await update.message.reply_text(
                "Rasmni mijozga yuborib bo‘lmadi."
            )

        return

    # Mijoz chek yubordi
    order_id = context.user_data.get("active_order_id")
    order = orders_dict(context).get(order_id)

    if not order or order["status"] != "waiting_receipt":
        await update.message.reply_text(
            "Avval buyurtma bering yoki faol buyurtmangizni tekshiring.",
            reply_markup=main_keyboard(),
        )
        return

    order["status"] = "waiting_admin_payment"

    username = (
        f"@{order['username']}"
        if order["username"]
        else "Username yo‘q"
    )

    admin_text = (
        f"🆕 YANGI TO‘LOV CHEKI\n\n"
        f"🧾 Buyurtma: #{order_id}\n"
        f"👤 Mijoz: {order['name']}\n"
        f"🔗 Username: {username}\n"
        f"🆔 User ID: {order['user_id']}\n"
        f"📦 Mahsulot: {order['product']}\n"
        f"💰 Summa: {order['amount']:,} so‘m\n\n"
        "⚠️ To‘lovni bank ilovasidan tekshiring."
    )

    await context.bot.send_photo(
        chat_id=ADMIN_ID,
        photo=photo.file_id,
        caption=admin_text,
        reply_markup=admin_order_keyboard(order_id),
    )

    await update.message.reply_text(
        "✅ Chekingiz adminga yuborildi.\n\n"
        "To‘lov tekshirilishini kuting.",
        reply_markup=main_keyboard(),
    )


# ===================== ADMIN VA MIJOZ TUGMALARI =====================

async def button_handler(update: Update, context):
    query = update.callback_query
    await query.answer()

    data = query.data

    if data.startswith("pass:"):
        if query.from_user.id == ADMIN_ID:
            return

        product_key = data.split(":", 1)[1]

        if product_key in PASS_PRICES:
            await create_pass_order(query, context, product_key)

        return

    if data == "lvl_menu":
        await query.message.reply_text(
            "⭐ LVL PASS turini tanlang:",
            reply_markup=lvl_keyboard(),
        )
        return

    if data == "back_pass":
        await send_pass_menu(query.message.chat_id, context)
        return

    if data == "back_main":
        await query.message.reply_text(
            "Asosiy menyu:",
            reply_markup=main_keyboard(),
        )
        return

    if data.startswith("pay:"):
        order_id = int(data.split(":")[1])
        order = orders_dict(context).get(order_id)

        if not order or order["user_id"] != query.from_user.id:
            await query.message.reply_text("Buyurtma topilmadi.")
            return

        if order["status"] != "waiting_receipt":
            await query.message.reply_text(
                "Bu buyurtma uchun to‘lov jarayoni yopilgan."
            )
            return

        await show_payment_info(
            query.message.chat_id,
            order,
            context,
        )
        return

    if data.startswith("cancel:"):
        order_id = int(data.split(":")[1])
        await cancel_order(query, context, order_id)
        return

    if data.startswith("back_gold:"):
        order_id = int(data.split(":")[1])
        await back_to_gold(query, context, order_id)
        return

    # Admin tugmalari
    if query.from_user.id != ADMIN_ID:
        return

    if data.startswith("approve:"):
        order_id = int(data.split(":")[1])
        order = orders_dict(context).get(order_id)

        if not order or order["status"] != "waiting_admin_payment":
            await query.message.reply_text(
                "Buyurtma topilmadi yoki oldin ko‘rib chiqilgan."
            )
            return

        order["status"] = "approved"

        if order["type"] == "gold":
            await context.bot.send_message(
                chat_id=order["user_id"],
                text=(
                    "✅ To‘lovingiz tasdiqlandi!\n\n"
                    f"🎮 Endi Marketga {G22_SKIN} skinini "
                    "quyidagi narxda joylang:\n\n"
                    f"💰 Narx: {order['skin_price']:.2f}\n\n"
                    "📸 Skin Marketga joylangandan keyin "
                    "skrinshotini shu yerga yuboring."
                ),
            )

            order["status"] = "waiting_market"

        else:
            order["status"] = "waiting_game_info"

            await context.bot.send_message(
                chat_id=order["user_id"],
                text=(
                    "✅ To‘lovingiz tasdiqlandi!\n\n"
                    "🎮 Iltimos, o‘yindagi hisob ID raqamingiz "
                    "va nikingizni bitta xabarda yuboring.\n\n"
                    "⚠️ Ma’lumotlarni xatosiz kiriting."
                ),
            )

        await query.message.reply_text(
            f"✅ #{order_id} to‘lov tasdiqlandi."
        )
        return

    if data.startswith("reject:"):
        order_id = int(data.split(":")[1])
        order = orders_dict(context).get(order_id)

        if not order or order["status"] != "waiting_admin_payment":
            await query.message.reply_text("Buyurtma topilmadi.")
            return

        order["status"] = "payment_rejected"

        await context.bot.send_message(
            chat_id=order["user_id"],
            text=(
                "❌ To‘lov tasdiqlanmadi.\n\n"
                "Iltimos, chek va to‘lov ma’lumotlarini "
                "tekshirib, admin bilan bog‘laning:\n"
                "@Nurmuhammad_33"
            ),
        )

        await query.message.reply_text(
            f"❌ #{order_id} to‘lov rad etildi."
        )
        return

    if data.startswith("delivered:"):
        order_id = int(data.split(":")[1])
        order = orders_dict(context).get(order_id)

        if not order or order["status"] != "waiting_delivery":
            await query.message.reply_text("Buyurtma topilmadi.")
            return

        order["status"] = "completed"

        await context.bot.send_message(
            chat_id=order["user_id"],
            text=(
                "🎉 Gold Pass hisobingizga muvaffaqiyatli "
                "yetkazib berildi!\n\n"
                "Xaridingiz uchun rahmat! ❤️"
            ),
        )

        await query.message.reply_text(
            f"✅ #{order_id} yetkazib berildi."
        )
        return


# ===================== MATNLI XABARLAR =====================

async def text_handler(update: Update, context):
    user = update.effective_user
    text = update.message.text.strip()

    if text == "🪙 Gold xarid qilish":
        await gold_menu(update, context)
        return

    if text == "🎟️ Gold Pass sotib olish":
        await pass_menu(update, context)
        return

    # Admin "feyk" deb yozsa
    if user.id == ADMIN_ID and text.lower() == "feyk":
        orders = orders_dict(context)

        waiting = [
            order for order in orders.values()
            if order["status"] == "waiting_skin_photo"
        ]

        if not waiting:
            await update.message.reply_text(
                "Feyk deb belgilash uchun buyurtma topilmadi."
            )
            return

        order = max(waiting, key=lambda x: x["id"])
        order["status"] = "waiting_market"

        queue = context.bot_data.get("skin_photo_queue", deque())
        try:
            queue.remove(order["id"])
        except ValueError:
            pass

        context.bot_data["skin_photo_queue"] = queue

        await context.bot.send_message(
            chat_id=order["user_id"],
            text=(
                "❌ Yuborgan Market skrinshotingiz qabul qilinmadi.\n\n"
                f"🎮 Iltimos, {USP_SKIN} skinini "
                "xuddi avvalgi narxda joylang.\n\n"
                f"💰 Narx: {order['skin_price']:.2f}\n\n"
                "📸 Yangi skrinshotni yuboring."
            ),
        )

        await update.message.reply_text(
            f"❌ #{order['id']} mijozga qayta yuborildi."
        )
        return

    # Gold miqdori kiritilayotgan bo‘lsa
    if context.user_data.get("state") == "enter_gold_amount":
        await calculate_gold(update, context)
        return

    # Pass uchun ID va nickname
    order_id = context.user_data.get("active_order_id")
    order = orders_dict(context).get(order_id)

    if order and order["type"] == "pass":
        if order["status"] == "waiting_game_info":
            order["game_info"] = text
            order["status"] = "waiting_delivery"

            username = (
                f"@{order['username']}"
                if order["username"]
                else "Username yo‘q"
            )

            await context.bot.send_message(
                chat_id=ADMIN_ID,
                text=(
                    f"🎟️ PASS BUYURTMASI\n\n"
                    f"🧾 Buyurtma: #{order_id}\n"
                    f"👤 Mijoz: {order['name']}\n"
                    f"🔗 Username: {username}\n"
                    f"🆔 User ID: {order['user_id']}\n"
                    f"📦 Mahsulot: {order['product']}\n"
                    f"💰 To‘lov: {order['amount']:,} so‘m\n\n"
                    f"🎮 O‘yin ID va nik:\n{text}"
                ),
                reply_markup=admin_delivery_keyboard(order_id),
            )

            await update.message.reply_text(
                "✅ Ma’lumotlaringiz adminga yuborildi.\n"
                "Yetkazib berilishini kuting.",
                reply_markup=main_keyboard(),
            )
            return

    # Mijoz Market skrinshoti yuborganidan keyingi xabarlar
    active_id = context.user_data.get("active_order_id")
    active_order = orders_dict(context).get(active_id)

    if active_order and active_order["status"] == "waiting_market":
        await update.message.reply_text(
            "📸 Iltimos, Market skrinshotini rasm shaklida yuboring."
        )
        return

    await update.message.reply_text(
        "Kerakli xizmatni tanlang yoki /start buyrug‘ini yuboring.",
        reply_markup=main_keyboard(),
    )


# ===================== MARKET SKRINSHOTI =====================

async def market_photo_handler(update: Update, context):
    user = update.effective_user

    if user.id == ADMIN_ID:
        return

    order_id = context.user_data.get("active_order_id")
    order = orders_dict(context).get(order_id)

    if not order or order["type"] != "gold":
        return

    if order["status"] != "waiting_market":
        return

    order["status"] = "waiting_skin_photo"

    if "skin_photo_queue" not in context.bot_data:
        context.bot_data["skin_photo_queue"] = deque()

    context.bot_data["skin_photo_queue"].append(order_id)

    username = (
        f"@{order['username']}"
        if order["username"]
        else "Username yo‘q"
    )

    await context.bot.send_photo(
        chat_id=ADMIN_ID,
        photo=update.message.photo[-1].file_id,
        caption=(
            f"📸 MARKET SKRINSHOTI\n\n"
            f"🧾 Buyurtma: #{order_id}\n"
            f"👤 Mijoz: {order['name']}\n"
            f"🔗 Username: {username}\n"
            f"🆔 User ID: {order['user_id']}\n"
            f"📦 Mahsulot: {order['product']}\n\n"
            "📸 Endi xarid qilingan skinning "
            "skrinshotini yuboring."
        ),
    )

    await update.message.reply_text(
        "✅ Market skrinshotingiz adminga yuborildi.\n"
        "Tekshirilishini kuting."
    )


# ===================== ASOSIY ISHGA TUSHIRISH =====================

def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN sozlanmagan!")

    application = Application.builder().token(BOT_TOKEN).build()

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))

    application.add_handler(
        CallbackQueryHandler(button_handler)
    )

    application.add_handler(
        MessageHandler(
            filters.PHOTO & ~filters.User(ADMIN_ID),
            market_photo_handler,
        )
    )

    application.add_handler(
        MessageHandler(
            filters.PHOTO,
            photo_handler,
        )
    )

    application.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            text_handler,
        )
    )

    logger.info("Bot ishga tushdi.")
    application.run_polling()


if __name__ == "__main__":
    main()






