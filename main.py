
import os
from pathlib import Path
from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup
)
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, ContextTypes, filters
)

BOT_TOKEN = os.getenv("BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_CHAT_ID", "8444511271"))
CARD_NUMBER = os.getenv("UZCARD_NUMBER", "")
CARD_HOLDER = os.getenv("CARD_HOLDER", "")
GOLD_PRICE = 110
IMAGE_PATH = Path(__file__).resolve().parent / "IMG_3508.jpeg"

PASS_PRICES = {
    "goldpass": ("GOLD PASS", 139999),
    "goldpassplus": ("GOLD PASS+", 229999),
    "lvl1": ("LVL PASS +1", 19000),
    "lvl10": ("LVL PASS +10", 135000),
    "lvl20": ("LVL PASS +20", 259000),
    "lvl45": ("LVL PASS +45", 449000),
}

def money(value):
    return f"{value:,}".replace(",", " ")

def main_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🪙 Gold xarid qilish", callback_data="gold")],
        [InlineKeyboardButton("🎟️ Gold Pass sotib olish", callback_data="pass")]
    ])

def pass_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🎟️ GOLD PASS — 139 999 so‘m", callback_data="buy:goldpass")],
        [InlineKeyboardButton("🎟️ GOLD PASS+ — 229 999 so‘m", callback_data="buy:goldpassplus")],
        [InlineKeyboardButton("⭐ LVL PASS", callback_data="lvlmenu")],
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

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text(
        "Assalomu alaykum! 🪙\n\nStandoff 2 Gold Shop botiga xush kelibsiz!",
        reply_markup=main_keyboard()
    )

async def send_payment(chat_id, context, order):
    text = (
        f"🧾 Buyurtma: #{order['id']}\n"
        f"📦 Mahsulot: {order['product']}\n"
        f"💰 To‘lov: {money(order['price'])} so‘m\n\n"
        f"💳 Karta: {CARD_NUMBER}\n"
        f"👤 Karta egasi: {CARD_HOLDER}\n\n"
        "To‘lovni amalga oshirgach, chek rasmini shu botga yuboring."
    )
    await context.bot.send_message(chat_id, text)

def new_order(context, user_id, product, price, order_type):
    orders = context.bot_data.setdefault("orders", {})
    order_id = str(context.bot_data.get("next_order_id", 1))
    context.bot_data["next_order_id"] = int(order_id) + 1
    orders[order_id] = {
        "id": order_id,
        "user_id": user_id,
        "product": product,
        "price": price,
        "type": order_type,
        "status": "waiting_receipt"
    }
    return orders[order_id]

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    user_id = query.from_user.id

    if data in ("home", "back_main"):
        context.user_data.clear()
        await query.message.reply_text("Bosh menyu:", reply_markup=main_keyboard())
        return

    if data == "gold":
        context.user_data["state"] = "gold_quantity"
        await query.message.reply_text(
            f"🪙 Gold miqdorini kiriting.\n\nKurs: 1 Gold = {GOLD_PRICE} so‘m"
        )
        return

    if data == "pass":
        await query.message.reply_text(
            "🎟️ Gold Pass bo‘limi:",
            reply_markup=pass_keyboard()
        )
        return

    if data == "lvlmenu":
        await query.message.reply_text(
            "⭐ LVL PASS turini tanlang:",
            reply_markup=lvl_keyboard()
        )
        return

    if data.startswith("buy:"):
        key = data.split(":", 1)[1]
        if key not in PASS_PRICES:
            return
        product, price = PASS_PRICES[key]
        order = new_order(context, user_id, product, price, "pass")
        await send_payment(user_id, context, order)
        await query.message.reply_text(
            f"Buyurtmangiz #{order['id']} yaratildi.\n"
            "To‘lov chekini yuboring."
        )
        await context.bot.send_message(
            ADMIN_ID,
            f"🆕 Yangi buyurtma #{order['id']}\n"
            f"Mahsulot: {product}\n"
            f"Summa: {money(price)} so‘m\n"
            f"Foydalanuvchi ID: {user_id}"
        )
        return

    orders = context.bot_data.setdefault("orders", {})

    if data.startswith("approve:"):
        order_id = data.split(":")[1]
        order = orders.get(order_id)
        if not order or order["status"] != "waiting_approval":
            await query.message.reply_text("Buyurtma topilmadi yoki allaqachon ko‘rib chiqilgan.")
            return

        order["status"] = "approved"
        if order["type"] == "pass":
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
                "🎮 O‘yinda G22 Adam (Nakleykali) ni quyidagi narxda "
                "Marketga joylang:\n\n"
                f"{money(order['market_price'])} Gold\n\n"
                "So‘ng e’lon skrinshotini yuboring."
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
            f"❌ #{order_id} buyurtmangiz tasdiqlanmadi. Admin bilan bog‘laning."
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

    if data.startswith("sendproof:"):
        order_id = data.split(":")[1]
        order = orders.get(order_id)
        if not order or "proof_file" not in order:
            return
        await context.bot.send_photo(
            order["user_id"],
            order["proof_file"],
            caption=f"✅ #{order_id} buyurtmangiz bo‘yicha xarid tasdig‘i."
        )
        order["status"] = "completed"
        await query.message.reply_text("Tasdiq rasmi mijozga yuborildi.")
        return

