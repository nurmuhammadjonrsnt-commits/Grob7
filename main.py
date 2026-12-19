
import os
from telegram import (
    Update, ReplyKeyboardMarkup,
    InlineKeyboardMarkup, InlineKeyboardButton
)
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    CallbackQueryHandler, ContextTypes, filters
)

TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_CHAT_ID", "8444511271"))
CARD_NUMBER = os.getenv("UZCARD_NUMBER", "")
CARD_HOLDER = os.getenv("CARD_HOLDER", "")

PRICE = 110
SKIN_NAME = "G22 Adam"


def get_orders(context):
    if "orders" not in context.bot_data:
        context.bot_data["orders"] = {}
    return context.bot_data["orders"]


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [["🪙 Gold xarid qilish"]]
    await update.message.reply_text(
        "Assalomu alaykum!\n"
        "Standoff 2 Gold Shop botiga xush kelibsiz.",
        reply_markup=ReplyKeyboardMarkup(
            keyboard, resize_keyboard=True
        )
    )


async def gold(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text(
        "🪙 Qancha Gold xarid qilmoqchisiz?\n"
        "1 Gold = 110 so‘m\n\n"
        "Gold miqdorini raqam bilan yuboring."
    )


async def calculate(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()

    if text == "🪙 Gold xarid qilish":
        await gold(update, context)
        return

    if not text.isdigit() or int(text) <= 0:
        await update.message.reply_text(
            "Gold miqdorini raqam bilan yuboring."
        )
        return

    quantity = int(text)
    total = quantity * PRICE

    context.user_data["quantity"] = quantity
    context.user_data["total"] = total

    keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton(
            "🛒 Buyurtma berish", callback_data="order"
        )
    ]])

    await update.message.reply_text(
        f"🪙 Gold: {quantity} G\n"
        f"💰 To‘lov: {total:,} so‘m",
        reply_markup=keyboard
    )


