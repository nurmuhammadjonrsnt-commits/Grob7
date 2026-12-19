import os
import logging
from pathlib import Path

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

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_ID = int(os.getenv("ADMIN_CHAT_ID", "8444511271"))

UZCARD_NUMBER = os.getenv("UZCARD_NUMBER", "").strip()
CARD_HOLDER = os.getenv("CARD_HOLDER", "").strip()

GOLD_PRICE = 110

IMAGE_PATH = Path(__file__).resolve().parent / "IMG_3508.jpeg"

PASS_PRICES = {
    "gold_pass": ("GOLD PASS", 139999),
    "gold_pass_plus": ("GOLD PASS+", 229999),
    "lvl_1": ("LVL PASS +1 LVL", 19000),
    "lvl_10": ("LVL PASS +10 LVL", 135000),
    "lvl_20": ("LVL PASS +20 LVL", 259000),
    "lvl_45": ("LVL PASS +45 LVL", 449000),
}

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def get_orders(context):
    return context.bot_data.setdefault("orders", {})


def next_order_id(context):
    number = context.bot_data.get("last_order_id", 1000) + 1
    context.bot_data["last_order_id"] = number
    return number


def main_keyboard():
    return ReplyKeyboardMarkup(
        [
            [KeyboardButton("🪙 Gold xarid qilish")],
            [KeyboardButton("🎟️ Gold Pass sotib olish")],
        ],
        resize_keyboard=True,
    )


def pass_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(
            "🎟️ GOLD PASS — 139 999 so‘m",
            callback_data="pass:gold_pass"
        )],
        [InlineKeyboardButton(
            "🎟️ GOLD PASS+ — 229 999 so‘m",
            callback_data="pass:gold_pass_plus"
        )],
        [InlineKeyboardButton(
            "⭐ LVL PASS",
            callback_data="lvl_menu"
        )],
        [InlineKeyboardButton(
            "⬅️ Orqaga",
            callback_data="back_main"
        )],
    ])


def lvl_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(
            "+1 LVL — 19 000 so‘m",
            callback_data="pass:lvl_1"
        )],
        [InlineKeyboardButton(
            "+10 LVL — 135 000 so‘m",
            callback_data="pass:lvl_10"
        )],
        [InlineKeyboardButton(
            "+20 LVL — 259 000 so‘m",
            callback_data="pass:lvl_20"
        )],
        [InlineKeyboardButton(
            "+45 LVL — 449 000 so‘m",
            callback_data="pass:lvl_45"
        )],
        [InlineKeyboardButton(
            "⬅️ Orqaga",
            callback_data="back_pass"
        )],
    ])


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()

    await update.message.reply_text(
        "Assalomu alaykum!\n\nKerakli xizmatni tanlang:",
        reply_markup=main_keyboard(),
    )


async def show_pass(chat_id, context):
    caption = (
        "❄️ WINTER SHINE 〽️\n\n"
        "🎟️ GOLD PASS — 139 999 so‘m\n"
        "🎟️ GOLD PASS+ — 229 999 so‘m\n\n"
        "⭐ LVL PASS uchun tugmani bosing."
    )

    if IMAGE_PATH.exists():
        with IMAGE_PATH.open("rb") as photo:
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


async def send_payment(chat_id, order, context):
    message = (
        f"🧾 Buyurtma №{order['id']}\n\n"
        f"📦 Mahsulot: {order['product']}\n"
        f"💰 To‘lov: {order['amount']:,} so‘m\n\n"
    )

    if UZCARD_NUMBER:
        message += f"💳 Karta: {UZCARD_NUMBER}\n"

    if CARD_HOLDER:
        message += f"👤 Karta egasi: {CARD_HOLDER}\n"

    message += "\nTo‘lovni amalga oshiring va chek rasmini yuboring."

    await context.bot.send_message(chat_id, message)


