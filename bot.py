import os
import logging
from telegram import Update, Bot
from telegram.ext import Application, MessageHandler, CommandHandler, filters, ContextTypes

# ── Настройки ──
BOT_TOKEN = os.environ["BOT_TOKEN"]
ADMIN_CHAT_ID = int(os.environ["ADMIN_CHAT_ID"])  # Твой Telegram ID

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Хранилище: message_id в чате админа → chat_id клиента
# Чтобы знать кому отвечать когда админ делает reply
client_map: dict[int, int] = {}


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Приветствие для клиента"""
    await update.message.reply_text(
        "Привет. Коротко опишите задачу — я отвечу в течение дня."
    )


async def handle_client_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Клиент написал → пересылаем админу"""
    user = update.message.from_user
    chat_id = update.message.chat_id

    # Пересылаем сообщение админу
    forwarded = await update.message.forward(chat_id=ADMIN_CHAT_ID)

    # Сохраняем связку: id пересланного сообщения → chat_id клиента
    client_map[forwarded.message_id] = chat_id

    # Если первое сообщение (не /start), шлём подпись с инфой о клиенте
    label = f"👤 {user.first_name or ''} {user.last_name or ''}".strip()
    if user.username:
        label += f" (@{user.username})"
    label += f"\n🆔 {chat_id}"

    info_msg = await context.bot.send_message(chat_id=ADMIN_CHAT_ID, text=label)
    client_map[info_msg.message_id] = chat_id


async def handle_admin_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Админ ответил reply-ем → отправляем клиенту"""
    if not update.message.reply_to_message:
        return

    replied_id = update.message.reply_to_message.message_id
    target_chat_id = client_map.get(replied_id)

    if not target_chat_id:
        await update.message.reply_text("⚠️ Не нашёл клиента. Ответь reply-ем на его сообщение.")
        return

    # Отправляем текст, фото, документ — что угодно
    msg = update.message
    try:
        if msg.text:
            await context.bot.send_message(chat_id=target_chat_id, text=msg.text)
        elif msg.photo:
            await context.bot.send_photo(chat_id=target_chat_id, photo=msg.photo[-1].file_id, caption=msg.caption)
        elif msg.document:
            await context.bot.send_document(chat_id=target_chat_id, document=msg.document.file_id, caption=msg.caption)
        elif msg.video:
            await context.bot.send_video(chat_id=target_chat_id, video=msg.video.file_id, caption=msg.caption)
        elif msg.voice:
            await context.bot.send_voice(chat_id=target_chat_id, voice=msg.voice.file_id)
        elif msg.sticker:
            await context.bot.send_sticker(chat_id=target_chat_id, sticker=msg.sticker.file_id)
        else:
            await context.bot.copy_message(chat_id=target_chat_id, from_chat_id=ADMIN_CHAT_ID, message_id=msg.message_id)
        
        await update.message.reply_text("✅ Отправлено")
    except Exception as e:
        await update.message.reply_text(f"❌ Ошибка: {e}")


def main():
    app = Application.builder().token(BOT_TOKEN).build()

    # Сообщения от админа (reply)
    app.add_handler(MessageHandler(
        filters.Chat(ADMIN_CHAT_ID) & filters.REPLY,
        handle_admin_reply
    ))

    # Команда /start от клиентов
    app.add_handler(CommandHandler("start", start))

    # Все остальные сообщения — от клиентов
    app.add_handler(MessageHandler(
        ~filters.Chat(ADMIN_CHAT_ID) & filters.ALL,
        handle_client_message
    ))

    logger.info("Бот запущен")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