async def order(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    quantity = context.user_data.get("quantity")
    total = context.user_data.get("total")

    if not quantity or not total:
        await query.message.reply_text(
            "Gold miqdorini qaytadan kiriting."
        )
        return

    if not CARD_NUMBER or not CARD_HOLDER:
        await query.message.reply_text(
            "To‘lov ma’lumotlari sozlanmagan."
        )
        return

    user_id = query.from_user.id
    orders = get_orders(context)

    orders[str(user_id)] = {
        "quantity": quantity,
        "total": total,
        "status": "waiting_payment",
    }

    context.user_data["waiting_payment"] = True

    await query.message.reply_text(
        "💳 TO‘LOV MA’LUMOTLARI\n\n"
        f"Karta: {CARD_NUMBER}\n"
        f"Karta egasi: {CARD_HOLDER}\n\n"
        f"To‘lov: {total:,} so‘m\n\n"
        "To‘lovdan keyin chek rasmini yuboring."
    )


async def admin_decision(
    update: Update, context: ContextTypes.DEFAULT_TYPE
):
    query = update.callback_query

    if query.from_user.id != ADMIN_ID:
        await query.answer("Faqat admin uchun.", show_alert=True)
        return

    await query.answer()

    action, client_id = query.data.split(":")
    orders = get_orders(context)
    order_data = orders.get(client_id)

    if not order_data:
        await query.message.reply_text("Buyurtma topilmadi.")
        return

    if action == "approve":
        order_data["status"] = "waiting_market"

        quantity = order_data["quantity"]
        skin_price = quantity * 1.25 + 0.33

        await context.bot.send_message(
            chat_id=int(client_id),
            text=(
                "✅ To‘lovingiz tasdiqlandi!\n\n"
                f"🪙 Buyurtmangiz: {quantity} Gold\n"
                f"🎮 Skin: {SKIN_NAME}\n"
                f"💰 Market narxi: {skin_price:.2f} Gold\n\n"
                f"Standoff 2 Marketga {SKIN_NAME} skinini "
                f"{skin_price:.2f} Gold narxda joylang.\n"
                "Keyin joylangan skin skrinshotini shu botga yuboring."
            )
        )

        await query.edit_message_reply_markup(reply_markup=None)
        await query.message.reply_text("✅ To‘lov tasdiqlandi.")

    else:
        order_data["status"] = "rejected"

        await context.bot.send_message(
            chat_id=int(client_id),
            text=(
                "❌ To‘lovingiz tasdiqlanmadi.\n"
                "Admin bilan bog‘laning: @Nurmuhammad_33"
            )
        )

        await query.edit_message_reply_markup(reply_markup=None)
        await query.message.reply_text("❌ Buyurtma rad etildi.")


async def photo_handler(
    update: Update, context: ContextTypes.DEFAULT_TYPE
):
    user_id = update.effective_user.id
    orders = get_orders(context)

    # Admin sotib olgan skin skrinshotini mijozga yuboradi
    if user_id == ADMIN_ID and context.user_data.get("proof_target"):
        client_id = context.user_data["proof_target"]
        order_data = orders.get(str(client_id))

        if not order_data:
            await update.message.reply_text("Buyurtma topilmadi.")
            context.user_data.pop("proof_target", None)
            return

        await context.bot.send_photo(
            chat_id=int(client_id),
            photo=update.message.photo[-1].file_id,
            caption="✅ Skiningiz sotib olindi! Mana tasdiqlovchi skrinshot."
        )

        order_data["status"] = "completed"
        context.user_data.pop("proof_target", None)

        await update.message.reply_text(
            "✅ Skrinshot mijozga yuborildi."
        )
        return

    # Admin bo'lmagan mijozning buyurtmasi
    if user_id == ADMIN_ID:
        await update.message.reply_text(
            "Avval mijoz buyurtmasidagi skrinshot yuborish tugmasini bosing."
        )
        return

    order_data = orders.get(str(user_id))

    if not order_data:
        await update.message.reply_text(
            "Avval Gold xarid qilish orqali buyurtma bering."
        )
        return

    status = order_data["status"]

    if status == "waiting_payment":
        order_data["status"] = "payment_review"

        keyboard = InlineKeyboardMarkup([[
            InlineKeyboardButton(
                "✅ Tasdiqlash",
                callback_data=f"approve:{user_id}"
            ),
            InlineKeyboardButton(
                "❌ Rad etish",
                callback_data=f"reject:{user_id}"
            )
        ]])

        await context.bot.send_photo(
            chat_id=ADMIN_ID,
            photo=update.message.photo[-1].file_id,
            caption=(
                "💳 YANGI TO‘LOV CHEKI\n\n"
                f"👤 {update.effective_user.full_name}\n"
                f"🆔 ID: {user_id}\n"
                f"🪙 Gold: {order_data['quantity']} G\n"
                f"💰 Summa: {order_data['total']:,} so‘m"
            ),
            reply_markup=keyboard
        )

        await update.message.reply_text(
            "✅ Chek adminga yuborildi. Tekshirilishini kuting."
        )

    elif status == "waiting_market":
        order_data["status"] = "waiting_purchase"

        keyboard = InlineKeyboardMarkup([[
            InlineKeyboardButton(
                "📸 Mijozga skrinshot yuborish",
                callback_data=f"proof:{user_id}"
            )
        ]])

        await context.bot.send_photo(
            chat_id=ADMIN_ID,
            photo=update.message.photo[-1].file_id,
            caption=(
                "🎮 MIJOZ SKINNI MARKETGA JOYLADI\n\n"
                f"👤 {update.effective_user.full_name}\n"
                f"🆔 ID: {user_id}\n"
                f"🪙 Skin: {SKIN_NAME}\n"
                f"💰 Narx: {order_data['quantity'] * 1.25 + 0.33:.2f} G"
            ),
            reply_markup=keyboard
        )

        await update.message.reply_text(
            "✅ Skrinshot adminga yuborildi. Javobni kuting."
        )

    else:
        await update.message.reply_text(
            "Hozircha skrinshot yuborish uchun faol bosqich yo‘q."
        )


async def proof_button(
    update: Update, context: ContextTypes.DEFAULT_TYPE
):
    query = update.callback_query

    if query.from_user.id != ADMIN_ID:
        await query.answer("Faqat admin uchun.", show_alert=True)
        return

    await query.answer()

    client_id = query.data.split(":")[1]
    orders = get_orders(context)
    order_data = orders.get(client_id)

    if not order_data or order_data["status"] != "waiting_purchase":
        await query.message.reply_text("Bu buyurtma faol emas.")
        return

    context.user_data["proof_target"] = client_id

    await query.message.reply_text(
        f"📸 Endi {client_id} mijozining sotib olingan skin skrinshotini yuboring."
    )


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text("Bekor qilindi.")


def main():
    if not TOKEN:
        raise RuntimeError("BOT_TOKEN sozlanmagan")

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("bekor", cancel))

    app.add_handler(CallbackQueryHandler(order, pattern="^order$"))
    app.add_handler(CallbackQueryHandler(
        admin_decision, pattern="^(approve|reject):"
    ))
    app.add_handler(CallbackQueryHandler(
        proof_button, pattern="^proof:"
    ))

    app.add_handler(MessageHandler(filters.PHOTO, photo_handler))
    app.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND, calculate
    ))

    print("Gold Shop Bot ishga tushdi!")
    app.run_polling()


if __name__ == "__main__":
    main()

