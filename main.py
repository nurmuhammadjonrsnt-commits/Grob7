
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

PRICE = 110

keyboard = ReplyKeyboardMarkup(
    [["🪙 Gold xarid qilish"]],
    resize_keyboard=True
)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Assalomu alaykum!\n"
        "Gold do'konimizga xush kelibsiz.\n\n"
        "🪙 Gold xarid qilish tugmasini bosing.",
        reply_markup=keyboard
    )

async def gold(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["waiting_gold"] = True
    await update.message.reply_text(
        "Gold miqdorini kiriting:\n"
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
            "Iltimos, to'g'ri Gold miqdorini kiriting."
        )
        return

    context.user_data["waiting_gold"] = False
    total = amount * PRICE
    context.user_data["amount"] = amount
    context.user_data["total"] = total

    button = InlineKeyboardMarkup([[
        InlineKeyboardButton(
            "✅ Buyurtma berish",
            callback_data="order"
        )
    ]])

    await update.message.reply_text(
        f"🪙 Gold miqdori: {amount:,} G\n"
        f"💰 1 Gold: {PRICE} so'm\n\n"
        f"💳 Jami: {total:,} so'm",
        reply_markup=button
    )

async def order(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    amount = context.user_data.get("amount")
    total = context.user_data.get("total")

    if not amount or not total:
        await query.edit_message_text("Iltimos, qaytadan Gold tanlang.")
        return

    if not ADMIN_ID:
        await query.edit_message_text(
            "Buyurtma qabul qilish hali sozlanmagan. "
            "Iltimos, admin bilan bog'laning."
        )
        return

    user = query.from_user

    message = (
        "🆕 YANGI BUYURTMA\n\n"
        f"👤 Mijoz: {user.full_name}\n"
        f"🆔 ID: {user.id}\n"
        f"🪙 Gold: {amount:,} G\n"
        f"💰 To'lov: {total:,} so'm"
    )

    await context.bot.send_message(
        chat_id=int(ADMIN_ID),
        text=message
    )

    await query.edit_message_text(
        "✅ Buyurtmangiz adminga yuborildi!"
    )

    context.user_data.clear()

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
        MessageHandler(filters.TEXT & ~filters.COMMAND, calculate)
    )

    print("Gold Shop Bot ishga tushdi!")
    await app.initialize()
    await app.start()
    await app.updater.start_polling()
    await __import__("asyncio").Event().wait()

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
