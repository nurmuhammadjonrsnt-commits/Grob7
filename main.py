
import os
import logging

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    ReplyKeyboardMarkup,
)
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

# =====================================
# SOZLAMALAR
# =====================================

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_CHAT_ID", "8444511271"))

UZCARD_NUMBER = os.getenv("UZCARD_NUMBER", "")
CARD_HOLDER = os.getenv("CARD_HOLDER", "")

PRICE = 110

G22_SKIN = "G22 Adam (Nakleykali)"
USP_SKIN = "USP Corrode (Nakleykali)"

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

# =====================================
# BUYURTMALAR
# =====================================

def get_orders(context):
    if "orders" not in context.bot_data:
        context.bot_data["orders"] = {}

    return context.bot_data["orders"]


# =====================================
# START
# =====================================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()

    keyboard = [
        ["🪙 Gold xarid qilish"]
    ]

    await update.message.reply_text(
        "🎮 Standoff 2 Gold Shop botiga xush kelibsiz!\n\n"
        "Gold xarid qilish uchun quyidagi tugmani bosing.",
        reply_markup=ReplyKeyboardMarkup(
            keyboard,
            resize_keyboard=True
        )
    )


# =====================================
# GOLD XARID QILISH
# =====================================

async def gold(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["awaiting_quantity"] = True

    await update.message.reply_text(
        "🪙 Gold xarid qilish\n\n"
        "💰 1 Gold = 110 so‘m\n\n"
        "Qancha Gold xarid qilmoqchisiz?\n"
        "Gold miqdorini kiriting."
    )


async def calculate(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.user_data.get("awaiting_quantity"):
        return

    try:
        quantity = int(update.message.text.strip())

        if quantity <= 0 or quantity > 100000:
            raise ValueError

    except ValueError:
        await update.message.reply_text(
            "❌ Iltimos, Gold miqdorini to‘g‘ri kiriting."
        )
        return

    total = quantity * PRICE

    context.user_data["quantity"] = quantity
    context.user_data["total"] = total
    context.user_data["awaiting_quantity"] = False

    keyboard = [
        [
            InlineKeyboardButton(
                "✅ Buyurtma berish",
                callback_data="order"
            )
        ]
    ]

    await update.message.reply_text(
        "🪙 Buyurtma ma’lumotlari\n\n"
        f"Gold miqdori: {quantity} G\n"
        f"1 Gold: {PRICE} so‘m\n"
        f"💰 Jami: {total:,} so‘m\n\n"
        "Buyurtmani davom ettirish uchun tugmani bosing.",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


# =====================================
# BUYURTMA BERISH
# =====================================

async def order(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id

    quantity = context.user_data.get("quantity")
    total = context.user_data.get("total")

    if not quantity or not total:
        await query.message.reply_text(
            "❌ Buyurtma ma’lumotlari topilmadi. Qaytadan boshlang."
        )
        return

    orders = get_orders(context)

    orders[str(user_id)] = {
        "quantity": quantity,
        "total": total,
        "status": "waiting_payment",
        "skin_price": None,
        "skin_name": G22_SKIN,
    }

    await query.message.reply_text(
        "💳 TO‘LOV MA’LUMOTLARI\n\n"
        f"💰 To‘lov: {total:,} so‘m\n"
        f"💳 Karta: {UZCARD_NUMBER}\n"
        f"👤 Karta egasi: {CARD_HOLDER}\n\n"
        "To‘lovni amalga oshiring va chek rasmini botga yuboring.\n\n"
        "❌ Bekor qilish uchun /bekor buyrug‘ini bosing."
    )


# =====================================
# ADMIN TASDIQLASH / RAD ETISH
# =====================================

async def admin_decision(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    query = update.callback_query
    await query.answer()

    if query.from_user.id != ADMIN_ID:
        return

    action, client_id = query.data.split(":", 1)

    orders = get_orders(context)
    data = orders.get(client_id)

    if not data:
        await query.message.reply_text("❌ Buyurtma topilmadi.")
        return

    if data["status"] != "waiting_payment_review":
        await query.message.reply_text(
            "Bu buyurtma allaqachon ko‘rib chiqilgan."
        )
        return

    if action == "approve":

        data["status"] = "waiting_market"

        quantity = data["quantity"]

        # Skin narxi formulasi
        skin_price = quantity * 1.25 + 0.33

        data["skin_price"] = skin_price
        data["skin_name"] = G22_SKIN

        await context.bot.send_message(
            chat_id=int(client_id),
            text=(
                "✅ To‘lovingiz tasdiqlandi!\n\n"
                f"🎮 Skin: {G22_SKIN}\n\n"
                "Standoff 2 Marketga ushbu skinni joylang.\n\n"
                f"💰 Narxi: {skin_price:.2f} Gold\n\n"
                "Skinni Marketga joylaganingizdan so‘ng "
                "skrinshotini botga yuboring."
            )
        )

        await query.message.reply_text(
            "✅ To‘lov tasdiqlandi. Mijozga xabar yuborildi."
        )

    elif action == "reject":

        data["status"] = "rejected"

        await context.bot.send_message(
            chat_id=int(client_id),
            text=(
                "❌ To‘lovingiz tasdiqlanmadi.\n\n"
                "Iltimos, administrator bilan bog‘laning."
            )
        )

        await query.message.reply_text(
            "❌ Buyurtma rad etildi."
        )


# =====================================
# RASMLARNI QABUL QILISH
# =====================================

async def photo_handler(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    user_id = update.effective_user.id
    orders = get_orders(context)

    # ADMIN MIJOZGA XARID SKRINSHOTINI YUBORADI

    if user_id == ADMIN_ID:

        target = context.user_data.get("proof_target")

        if not target:
            return

        data = orders.get(str(target))

        if not data or data["status"] != "waiting_purchase":
            await update.message.reply_text(
                "❌ Bu buyurtma xarid skrinshotini kutmayapti."
            )
            context.user_data.pop("proof_target", None)
            return

        photo = update.message.photo[-1].file_id

        await context.bot.send_photo(
            chat_id=int(target),
            photo=photo,
            caption=(
                "✅ Skin xaridingiz muvaffaqiyatli amalga oshirildi!\n\n"
                "📸 Xarid skrinshoti."
            )
        )

        data["status"] = "completed"

        context.user_data.pop("proof_target", None)

        await update.message.reply_text(
            "✅ Skrinshot mijozga yuborildi."
        )

        return

    # MIJOZ RASMI

    data = orders.get(str(user_id))

    if not data:
        await update.message.reply_text(
            "❌ Faol buyurtma topilmadi."
        )
        return

    photo = update.message.photo[-1].file_id

    # TO‘LOV CHEKI

    if data["status"] == "waiting_payment":

        data["status"] = "waiting_payment_review"

        keyboard = [
            [
                InlineKeyboardButton(
                    "✅ Tasdiqlash",
                    callback_data=f"approve:{user_id}"
                ),
                InlineKeyboardButton(
                    "❌ Rad etish",
                    callback_data=f"reject:{user_id}"
                )
            ]
        ]

        await context.bot.send_photo(
            chat_id=ADMIN_ID,
            photo=photo,
            caption=(
                "💳 YANGI TO‘LOV CHEKI\n\n"
                f"👤 Mijoz: {update.effective_user.full_name}\n"
                f"🆔 ID: {user_id}\n"
                f"🪙 Gold: {data['quantity']} G\n"
                f"💰 To‘lov: {data['total']:,} so‘m"
            ),
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

        await update.message.reply_text(
            "✅ Chekingiz adminga yuborildi.\n"
            "To‘lov tekshirilishini kuting."
        )

    # MARKET SKIN SKRINSHOTI

    elif data["status"] == "waiting_market":

        data["status"] = "waiting_purchase"

        keyboard = [
            [
                InlineKeyboardButton(
                    "📸 Mijozga skrinshot yuborish",
                    callback_data=f"proof:{user_id}"
                )
            ]
        ]

        await context.bot.send_photo(
            chat_id=ADMIN_ID,
            photo=photo,
            caption=(
                "🎮 MIJOZ SKINNI MARKETGA JOYLADI\n\n"
                f"👤 Mijoz: {update.effective_user.full_name}\n"
                f"🆔 ID: {user_id}\n"
                f"🪙 Skin: {data['skin_name']}\n"
                f"💰 Narx: {data['skin_price']:.2f} G"
            ),
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

        await update.message.reply_text(
            "✅ Skrinshot adminga yuborildi.\n"
            "Xarid amalga oshirilishini kuting."
        )

    else:

        await update.message.reply_text(
            "Hozircha rasm qabul qilish uchun faol bosqich mavjud emas."
        )


# =====================================
# ADMIN SKRINSHOT TUGMASI
# =====================================

async def proof_button(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    query = update.callback_query
    await query.answer()

    if query.from_user.id != ADMIN_ID:
        return

    client_id = query.data.split(":", 1)[1]

    orders = get_orders(context)
    data = orders.get(client_id)

    if not data or data["status"] != "waiting_purchase":
        await query.message.reply_text(
            "❌ Buyurtma topilmadi yoki noto‘g‘ri bosqichda."
        )
        return

    context.user_data["proof_target"] = int(client_id)

    await query.message.reply_text(
        "📸 Endi xarid qilingan skinning skrinshotini yuboring."
    )


# =====================================
# FEYK - SKINNI ALMASHTIRISH
# =====================================

async def admin_text(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    if update.effective_user.id != ADMIN_ID:
        return

    if update.message.text.strip().lower() != "feyk":
        return

    replied = update.message.reply_to_message

    if not replied or not replied.caption:

        await update.message.reply_text(
            "❗ Mijozning Market skrinshotiga Reply qilib feyk deb yozing."
        )
        return

    caption = replied.caption

    if "🎮 MIJOZ SKINNI MARKETGA JOYLADI" not in caption:

        await update.message.reply_text(
            "❌ Bu mijozning Market skrinshoti emas."
        )
        return

    try:
        client_id = int(
            next(
                line.split(":", 1)[1].strip()
                for line in caption.splitlines()
                if line.startswith("🆔 ID:")
            )
        )

    except (StopIteration, ValueError):

        await update.message.reply_text(
            "❌ Mijoz ID topilmadi."
        )
        return

    orders = get_orders(context)
    data = orders.get(str(client_id))

    if not data or data["status"] != "waiting_purchase":

        await update.message.reply_text(
            "❌ Buyurtma topilmadi yoki bu bosqichda emas."
        )
        return

    # AVVALGI NARX SAQLANADI

    old_price = data["skin_price"]

    data["status"] = "waiting_market"
    data["skin_name"] = USP_SKIN

    await context.bot.send_message(
        chat_id=client_id,
        text=(
            "⚠️ SKIN ALMASHTIRILISHI KERAK!\n\n"
            f"❌ {G22_SKIN} skinida muammo bor.\n\n"
            f"🎮 O‘rniga: {USP_SKIN}\n"
            f"💰 Narxi: {old_price:.2f} Gold\n\n"
            f"Iltimos, {USP_SKIN} skinini aynan shu narxda "
            "Marketga joylang va yangi skrinshotni botga yuboring."
        )
    )

    await update.message.reply_text(
        f"✅ {USP_SKIN} haqidagi xabar mijozga yuborildi."
    )


# =====================================
# BEKOR QILISH
# =====================================

async def cancel(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    user_id = update.effective_user.id

    orders = get_orders(context)
    data = orders.get(str(user_id))

    if data and data["status"] not in ("completed",):

        orders.pop(str(user_id), None)

        await update.message.reply_text(
            "❌ Buyurtma bekor qilindi."
        )

    else:

        await update.message.reply_text(
            "Faol buyurtma topilmadi."
        )

    context.user_data.pop("awaiting_quantity", None)
    context.user_data.pop("quantity", None)
    context.user_data.pop("total", None)


# =====================================
# BOTNI ISHGA TUSHIRISH
# =====================================

def main():

    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN topilmadi!")

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("bekor", cancel))

    app.add_handler(
        MessageHandler(
            filters.Regex(r"^🪙 Gold xarid qilish$"),
            gold
        )
    )

    app.add_handler(
        CallbackQueryHandler(
            order,
            pattern=r"^order$"
        )
    )

    app.add_handler(
        CallbackQueryHandler(
            admin_decision,
            pattern=r"^(approve|reject):"
        )
    )

    app.add_handler(
        CallbackQueryHandler(
            proof_button,
            pattern=r"^proof:"
        )
    )

    app.add_handler(
        MessageHandler(
            filters.PHOTO,
            photo_handler
        )
    )

    app.add_handler(
        MessageHandler(
            filters.TEXT
            & ~filters.COMMAND
            & filters.User(user_id=ADMIN_ID),
            admin_text
        )
    )

    app.add_handler(
        MessageHandler(
            filters.TEXT
            & ~filters.COMMAND
            & ~filters.User(user_id=ADMIN_ID),
            calculate
        )
    )

    print("BOT ISHLAYAPTI!")

    app.run_polling()


if __name__ == "__main__":
    main()

