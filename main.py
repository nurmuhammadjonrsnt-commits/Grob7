
import os
from pathlib import Path
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, ContextTypes, filters
)

BOT_TOKEN = os.getenv("BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_CHAT_ID", "8444511271"))
CARD_NUMBER = os.getenv("UZCARD_NUMBER", "")
CARD_HOLDER = os.getenv("CARD_HOLDER", "")
GOLD_PRICE = 110

PASS_PRICES = {
    "goldpass": ("GOLD PASS", 139999),
    "goldpassplus": ("GOLD PASS+", 229999),
    "lvl1": ("+1 LVL", 19000),
    "lvl10": ("+10 LVL", 135000),
    "lvl20": ("+20 LVL", 259000),
    "lvl45": ("+45 LVL", 449000),
}


def money(number):
    return f"{number:,}".replace(",", " ")


def main_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🪙 Gold xarid qilish", callback_data="gold")],
        [InlineKeyboardButton("🎟️ Gold Pass sotib olish", callback_data="pass")]
    ])


def pass_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🎟️ GOLD PASS — 139 999 so‘m", callback_data="buy:goldpass")],
        [InlineKeyboardButton("🎟️ GOLD PASS+ — 229 999 so‘m", callback_data="buy:goldpassplus")],
        [InlineKeyboardButton("⭐ LVL PASS", callback_data="lvl")],
        [InlineKeyboardButton("⬅️ Orqaga", callback_data="home")]
    ])


def lvl_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("+1 LVL — 19 000 so‘m", callback_data="buy:lvl1")],
        [InlineKeyboardButton("+10 LVL — 135 000 so‘m", callback_data="buy:lvl10")],
        [InlineKeyboardButton("+20 LVL — 259 000 so‘m", callback_data="buy:lvl20")],
        [InlineKeyboardButton("+45 LVL — 449 000 so‘m", callback_data="buy:lvl45")],
        [InlineKeyboardButton("⬅️ Orqaga", callback_data="pass")]
    ])


def create_order(context, user_id, product, price, kind):
    orders = context.bot_data.setdefault("orders", {})
    number = context.bot_data.get("next_order", 1)
    context.bot_data["next_order"] = number + 1
    order_id = str(number)

    order = {
        "id": order_id,
        "user_id": user_id,
        "product": product,
        "price": price,
        "kind": kind,
        "status": "waiting_receipt"
    }
    orders[order_id] = order
    return order


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text(
        "Assalomu alaykum! 🪙\n\n"
        "Standoff 2 Gold Shop botiga xush kelibsiz!",
        reply_markup=main_keyboard()
    )


async def payment_message(chat_id, context, order):
    await context.bot.send_message(
        chat_id,
        f"🧾 Buyurtma: #{order['id']}\n"
        f"📦 Mahsulot: {order['product']}\n"
        f"💰 To‘lov: {money(order['price'])} so‘m\n\n"
        f"💳 Karta: {CARD_NUMBER}\n"
        f"👤 Karta egasi: {CARD_HOLDER}\n\n"
        "To‘lovni amalga oshirgach, chek rasmini yuboring."
    )