async def create_pass_order(update, context, product_key):
    product, price = PASS_PRICES[product_key]
    user = update.effective_user
    order_id = next_order_id(context)

    order = {
        "id": order_id,
        "user_id": user.id,
        "name": user.full_name,
        "username": user.username or "",
        "product": product,
        "amount": price,
        "type": "pass",
        "status": "waiting_receipt",
    }

    get_orders(context)[order_id] = order
    context.user_data["active_order_id"] = order_id

    await update.callback_query.message.reply_text(
        f"✅ Tanlangan mahsulot: {product}\n"
        f"💰 Narxi: {price:,} so‘m",
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton(
                "💳 Buyurtmani tasdiqlash",
                callback_data=f"pay:{order_id}",
            )
        ]]),
    )
async def button_handler(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    query = update.callback_query
    await query.answer()
    data = query.data

    if data == "back_main":
        await query.message.reply_text(
            "Asosiy menyu:",
            reply_markup=main_keyboard(),
        )
        return

    if data == "back_pass":
        await show_pass(query.message.chat_id, context)
        return

    if data == "lvl_menu":
        await query.message.reply_text(
            "⭐ LVL PASS turini tanlang:",
            reply_markup=lvl_keyboard(),
        )
        return

    if data.startswith("pass:"):
        key = data.split(":", 1)[1]

        if key in PASS_PRICES:
            await create_pass_order(query, context, key)

        return

    if data.startswith("pay:"):
        order_id = int(data.split(":", 1)[1])
        order = get_orders(context).get(order_id)

        if not order or order["user_id"] != query.from_user.id:
            await query.message.reply_text("Buyurtma topilmadi.")
            return

        if order["status"] != "waiting_receipt":
            await query.message.reply_text(
                "Bu buyurtma uchun to‘lov jarayoni boshlangan."
            )
            return

        await send_payment(query.message.chat_id, order, context)
        return

    if data.startswith("approve:"):
        if query.from_user.id != ADMIN_ID:
            return

        order_id = int(data.split(":", 1)[1])
        order = get_orders(context).get(order_id)

        if not order or order["status"] != "waiting_admin":
            await query.message.reply_text("Buyurtma topilmadi.")
            return

        order["status"] = "approved"
        await query.edit_message_reply_markup(reply_markup=None)

        if order["type"] == "pass":
            order["status"] = "waiting_id"

            await context.bot.send_message(
                order["user_id"],
                "✅ To‘lovingiz tasdiqlandi!\n\n"
                "🎮 Iltimos, o‘yindagi hisob ID raqamingiz "
                "va nikingizni bitta xabarda yuboring.\n\n"
                "⚠️ Ma’lumotlarni xatosiz kiriting.",
            )

        else:
            order["status"] = "waiting_market"
            order["skin_name"] = "G22 Adam (Nakleykali)"
            order["skin_price"] = (
                order["gold_amount"] * 1.25 + 0.33
            )

            await context.bot.send_message(
                order["user_id"],
                "✅ To‘lovingiz tasdiqlandi!\n\n"
                "🎮 Marketga G22 Adam (Nakleykali) skinini "
                f"{order['skin_price']:.2f} narxda joylang.\n"
                "📸 E’lon skrinshotini yuboring.",
            )

        return

    if data.startswith("reject:"):
        if query.from_user.id != ADMIN_ID:
            return

        order_id = int(data.split(":", 1)[1])
        order = get_orders(context).get(order_id)

        if not order or order["status"] != "waiting_admin":
            await query.message.reply_text("Buyurtma topilmadi.")
            return

        order["status"] = "rejected"
        await query.edit_message_reply_markup(reply_markup=None)

        await context.bot.send_message(
            order["user_id"],
            "❌ To‘lov tasdiqlanmadi.\n"
            "Iltimos, admin bilan bog‘laning.",
        )
        return

    if data.startswith("delivered:"):
        if query.from_user.id != ADMIN_ID:
            return

        order_id = int(data.split(":", 1)[1])
        order = get_orders(context).get(order_id)

        if (
            not order
            or order["type"] != "pass"
            or order["status"] != "ready_delivery"
        ):
            await query.message.reply_text(
                "Buyurtma yetkazib berishga tayyor emas."
            )
            return

        order["status"] = "completed"

        await context.bot.send_message(
            order["user_id"],
            "🎉 Gold Pass hisobingizga muvaffaqiyatli "
            "yetkazib berildi!\n\n"
            "Xaridingiz uchun rahmat! ❤️",
        )

        await query.edit_message_reply_markup(reply_markup=None)
        await query.message.reply_text(
            f"✅ №{order_id} mijozga yetkazib berildi."
        )
        return

    if data.startswith("sendproof:"):
        if query.from_user.id != ADMIN_ID:
            return

        order_id = int(data.split(":", 1)[1])
        order = get_orders(context).get(order_id)

        if not order or not order.get("proof_file_id"):
            await query.message.reply_text("Rasm topilmadi.")
            return

        await context.bot.send_photo(
            chat_id=order["user_id"],
            photo=order["proof_file_id"],
            caption="✅ Gold xaridingiz bajarildi!",
        )

        order["status"] = "completed"
        await query.message.reply_text("Rasm mijozga yuborildi.")
        return


async def photo_handler(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    user = update.effective_user
    photo = update.message.photo[-1]
    orders = get_orders(context)

    if user.id == ADMIN_ID:
        order_id = context.user_data.get("proof_order")

        if order_id:
            order = orders.get(order_id)

            if order:
                order["proof_file_id"] = photo.file_id

                await update.message.reply_text(
                    f"📸 №{order_id} uchun rasm saqlandi.",
                    reply_markup=InlineKeyboardMarkup([[
                        InlineKeyboardButton(
                            "📨 Mijozga yuborish",
                            callback_data=f"sendproof:{order_id}",
                        )
                    ]]),
                )

            context.user_data.pop("proof_order", None)

        return

    order_id = context.user_data.get("active_order_id")
    order = orders.get(order_id) if order_id else None

    if not order:
        await update.message.reply_text("Avval buyurtma bering.")
        return

    if order["status"] == "waiting_receipt":
        order["status"] = "waiting_admin"
        order["receipt_file_id"] = photo.file_id

        keyboard = InlineKeyboardMarkup([[
            InlineKeyboardButton(
                "✅ Tasdiqlash",
                callback_data=f"approve:{order_id}",
            ),
            InlineKeyboardButton(
                "❌ Rad etish",
                callback_data=f"reject:{order_id}",
            ),
        ]])

        await context.bot.send_photo(
            chat_id=ADMIN_ID,
            photo=photo.file_id,
            caption=(
                f"🧾 Yangi to‘lov cheki\n"
                f"Buyurtma: №{order_id}\n"
                f"Mijoz: {order['name']}\n"
                f"Username: @{order['username'] or 'yo‘q'}\n"
                f"Mahsulot: {order['product']}\n"
                f"Summa: {order['amount']:,} so‘m"
            ),
            reply_markup=keyboard,
        )

        await update.message.reply_text(
            "✅ Chekingiz adminga yuborildi. "
            "To‘lov tekshirilmoqda."
        )
        return

    if order["status"] == "waiting_market":
        order["status"] = "market_sent"
        order["market_file_id"] = photo.file_id

        await context.bot.send_photo(
            chat_id=ADMIN_ID,
            photo=photo.file_id,
            caption=(
                f"🎮 Gold Market e’loni\n"
                f"Buyurtma: №{order_id}\n"
                f"Mijoz: {order['name']}\n"
                f"Mahsulot: {order['product']}\n"
                f"Skin: {order['skin_name']}\n"
                f"Narx: {order['skin_price']:.2f}"
            ),
        )

        await update.message.reply_text(
            "📸 Skrinshot adminga yuborildi. Tekshirilmoqda."
        )
        async def text_handler(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    user = update.effective_user
    message_text = update.message.text.strip()

    if user.id == ADMIN_ID:
        await admin_text(update, context)
        return

    order_id = context.user_data.get("active_order_id")
    order = get_orders(context).get(order_id) if order_id else None

    if (
        order
        and order["type"] == "pass"
        and order["status"] == "waiting_id"
    ):
        order["game_info"] = message_text
        order["status"] = "ready_delivery"

        keyboard = InlineKeyboardMarkup([[
            InlineKeyboardButton(
                "✅ Yetkazib berildi",
                callback_data=f"delivered:{order_id}",
            )
        ]])

        await context.bot.send_message(
            chat_id=ADMIN_ID,
            text=(
                f"🎟️ PASS BUYURTMASI №{order_id}\n\n"
                f"👤 Mijoz: {order['name']}\n"
                f"📦 Mahsulot: {order['product']}\n"
                f"🎮 ID va nik: {message_text}\n"
                f"💰 To‘lov: {order['amount']:,} so‘m\n\n"
                "Passni mijoz hisobiga yetkazib bergach, "
                "tugmani bosing."
            ),
            reply_markup=keyboard,
        )

        await update.message.reply_text(
            "✅ Ma’lumotlaringiz adminga yuborildi. "
            "Buyurtmangiz bajarilmoqda."
        )
        return

    if message_text == "🪙 Gold xarid qilish":
        context.user_data["state"] = "gold_amount"

        await update.message.reply_text(
            "🪙 Qancha Gold olmoqchisiz? "
            "Miqdorini raqam bilan yuboring."
        )
        return

    if message_text == "🎟️ Gold Pass sotib olish":
        await show_pass(update.effective_chat.id, context)
        return

    if context.user_data.get("state") == "gold_amount":
        try:
            amount = int(message_text)

            if amount <= 0 or amount > 1000000:
                raise ValueError

        except ValueError:
            await update.message.reply_text(
                "Iltimos, Gold miqdorini to‘g‘ri raqam bilan yuboring."
            )
            return

        order_id = next_order_id(context)
        total = amount * GOLD_PRICE

        order = {
            "id": order_id,
            "user_id": user.id,
            "name": user.full_name,
            "username": user.username or "",
            "product": f"{amount} Gold",
            "gold_amount": amount,
            "amount": total,
            "type": "gold",
            "status": "waiting_receipt",
            "skin_name": "G22 Adam (Nakleykali)",
        }

        get_orders(context)[order_id] = order
        context.user_data["active_order_id"] = order_id
        context.user_data["state"] = None

        await update.message.reply_text(
            f"🪙 Gold: {amount:,} G\n"
            f"💰 Kurs: 1 G = {GOLD_PRICE} so‘m\n"
            f"💳 Jami: {total:,} so‘m",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton(
                    "💳 Buyurtma berish",
                    callback_data=f"pay:{order_id}",
                )
            ]]),
        )
        return

    await update.message.reply_text(
        "Kerakli xizmatni menyudan tanlang.",
        reply_markup=main_keyboard(),
    )


