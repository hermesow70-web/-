import sqlite3
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters
from telegram.constants import ParseMode

TOKEN = "8910160034:AAHY4RkvO9din9VzPNzWxispImtXZlxzeiE"
ADMIN_ID = 595471006

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def init_db():
    conn = sqlite3.connect('messages.db')
    cur = conn.cursor()
    cur.execute('''
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            from_user_id TEXT,
            from_username TEXT,
            to_user_id TEXT,
            to_username TEXT,
            message TEXT,
            date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    cur.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id TEXT PRIMARY KEY,
            username TEXT
        )
    ''')
    conn.commit()
    conn.close()

init_db()

async def main_menu(update, context, edit=False):
    keyboard = [
        [InlineKeyboardButton("📝 Написать анонимно", callback_data="write")],
        [InlineKeyboardButton("🆘 Техподдержка", callback_data="support")],
        [InlineKeyboardButton("🔗 Моя ссылка", callback_data="mylink")]
    ]
    text = "✨ *Главное меню* ✨\n\nВыберите нужное действие:"
    
    if edit:
        await update.callback_query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode=ParseMode.MARKDOWN)
    else:
        await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode=ParseMode.MARKDOWN)

async def start(update, context):
    user = update.effective_user
    user_id = str(user.id)
    username = user.username if user.username else user.first_name
    
    # Сохраняем пользователя в базу
    conn = sqlite3.connect('messages.db')
    cur = conn.cursor()
    cur.execute("INSERT OR REPLACE INTO users (user_id, username) VALUES (?, ?)", (user_id, username))
    conn.commit()
    conn.close()
    
    await main_menu(update, context)

async def button_callback(update, context):
    query = update.callback_query
    await query.answer()
    
    if query.data == "write":
        context.user_data['awaiting_username'] = True
        await query.edit_message_text(
            "📝 *Введите юзернейм получателя:*\n\n"
            "_(например: @ivan или просто ivan)_\n\n"
            "✅ Если данный пользователь есть в боте, "
            "вы сможете отправить ему анонимное сообщение.",
            parse_mode=ParseMode.MARKDOWN
        )
    
    elif query.data == "support":
        await query.answer("❌ Действие не удалось", show_alert=True)
    
    elif query.data == "mylink":
        await query.answer("❌ Действие не удалось", show_alert=True)
    
    elif query.data == "main_menu":
        await main_menu(update, context, edit=True)

async def handle_message(update, context):
    user = update.effective_user
    msg_text = update.message.text.strip()
    
    # Этап 1: ожидаем юзернейм получателя
    if context.user_data.get('awaiting_username'):
        # Очищаем юзернейм от @ если есть
        clean_username = msg_text.lstrip('@').lower()
        
        # Проверяем, есть ли пользователь в базе
        conn = sqlite3.connect('messages.db')
        cur = conn.cursor()
        cur.execute("SELECT user_id, username FROM users WHERE LOWER(username) = ?", (clean_username,))
        result = cur.fetchone()
        conn.close()
        
        if result:
            context.user_data['to_user_id'] = result[0]
            context.user_data['to_username'] = result[1]
            context.user_data['awaiting_username'] = False
            context.user_data['awaiting_message'] = True
            
            await update.message.reply_text(
                f"✅ *Пользователь @{result[1]} найден!*\n\n"
                f"📝 *Теперь введите ваше анонимное сообщение:*\n\n"
                f"_(он не узнает, кто отправил)_",
                parse_mode=ParseMode.MARKDOWN
            )
        else:
            await update.message.reply_text(
                "❌ *Пользователь не найден!*\n\n"
                "Убедитесь, что:\n"
                "• Пользователь запускал этого бота хотя бы раз\n"
                "• Вы правильно ввели юзернейм\n\n"
                "Попробуйте ещё раз:",
                parse_mode=ParseMode.MARKDOWN
            )
    
    # Этап 2: ожидаем текст сообщения
    elif context.user_data.get('awaiting_message'):
        to_user_id = context.user_data['to_user_id']
        to_username = context.user_data['to_username']
        from_user_id = str(user.id)
        from_username = user.username if user.username else user.first_name
        message_text = msg_text
        
        # Сохраняем в базу
        conn = sqlite3.connect('messages.db')
        cur = conn.cursor()
        cur.execute('''
            INSERT INTO messages (from_user_id, from_username, to_user_id, to_username, message) 
            VALUES (?, ?, ?, ?, ?)
        ''', (from_user_id, from_username, to_user_id, to_username, message_text))
        conn.commit()
        conn.close()
        
        # Отправляем получателю (анонимно)
        try:
            await context.bot.send_message(
                chat_id=int(to_user_id),
                text=f"📬 *Вам пришло анонимное сообщение!*\n\n💬 *Текст:*\n_{message_text}_",
                parse_mode=ParseMode.MARKDOWN
            )
            logger.info(f"Сообщение доставлено пользователю {to_username}")
        except Exception as e:
            logger.error(f"Не удалось доставить сообщение: {e}")
        
        # Отправляем админу (для контроля)
        admin_msg = (
            f"📬 *АНОНИМНОЕ СООБЩЕНИЕ*\n\n"
            f"👤 *Отправитель:* @{from_username} (ID: {from_user_id})\n"
            f"👤 *Получатель:* @{to_username} (ID: {to_user_id})\n"
            f"💬 *Текст:*\n_{message_text}_"
        )
        try:
            await context.bot.send_message(chat_id=ADMIN_ID, text=admin_msg, parse_mode=ParseMode.MARKDOWN)
        except:
            pass
        
        # Ответ отправителю
        keyboard = [[InlineKeyboardButton("🏠 Главное меню", callback_data="main_menu")]]
        await update.message.reply_text(
            f"✅ *Ваше анонимное сообщение отправлено пользователю @{to_username}!*\n\n"
            f"🙌 Спасибо!",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode=ParseMode.MARKDOWN
        )
        
        context.user_data['awaiting_message'] = False
    
    else:
        await update.message.reply_text("🔹 Нажмите /start, чтобы открыть меню")

def main():
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(button_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    logger.info("🚀 Бот запущен")
    app.run_polling()

if __name__ == "__main__":
    main()
