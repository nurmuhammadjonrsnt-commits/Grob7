import os
import logging
from pathlib import Path
from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup,
    ReplyKeyboardMarkup, KeyboardButton
)
from telegram.ext import (
    Application, CommandHandler, MessageHandler, CallbackQueryHandler,
    ContextTypes, filters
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
    level=logging.INFO
)
logger = logging.getLogger(__name__)


# ===================== YORDAMCHI FUNKSIYALAR =====================
def orders_dict(context: ContextTypes.DEFAULT_TYPE):
    if "orders" not in context.bot_data:
        context.bot_data["orders"] = {}
    return context.bot_data["orders"]


def new_order_id(context: ContextTypes.DEFAULT_TYPE) -> int:
    current = context.bot_data.get("last_order_id", 1000) + 1
    context.bot_data["last_order_id"] = current
    return current


def main_keyboard():
    return ReplyKeyboardMarkup(
        [
            [KeyboardButton("🪙 Gold xarid qilish")],
            [KeyboardButton("🎟️ Gold Pass sotib olish")],
        ],
        resize_keyboard=True
    )


def pass_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🎟️ GOLD PASS — 139 999 so‘m", callback_data="pass:gold_pass")],
        [InlineKeyboardButton("🎟️ GOLD PASS+ — 229 999 so‘m", callback_data="pass:gold_pass_plus")],
        [InlineKeyboardButton("⭐ LVL PASS", callback_data="lvl_menu")],
        [InlineKeyboardButton("⬅️ Orqaga", callback_data="back_main")],
    ])


def lvl_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("+1 LVL — 19 000 so‘m", callback_data="pass:lvl_1")],
        [InlineKeyboardButton("+10 LVL — 135 000 so‘m", callback_data="pass:lvl_10")],
        [InlineKeyboardButton("+20 LVL — 259 000 so‘m", callback_data="pass:lvl_20")],
        [InlineKeyboardButton("+45 LVL — 449 000 so‘m", callback_data="pass:lvl_45")],
        [InlineKeyboardButton("⬅️ Orqaga", callback_data="back_pass")],
    ])


async def show_payment_info(chat_id: int, order: dict, context: ContextTypes.DEFAULT_TYPE):
    card_text = (
        f"🧾 Buyurtma №{order['id']}\n\n"
        f"📦 Mahsulot: {order['product']}\n"
        f"💰 To‘lov: {order['amount']:,} so‘m\n\n"
    )
    if UZCARD_NUMBER:
        card_text += f"💳 Karta: {UZCARD_NUMBER}\n"
    if CARD_HOLDER:
        card_text += f"👤 Karta egasi: {CARD_HOLDER}\n"
    card_text += "\nTo‘lovni amalga oshirib, chek rasmini shu yerga yuboring."
    await context.bot.send_message(chat_id=chat_id, text=card_text)


async def send_pass_menu(chat_id: int, context: ContextTypes.DEFAULT_TYPE):
    caption = (
        "❄️ WINTER SHINE 〽️\n\n"
        "🎟️ GOLD PASS — 139 999 so‘m\n"
        "🎟️ GOLD PASS+ — 229 999 so‘m\n\n"
        "⭐ LVL PASS uchun alohida tugmani bosing."
    )
    if WINTER_IMAGE.exists():
        with WINTER_IMAGE.open("rb") as photo:
            await context.bot.send_photo(
                chat_id=chat_id, photo=photo,
                caption=caption, reply_markup=pass_keyboard()
            )
    else:
        await context.bot.send_message(
            chat_id=chat_id,
            text=caption + "\n\n(Rasm topilmadi: IMG_3508.jpeg faylini main.py yoniga yuklang.)",
            reply_markup=pass_keyboard()
        )


async def create_pass_order(
    query, context: ContextTypes.DEFAULT_TYPE, product_key: str
):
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
        "Buyurtmani davom ettirish uchun quyidagi tugmani bosing.",
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("💳 Buyurtmani tasdiqlash", callback_data=f"pay:{order_id}")
        ]])
    )


# ===================== MIJOZ BUYRUQLARI =====================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text(
        "Assalomu alaykum! Kerakli xizmatni tanlang:",
        reply_markup=main_keyboard()
    )


async def gold_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["state"] = "enter_gold_amount"
    await update.message.reply_text(
        "🪙 Qancha Gold olmoqchisiz? Miqdorini raqam bilan yuboring."
    )


async def pass_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await send_pass_menu(update.effective_chat.id, context)