async def photo_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    photo = update.message.photo[-1]
    orders = context.bot_data.setdefault("orders", {})

    if user.id == ADMIN_ID:
        proof_order = context.bot_data.get("proof_order")
        if proof_order and proof_order in orders:
            orders[proof_order]["proof_file"] = photo.file_id
            await update.message.reply_text(
                f"Rasm #{proof_order} buyurtmaga biriktirildi.",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton(
                        "📨 Mijozga yuborish",
                        callback_data=f"sendproof:{proof_order}"
                    )
                ]])
            )
            context.bot_data["proof_order"] = None
        return

    user_orders = [
        o for o in orders.values()
        if o["user_id"] == user.id and o["status"] == "waiting_receipt"
    ]
    if user_orders:
        order = user_orders[-1]
        order["status"] = "waiting_approval"
        await context.bot.send_photo(
            ADMIN_ID,
            photo.file_id,
            caption=(
                f"🧾 To‘lov cheki\nBuyurtma: #{order['id']}\n"
                f"Mahsulot: {order['product']}\n"
                f"Summa: {money(order['price'])} so‘m\n"
                f"User ID: {user.id}"
            ),
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("✅ Tasdiqlash", callback_data=f"approve:{order['id']}"),
                InlineKeyboardButton("❌ Rad etish", callback_data=f"reject:{order['id']}")
            ]])
        )
        await update.message.reply_text("✅ Chekingiz adminga yuborildi. Tekshiruvni kuting.")
        return

    market_orders = [
        o for o in orders.values()
        if o["user_id"] == user.id and o["status"] == "waiting_market"
    ]
    if market_orders:
        order = market_orders[-1]
        order["status"] = "market_sent"
        await context.bot.send_photo(
            ADMIN_ID,
            photo.file_id,
            caption=f"📸 Market skrinshoti\nBuyurtma: #{order['id']}\nUser ID: {user.id}"
        )
        await update.message.reply_text("Skrinshot adminga yuborildi. Tekshiruvni kuting.")
        return

async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    text = update.message.text.strip()
    orders = context.bot_data.setdefault("orders", {})

    if user.id == ADMIN_ID:
        if text.lower() == "feyk":
            market_orders = [
                o for o in orders.values() if o["status"] == "market_sent"
            ]
            if market_orders:
                order = market_orders[-1]
                order["status"] = "waiting_market"
                await context.bot.send_message(
                    order["user_id"],
                    "❌ E’lon qabul qilinmadi.\n\n"
                    "Iltimos, USP Corrode (Nakleykali) ni avvalgi "
                    "narxning aynan o‘zida Marketga joylang va skrinshot yuboring."
                )
            else:
                await update.message.reply_text("Tekshiriladigan Market buyurtmasi topilmadi.")
            return

        if text.lower().startswith("proof "):
            order_id = text.split(maxsplit=1)[1].strip()
            if order_id in orders:
                context.bot_data["proof_order"] = order_id
                await update.message.reply_text(
                    f"#{order_id} uchun xarid tasdig‘i rasmini yuboring."
                )
            else:
                await update.message.reply_text("Buyurtma topilmadi.")
            return

        return

    state = context.user_data.get("state")

    if state == "gold_quantity":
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

    if state == "pass_game_info":
        return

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
            f"🎟️ Gold Pass buyurtmasi #{order['id']}\n"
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

    await update.message.reply_text("Menyudan kerakli bo‘limni tanlang.", reply_markup=main_keyboard())

async def gold_confirm_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id

    if query.data != "gold_confirm":
        return

    quantity = context.user_data.get("gold_quantity")
    price = context.user_data.get("gold_price")
    if not quantity or not price:
        await query.message.reply_text("Buyurtma ma’lumotlari topilmadi. Qaytadan boshlang.")
        return

    order = new_order(context, user_id, f"{quantity} Gold", price, "gold")
    order["market_price"] = round(quantity * 1.25 + 0.33, 2)
    context.user_data.clear()

    await send_payment(user_id, context, order)
    await query.message.reply_text(f"✅ Buyurtma #{order['id']} yaratildi. Chekni yuboring.")
    await context.bot.send_message(
        ADMIN_ID,
        f"🆕 Gold buyurtma #{order['id']}\n"
        f"Miqdor: {quantity} Gold\n"
        f"Summa: {money(price)} so‘m\n"
        f"User ID: {user_id}"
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
    app.add_handler(CallbackQueryHandler(gold_confirm_handler, pattern="^gold_confirm$"))
    app.add_handler(CallbackQueryHandler(button_handler))
    app.add_handler(MessageHandler(filters.PHOTO, photo_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_handler))

    print("Bot ishga tushdi.")
    app.run_polling()

if __name__ == "__main__":
    main()