async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    user_id = query.from_user.id

    if data == "home":
        context.user_data.clear()
        await query.message.reply_text(
            "Bosh menyu:",
            reply_markup=main_keyboard()
        )
        return

    if data == "gold":
        context.user_data["state"] = "gold_quantity"
        await query.message.reply_text(
            f"🪙 Gold miqdorini kiriting.\n\n"
            f"Kurs: 1 Gold = {GOLD_PRICE} so‘m"
        )
        return

    if data == "pass":
        await query.message.reply_text(
            "🎟️ Gold Pass turini tanlang:",
            reply_markup=pass_keyboard()
        )
        return

    if data == "lvl":
        await query.message.reply_text(
            "⭐ LVL PASS turini tanlang:",
            reply_markup=lvl_keyboard()
        )
        return

    if data == "gold_confirm":
        quantity = context.user_data.get("gold_quantity")
        price = context.user_data.get("gold_price")

        if not quantity or not price:
            await query.message.reply_text("Buyurtma ma’lumotlari topilmadi. Qaytadan boshlang.")
            return

        order = create_order(
            context, user_id, f"{quantity} Gold", price, "gold"
        )
        order["quantity"] = quantity
        order["market_price"] = round(quantity * 1.25 + 0.33, 2)
        context.user_data.clear()

        await payment_message(user_id, context, order)
        await query.message.reply_text(
            f"✅ Buyurtma #{order['id']} yaratildi.\n"
            "To‘lov chekini yuboring."
        )
        await context.bot.send_message(
            ADMIN_ID,
            f"🆕 Yangi Gold buyurtma #{order['id']}\n"
            f"Miqdor: {quantity} Gold\n"
            f"Summa: {money(price)} so‘m\n"
            f"User ID: {user_id}"
        )
        return

    if data.startswith("buy:"):
        key = data.split(":", 1)[1]
        if key not in PASS_PRICES:
            return

        product, price = PASS_PRICES[key]
        order = create_order(context, user_id, product, price, "pass")

        await payment_message(user_id, context, order)
        await query.message.reply_text(
            f"✅ Buyurtma #{order['id']} yaratildi.\n"
            "To‘lov chekini yuboring."
        )
        await context.bot.send_message(
            ADMIN_ID,
            f"🆕 Yangi Pass buyurtma #{order['id']}\n"
            f"Mahsulot: {product}\n"
            f"Summa: {money(price)} so‘m\n"
            f"User ID: {user_id}"
        )
        return

    orders = context.bot_data.setdefault("orders", {})

    if data.startswith("approve:"):
        order_id = data.split(":")[1]
        order = orders.get(order_id)

        if not order or order["status"] != "waiting_approval":
            await query.message.reply_text("Buyurtma topilmadi yoki oldin ko‘rib chiqilgan.")
            return

        if order["kind"] == "pass":
            order["status"] = "waiting_game_info"
            await context.bot.send_message(
                order["user_id"],
                "✅ To‘lovingiz tasdiqlandi!\n\n"
                "🎮 Iltimos, o‘yindagi hisob ID raqamingiz va nikingizni "
                "bitta xabarda yuboring.\n\n"
                "⚠️ Ma’lumotlarni xatosiz kiriting."
            )
        else:
            order["status"] = "waiting_market"
            await context.bot.send_message(
                order["user_id"],
                "✅ To‘lovingiz tasdiqlandi!\n\n"
                "🎮 G22 Adam (Nakleykali) skinini Marketga quyidagi narxda joylang:\n\n"
                f"{order['market_price']} Gold\n\n"
                "📸 E’lon skrinshotini yuboring."
            )

        await query.message.reply_text(f"✅ #{order_id} tasdiqlandi.")
        return

    if data.startswith("reject:"):
        order_id = data.split(":")[1]
        order = orders.get(order_id)

        if not order:
            return

        order["status"] = "rejected"
        await context.bot.send_message(
            order["user_id"],
            "❌ To‘lovingiz tasdiqlanmadi. Admin bilan bog‘laning."
        )
        await query.message.reply_text("Buyurtma rad etildi.")
        return

    if data.startswith("delivered:"):
        order_id = data.split(":")[1]
        order = orders.get(order_id)

        if not order or order["status"] != "ready_delivery":
            return

        order["status"] = "completed"
        await context.bot.send_message(
            order["user_id"],
            "🎉 Gold Pass hisobingizga muvaffaqiyatli yetkazib berildi!\n\n"
            "Xaridingiz uchun rahmat! ❤️"
        )
        await query.message.reply_text("Yetkazib berildi.")
        return


async def photo_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    photo_id = update.message.photo[-1].file_id
    orders = context.bot_data.setdefault("orders", {})

    # Admin yuborgan skin rasmini kutayotgan buyurtma
    if user.id == ADMIN_ID:
        queue = context.bot_data.setdefault("skin_photo_queue", [])

        if queue:
            order_id = queue.pop(0)
            order = orders.get(order_id)

            if order:
                await context.bot.send_photo(
                    order["user_id"],
                    photo_id,
                    caption="✅ Xarid qilingan skinning skrinshoti."
                )
                order["status"] = "completed"
                await update.message.reply_text(
                    f"✅ Skin skrinshoti #{order_id} buyurtma egasiga yuborildi."
                )
            return

        await update.message.reply_text(
            "Hozircha skin skrinshotini kutayotgan buyurtma yo‘q."
        )
        return

    # Mijozning to‘lov cheki
    waiting_receipts = [
        o for o in orders.values()
        if o["user_id"] == user.id and o["status"] == "waiting_receipt"
    ]

    if waiting_receipts:
        order = waiting_receipts[-1]
        order["status"] = "waiting_approval"

        await context.bot.send_photo(
            ADMIN_ID,
            photo_id,
            caption=(
                f"🧾 To‘lov cheki\n"
                f"Buyurtma: #{order['id']}\n"
                f"Mahsulot: {order['product']}\n"
                f"Summa: {money(order['price'])} so‘m\n"
                f"User ID: {user.id}"
            ),
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("✅ Tasdiqlash", callback_data=f"approve:{order['id']}"),
                InlineKeyboardButton("❌ Rad etish", callback_data=f"reject:{order['id']}")
            ]])
        )
        await update.message.reply_text(
            "✅ Chekingiz adminga yuborildi. Tekshiruvni kuting."
        )
        return

    # Mijozning Market skrinshoti
    waiting_market = [
        o for o in orders.values()
        if o["user_id"] == user.id and o["status"] == "waiting_market"
    ]

    if waiting_market:
        order = waiting_market[-1]
        order["status"] = "waiting_skin_photo"

        await context.bot.send_photo(
            ADMIN_ID,
            photo_id,
            caption=(
                f"📸 Mijoz Market skrinshoti\n"
                f"Buyurtma: #{order['id']}\n"
                f"Mahsulot: {order['product']}\n"
                f"User ID: {user.id}"
            )
        )

        await update.message.reply_text(
            "✅ Skrinshot adminga yuborildi. Xarid tasdig‘ini kuting."
        )

        await context.bot.send_message(
            ADMIN_ID,
            f"📸 Endi xarid qilingan skinning skrinshotini yuboring.\n"
            f"Buyurtma: #{order['id']}"
        )

        queue = context.bot_data.setdefault("skin_photo_queue", [])
        queue.append(order["id"])
        return

    await update.message.reply_text("Hozir rasm yuborish uchun faol buyurtmangiz yo‘q.")