async def admin_text(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    command = update.message.text.strip().lower()
    orders = get_orders(context)

    if command == "feyk":
        candidates = [
            order for order in orders.values()
            if order["type"] == "gold"
            and order["status"] == "market_sent"
        ]

        if not candidates:
            await update.message.reply_text(
                "Market skrinshoti topilmadi."
            )
            return

        order = max(candidates, key=lambda item: item["id"])
        order["status"] = "waiting_market"
        order["skin_name"] = "USP Corrode (Nakleykali)"

        await context.bot.send_message(
            order["user_id"],
            "❌ E’lon qabul qilinmadi.\n\n"
            "Iltimos, USP Corrode (Nakleykali) skinini "
            f"{order['skin_price']:.2f} narxda joylang.\n"
            "📸 Yangi skrinshot yuboring.",
        )

        await update.message.reply_text(
            f"✅ №{order['id']} buyurtmaga yangi skin yuborildi."
        )
        return

    if command.startswith("proof "):
        try:
            order_id = int(command.split()[1])
        except (IndexError, ValueError):
            await update.message.reply_text("Format: proof 1001")
            return

        order = orders.get(order_id)

        if not order or order["type"] != "gold":
            await update.message.reply_text("Gold buyurtmasi topilmadi.")
            return

        context.user_data["proof_order"] = order_id

        await update.message.reply_text(
            f"📸 №{order_id} buyurtma uchun xarid rasmini yuboring."
        )
        return

    await update.message.reply_text(
        "Admin buyruqlari:\n\n"
        "• feyk — Market e’lonini qaytarish\n"
        "• proof 1001 — Gold xarid rasmini yuborish"
    )


def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN sozlanmagan!")

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(button_handler))
    app.add_handler(MessageHandler(filters.PHOTO, photo_handler))
    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            text_handler,
        )
    )

    logger.info("Bot ishga tushdi!")
    app.run_polling()


if __name__ == "__main__":
    main()