async def calculate_gold(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if context.user_data.get("state") != "enter_gold_amount":
        return
    try:
        amount = int(update.message.text.strip())
        if amount <= 0 or amount > 1000000:
            raise ValueError
    except (ValueError, AttributeError):
        await update.message.reply_text(
            "Iltimos, Gold miqdorini to‘g‘ri raqam bilan yuboring."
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
        f"💳 Jami: {total:,} so‘m",
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("💳 Buyurtma berish", callback_data=f"pay:{order_id}")
        ]])
    )
    # ===================== TUGMALAR =====================
async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data

    if data == "back_main":
        await query.message.reply_text(
            "Asosiy menyu:", reply_markup=main_keyboard()
        )
        return

    if data == "back_pass":
        await send_pass_menu(query.message.chat_id, context)
        return

    if data == "lvl_menu":
        await query.message.reply_text(
            "⭐ LVL PASS turini tanlang:",
            reply_markup=lvl_keyboard()
        )
        return

    if data.startswith("pass:"):
        key = data.split(":", 1)[1]
        if key in PASS_PRICES:
            await create_pass_order(query, context, key)
        return

    if data.startswith("pay:"):
        order_id = int(data.split(":", 1)[1])
        order = orders_dict(context).get(order_id)

        if not order or order["user_id"] != query.from_user.id:
            await query.message.reply_text("Buyurtma topilmadi.")
            return

        await show_payment_info(query.message.chat_id, order, context)
        return

    if data.startswith("approve:"):
        if query.from_user.id != ADMIN_ID:
            return

        order_id = int(data.split(":", 1)[1])
        order = orders_dict(context).get(order_id)
        if not order:
            await query.message.reply_text("Buyurtma topilmadi.")
            return

        order["status"] = "approved"
        await query.edit_message_reply_markup(reply_markup=None)

        user_id = order["user_id"]
        if order["type"] == "pass":
            context.application.user_data[user_id]["state"] = "pass_waiting_id"
            context.application.user_data[user_id]["active_order_id"] = order_id
            await context.bot.send_message(
                chat_id=user_id,
                text=(
                    "✅ To‘lovingiz tasdiqlandi!\n\n"
                    "🎮 Iltimos, o‘yindagi hisob ID raqamingiz va nikingizni yuboring.\n\n"
                    "⚠️ Ma’lumotlarni xatosiz kiriting."
                )
            )
        else:
            order["status"] = "waiting_market"
            await context.bot.send_message(
                chat_id=user_id,
                text=(
                    "✅ To‘lovingiz tasdiqlandi!\n\n"
                    f"🎮 Marketga {G22_SKIN} skinini "
                    f"{order['skin_price']:.2f} narxda joylang.\n"
                    "📸 E’lon skrinshotini yuboring."
                )
            )
        return

    if data.startswith("reject:"):
        if query.from_user.id != ADMIN_ID:
            return

        order_id = int(data.split(":", 1)[1])
        order = orders_dict(context).get(order_id)
        if not order:
            await query.message.reply_text("Buyurtma topilmadi.")
            return

        order["status"] = "rejected"
        await query.edit_message_reply_markup(reply_markup=None)
        await context.bot.send_message(
            chat_id=order["user_id"],
            text="❌ To‘lov tasdiqlanmadi. Iltimos, admin bilan bog‘laning."
        )
        return

    if data.startswith("sendproof:"):
        if query.from_user.id != ADMIN_ID:
            return

        order_id = int(data.split(":", 1)[1])
        order = orders_dict(context).get(order_id)
        if not order or not order.get("proof_file_id"):
            await query.message.reply_text("Xarid rasmi topilmadi.")
            return

        await context.bot.send_photo(
            chat_id=order["user_id"],
            photo=order["proof_file_id"],
            caption=f"✅ {order['product']} xaridingiz bajarildi!"
        )
        order["status"] = "completed"
        await query.message.reply_text("Rasm mijozga yuborildi.")
        return