async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    text = update.message.text.strip()
    orders = context.bot_data.setdefault("orders", {})

    if user.id == ADMIN_ID:
        if text.lower() == "feyk":
            market_orders = [
                o for o in orders.values()
                if o["status"] == "waiting_skin_photo"
            ]
            if market_orders:
                order = market_orders[-1]
                order["status"] = "waiting_market"
                queue = context.bot_data.setdefault("skin_photo_queue", [])
                if order["id"] in queue:
                    queue.remove(order["id"])

                await context.bot.send_message(
                    order["user_id"],
                    "❌ E’lon qabul qilinmadi.\n\n"
                    "Iltimos, USP Corrode (Nakleykali) skinini avvalgi "
                    "narxning aynan o‘zida Marketga joylang va skrinshot yuboring."
                )
                await update.message.reply_text("Mijozga qayta joylash xabari yuborildi.")
            else:
                await update.message.reply_text("Tekshiriladigan buyurtma topilmadi.")
        return

    # Gold miqdorini kiritish
    if context.user_data.get("state") == "gold_quantity":
        try:
            quantity = int(text)
            if quantity <= 0:
                raise ValueError
        except ValueError:
            await update.message.reply_text("Gold miqdorini to‘g‘ri kiriting.")
            return

        price = quantity * GOLD_PRICE
        context.user_data["gold_quantity"] = quantity
        context.user_data["gold_price"] = price
        context.user_data["state"] = "gold_confirm"

        await update.message.reply_text(
            f"🪙 Gold: {money(quantity)} G\n"
            f"💰 Jami: {money(price)} so‘m\n\n"
            "Buyurtmani tasdiqlaysizmi?",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("✅ Buyurtma berish", callback_data="gold_confirm")],
                [InlineKeyboardButton("❌ Bekor qilish", callback_data="home")]
            ])
        )
        return

    # Pass uchun o‘yin ID va nik
    waiting_info = [
        o for o in orders.values()
        if o["user_id"] == user.id and o["status"] == "waiting_game_info"
    ]

    if waiting_info:
        order = waiting_info[-1]
        order["game_info"] = text
        order["status"] = "ready_delivery"

        await context.bot.send_message(
            ADMIN_ID,
            f"🎟️ Pass buyurtmasi #{order['id']}\n"
            f"Mahsulot: {order['product']}\n"
            f"User ID: {user.id}\n"
            f"Hisob ID va nik: {text}",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton(
                    "✅ Yetkazib berildi",
                    callback_data=f"delivered:{order['id']}"
                )
            ]])
        )
        await update.message.reply_text("✅ Ma’lumotlaringiz adminga yuborildi.")
        return

    await update.message.reply_text(
        "Menyudan kerakli bo‘limni tanlang.",
        reply_markup=main_keyboard()
    )


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text(
        "Buyurtma bekor qilindi.",
        reply_markup=main_keyboard()
    )


def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN sozlanmagan.")

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("bekor", cancel))
    app.add_handler(CallbackQueryHandler(button_handler))
    app.add_handler(MessageHandler(filters.PHOTO, photo_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_handler))

    print("Bot ishga tushdi.")
    app.run_polling()


if __name__ == "__main__":
    main()




