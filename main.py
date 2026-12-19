
import os
from telegram import (
    Update,
    ReplyKeyboardMarkup,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_CHAT_ID", "8444511271"))
CARD_NUMBER = os.getenv("UZCARD_NUMBER", "")
CARD_HOLDER = os.getenv("CARD_HOLDER", "")

PRICE = 110


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [["🪙 Gold xarid qilish"]]
    markup = ReplyKeyboardMarkup(
        keyboard,
        resize_keyboard=True
    )

    await update.message.reply_text(
        "Assalomu alaykum!\n\n"
        "Standoff 2 Gold Shop botiga xush kelibsiz.\n"
        "Gold xarid qilish uchun tugmani bosing.",
        reply_markup=markup
    )


async def gold(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text(
        "🪙 Qancha Gold xarid qilmoqchisiz?\n\n"
        "1 Gold = 110 so‘m\n\n"
        "Gold miqdorini raqam bilan yuboring."
    )


async def calculate(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()

    if text == "🪙 Gold xarid qilish":
        await gold(update, context)
        return

    if text == "/bekor":
        await cancel(update, context)
        return

    if not text.isdigit() or int(text) <= 0:
        await update.message.reply_text(
            "Iltimos, Gold miqdorini raqam bilan yuboring."
        )
        return

    quantity = int(text)
    total = quantity * PRICE

    context.user_data["quantity"] = quantity
    context.user_data["total"] = total

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton(
            "🛒 Buyurtma berish",
            callback_data="order"
        )]
    ])

    await update.message.reply_text(
        f"🪙 Gold miqdori: {quantity} G\n"
        f"💰 Jami narxi: {total:,} so‘m\n\n"
        "Buyurtmani davom ettirish uchun tugmani bosing.",
        reply_markup=keyboard
    )


async def order(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    quantity = context.user_data.get("quantity")
    total = context.user_data.get("total")

    if not quantity or not total:
        await query.message.reply_text(
            "Iltimos, Gold miqdorini qaytadan kiriting."
        )
        return

    if not CARD_NUMBER or not CARD_HOLDER:
        await query.message.reply_text(
            "To‘lov ma’lumotlari hozircha sozlanmagan."
        )
        return

    context.user_data["waiting_receipt"] = True

    await query.message.reply_text(
        "💳 TO‘LOV MA’LUMOTLARI\n\n"
        f"Karta: {CARD_NUMBER}\n"
        f"Karta egasi: {CARD_HOLDER}\n\n"
        f"To‘lov summasi: {total:,} so‘m\n\n"
        "To‘lovni amalga oshiring va chek rasmini shu yerga yuboring.\n\n"
        "Bekor qilish uchun /bekor ni bosing."
    )


async def receipt(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.user_data.get("waiting_receipt"):
        await update.message.reply_text(
            "Avval Gold xarid qilish tugmasini bosing."
        )
        return

    quantity = context.user_data.get("quantity", 0)
    total = context.user_data.get("total", 0)
    user = update.effective_user

    caption = (
        "🛒 YANGI BUYURTMA\n\n"
        f"👤 Mijoz: {user.full_name}\n"
        f"🆔 ID: {user.id}\n"
        f"🪙 Gold: {quantity} G\n"
        f"💰 Summa: {total:,} so‘m"
    )

    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "✅ Tasdiqlash",
                callback_data=f"approve:{user.id}"
            ),
            InlineKeyboardButton(
                "❌ Rad etish",
                callback_data=f"reject:{user.id}"
            )
        ]
    ])

    await context.bot.send_photo(
        chat_id=ADMIN_ID,
        photo=update.message.photo[-1].file_id,
        caption=caption,
        reply_markup=keyboard
    )

    context.user_data["waiting_receipt"] = False

    await update.message.reply_text(
        "✅ Chekingiz adminga yuborildi.\n"
        "To‘lov tekshirilgach, sizga xabar beriladi."
    )


async def admin_decision(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    query = update.callback_query

    if query.from_user.id != ADMIN_ID:
        await query.answer("Bu tugma faqat admin uchun.", show_alert=True)
        return

    await query.answer()

    action, client_id = query.data.split(":")
    client_id = int(client_id)

    if action == "approve":
        message = (
            "✅ To‘lovingiz tasdiqlandi!\n"
            "Gold yetkazib berish jarayoni boshlanadi."
        )
        admin_text = "✅ Buyurtma tasdiqlandi."

    else:
        message = (
            "❌ To‘lovingiz tasdiqlanmadi.\n"
            "Iltimos, admin bilan bog‘laning: @Nurmuhammad_33"
        )
        admin_text = "❌ Buyurtma rad etildi."

    try:
        await context.bot.send_message(
            chat_id=client_id,
            text=message
        )
    except Exception:
        admin_text += "\nMijozga xabar yuborilmadi."

    await query.edit_message_reply_markup(
        reply_markup=None
    )
    await query.message.reply_text(admin_text)


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text(
        "Buyurtma bekor qilindi.\n"
        "Qaytadan boshlash uchun /start ni bosing."
    )


def main():
    if not TOKEN:
        raise RuntimeError("BOT_TOKEN sozlanmagan")

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("bekor", cancel))

    app.add_handler(CallbackQueryHandler(order, pattern="^order$"))
    app.add_handler(CallbackQueryHandler(
        admin_decision,
        pattern="^(approve|reject):"
    ))

    app.add_handler(MessageHandler(filters.PHOTO, receipt))
    app.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND,
        calculate
    ))

    print("Gold Shop Bot ishga tushdi!")
    app.run_polling()


if __name__ == "__main__":
    main()