# ===================== RASMLAR =====================
async def photo_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    photo = update.message.photo[-1]
    orders = orders_dict(context)

    # Admin mijozga xarid isbotini yuboradi
    if user.id == ADMIN_ID:
        if context.user_data.get("admin_waiting_proof"):
            order_id = context.user_data.pop("admin_waiting_proof")
            order = orders.get(order_id)
            if order:
                order["proof_file_id"] = photo.file_id
                await update.message.reply_text(
                    f"📸 Rasm saqlandi. Buyurtma №{order_id}",
                    reply_markup=InlineKeyboardMarkup([[
                        InlineKeyboardButton(
                            "📨 Mijozga yuborish",
                            callback_data=f"sendproof:{order_id}"
                        )
                    ]])
                )
            return

        return

    order_id = context.user_data.get("active_order_id")
    order = orders.get(order_id) if order_id else None

    if not order:
        await update.message.reply_text("Avval buyurtma bering.")
        return

    if order["status"] == "waiting_receipt":
        order["receipt_file_id"] = photo.file_id
        order["status"] = "waiting_admin"
        keyboard = InlineKeyboardMarkup([[
            InlineKeyboardButton("✅ Tasdiqlash", callback_data=f"approve:{order_id}"),
            InlineKeyboardButton("❌ Rad etish", callback_data=f"reject:{order_id}")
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
            reply_markup=keyboard
        )
        await update.message.reply_text(
            "✅ Chekingiz adminga yuborildi. To‘lov tekshirilmoqda."
        )
        return

    if order["status"] == "waiting_market":
        order["market_file_id"] = photo.file_id
        await context.bot.send_photo(
            chat_id=ADMIN_ID,
            photo=photo.file_id,
            caption=(
                f"🎮 Market e’loni\n"
                f"Buyurtma: №{order_id}\n"
                f"Mijoz: {order['name']}\n"
                f"Gold: {order['gold_amount']} G\n"
                f"Skin: {order['skin_name']}\n"
                f"Narx: {order['skin_price']:.2f}"
            )
        )
        await update.message.reply_text(
            "📸 Skrinshot adminga yuborildi. Tekshirilmoqda."
        )
        return


# ===================== MATN XABARLARI =====================
async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    text = update.message.text.strip()

    if user.id == ADMIN_ID:
        await admin_text(update, context)
        return

    if context.user_data.get("state") == "pass_waiting_id":
        order_id = context.user_data.get("active_order_id")
        order = orders_dict(context).get(order_id)
        if order:
            order["game_info"] = text
            await context.bot.send_message(
                chat_id=ADMIN_ID,
                text=(
                    f"🎟️ PASS BUYURTMASI №{order_id}\n"
                    f"Mijoz: {order['name']}\n"
                    f"Mahsulot: {order['product']}\n"
                    f"Hisob ID va nik: {text}"
                )
            )
            await update.message.reply_text(
                "✅ Ma’lumotlaringiz adminga yuborildi."
            )
            context.user_data["state"] = None
        return

    if text == "🪙 Gold xarid qilish":
        await gold_menu(update, context)
        return

    if text == "🎟️ Gold Pass sotib olish":
        await pass_menu(update, context)
        return

    await calculate_gold(update, context)
    # ===================== ADMIN XABARLARI =====================
async def admin_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip().lower()
    orders = orders_dict(context)

    if text == "feyk":
        candidates = [
            order for order in orders.values()
            if order["type"] == "gold"
            and order["status"] == "waiting_market"
            and order.get("market_file_id")
        ]

        if not candidates:
            await update.message.reply_text(
                "Tekshiriladigan Market skrinshoti topilmadi."
            )
            return

        order = max(candidates, key=lambda item: item["id"])
        order["skin_name"] = USP_SKIN

        await context.bot.send_message(
            chat_id=order["user_id"],
            text=(
                "❌ Bu e’lon qabul qilinmadi.\n\n"
                f"🎮 Iltimos, {USP_SKIN} skinini "
                f"{order['skin_price']:.2f} narxda joylang.\n"
                "📸 Yangi skrinshotni yuboring."
            )
        )
        await update.message.reply_text(
            f"✅ Buyurtma №{order['id']} uchun yangi skin yuborildi."
        )
        return

    if text.startswith("proof "):
        try:
            order_id = int(text.split()[1])
        except (IndexError, ValueError):
            await update.message.reply_text(
                "Format: proof 1001"
            )
            return

        order = orders.get(order_id)
        if not order:
            await update.message.reply_text("Buyurtma topilmadi.")
            return

        context.user_data["admin_waiting_proof"] = order_id
        await update.message.reply_text(
            f"📸 Buyurtma №{order_id} uchun xarid rasmini yuboring."
        )
        return

    await update.message.reply_text(
        "Admin buyruqlari:\n"
        "• feyk — oxirgi Market e’lonini qaytarish\n"
        "• proof 1001 — mijozga xarid rasmini yuborish"
    )


# ===================== BOTNI ISHGA TUSHIRISH =====================
def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN sozlanmagan.")

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(button_handler))
    app.add_handler(MessageHandler(filters.PHOTO, photo_handler))
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, text_handler)
    )

    logger.info("Bot ishga tushdi.")
    app.run_polling()


if __name__ == "__main__":
    main()




