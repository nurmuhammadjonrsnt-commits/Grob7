
import os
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

TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = os.getenv("ADMIN_CHAT_ID")
CARD_NUMBER = os.getenv("UZCARD_NUMBER")
CARD_HOLDER = os.getenv("CARD_HOLDER")

PRICE = 110

keyboard = ReplyKeyboardMarkup(
    [["🪙 Gold xarid qilish"]],
    resize_keyboard=True
)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Assalomu alaykum!\n"
        "Gold do'konimizga xush kelibsiz!\n\n"
        "🪙 Gold xarid qilish tugmasini bosing.",
        reply_markup=keyboard
    )


async def gold(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["waiting_gold"] = True
    await update.message.reply_text(
        "🪙 Qancha Gold xarid qilmoqchisiz?\n"
        "Masalan: 100"
    )


async def calculate(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.user_data.get("waiting_gold"):
        return

    try:
        amount = int(update.message.text.strip())

        if amount <= 0 or amount > 1000000:
            raise ValueError

    except ValueError:
        await update.message.reply_text(
            "Iltimos, Gold miqdorini to'g'ri kiriting."
        )
        return

    context.user_data["waiting_gold"] = False
    context.user_data["amount"] = amount
    context.user_data["total"] = amount * PRICE

    button = InlineKeyboardMarkup([[
        InlineKeyboardButton(
            "✅ Buyurtma berish",
            callback_data="order"
        )
    ]])

    await update.message.reply_text(
        f"🪙 Gold: {amount:,} G\n"
        f"💰 1 Gold: {PRICE} so'm\n"
        f"💳 Jami: {amount * PRICE:,} so'm",
        reply_markup=button
    )


async def order(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    amount = context.user_data.get("amount")
    total = context.user_data.get("total")

    if not amount or not total:
        await query.edit_message_text(
            "Iltimos, qaytadan Gold tanlang."
        )
        return

    if not CARD_NUMBER or not CARD_HOLDER:
        await query.message.reply_text(
            "To'lov ma'lumotlari hali sozlanmagan. Admin bilan bog'laning."
        )
        return

    context.user_data["waiting_receipt"] = True

    await query.edit_message_text(
        "✅ Buyurtma yaratildi!"
    )

    await query.message.reply_text(
        "💳 TO'LOV MA'LUMOTLARI\n\n"
        f"💰 To'lov: {total:,} so'm\n"
        f"💳 Uzcard: {CARD_NUMBER}\n"
        f"👤 Karta egasi: {CARD_HOLDER}\n\n"
        "To'lovni amalga oshirgach, chek rasmini shu botga yuboring."
    )


async def receipt(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.user_data.get("waiting_receipt"):
        return

    amount = context.user_data.get("amount")
    total = context.user_data.get("total")

    if not amount or not total or not ADMIN_ID:
        await update.message.reply_text(
            "Buyurtma ma'lumotlarida xatolik. Admin bilan bog'laning."
        )
        return

    user = update.effective_user
    caption = (
        "🆕 YANGI TO'LOV CHEKI\n\n"
        f"👤 Mijoz: {user.full_name}\n"
        f"🆔 ID: {user.id}\n"
        f"🪙 Gold: {amount:,} G\n"
        f"💰 To'lov: {total:,} so'm"
    )

    buttons = InlineKeyboardMarkup([[
        InlineKeyboardButton(
            "✅ Tasdiqlash",
            callback_data=f"approve:{user.id}:{amount}:{total}"
        ),
        InlineKeyboardButton(
            "❌ Rad etish",
            callback_data=f"reject:{user.id}:{amount}:{total}"
        )
    ]])

    await context.bot.send_photo(
        chat_id=int(ADMIN_ID),
        photo=update.message.photo[-1].file_id,
        caption=caption,
        reply_markup=buttons
    )

    context.user_data["waiting_receipt"] = False

    await update.message.reply_text(
        "✅ Chekingiz adminga yuborildi!\n"
        "To'lov tekshirilgach, sizga xabar beriladi."
    )


async def admin_decision(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    query = update.callback_query
    await query.answer()

    if str(query.from_user.id) != str(ADMIN_ID):
        await query.answer(
            "Bu tugma faqat admin uchun!",
            show_alert=True
        )
        return

    try:
        action, user_id, amount, total = query.data.split(":")
    except ValueError:
        return

    user_id = int(user_id)

    if action == "approve":
        await context.bot.send_message(
            chat_id=user_id,
            text=(
                "✅ To'lovingiz tasdiqlandi!\n\n"
                f"🪙 Gold: {int(amount):,} G\n"
                "Buyurtmangiz qabul qilindi."
            )
        )
        await query.edit_message_caption(
            caption=query.message.caption + "\n\n✅ TASDIQLANDI"
        )

    elif action == "reject":
        await context.bot.send_message(
            chat_id=user_id,
            text=(
                "❌ To'lov chekingiz tasdiqlanmadi.\n"
                "Iltimos, admin bilan bog'laning."
            )
        )
        await query.edit_message_caption(
            caption=query.message.caption + "\n\n❌ RAD ETILDI"
        )


async def main():
    if not TOKEN:
        raise RuntimeError("BOT_TOKEN sozlanmagan")

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))

    app.add_handler(
        MessageHandler(
            filters.Regex("^🪙 Gold xarid qilish$"),
            gold
        )
    )

    app.add_handler(CallbackQueryHandler(order, pattern="^order$"))

    app.add_handler(
        CallbackQueryHandler(
            admin_decision,
            pattern="^(approve|reject):"
        )
    )

    app.add_handler(
        MessageHandler(filters.PHOTO, receipt)
    )

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            calculate
        )
    )

    print("Gold Shop Bot ishga tushdi!")
    app.run_polling()


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
