import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
import sqlite3
import time

TOKEN = "8032107570:AAHNjjbH37w9aYDSeBNfSa7YFLlkiEdjRCk"
OWNER_ID = 8580974325

bot = telebot.TeleBot(TOKEN)

# БД для каналов
conn = sqlite3.connect('channels.db', check_same_thread=False)
cursor = conn.cursor()
cursor.execute('''
CREATE TABLE IF NOT EXISTS channels (
    channel_id TEXT PRIMARY KEY,
    channel_title TEXT,
    channel_username TEXT,
    invite_link TEXT,
    added_date INTEGER
)
''')
conn.commit()

# ---------- РАБОТА С КАНАЛАМИ ----------
def add_channel_auto(channel_id, title, username, invite_link=None):
    try:
        cursor.execute(
            "INSERT OR REPLACE INTO channels (channel_id, channel_title, channel_username, invite_link, added_date) VALUES (?, ?, ?, ?, ?)",
            (str(channel_id), title, username, invite_link, int(time.time()))
        )
        conn.commit()
        return True
    except:
        return False

def update_channel_link(channel_id, invite_link):
    try:
        cursor.execute("UPDATE channels SET invite_link = ? WHERE channel_id = ?", (invite_link, str(channel_id)))
        conn.commit()
        return True
    except:
        return False

def remove_channel(channel_id):
    cursor.execute("DELETE FROM channels WHERE channel_id = ?", (str(channel_id),))
    conn.commit()
    return cursor.rowcount > 0

def get_all_channels():
    cursor.execute("SELECT channel_id, channel_title, channel_username, invite_link FROM channels")
    return cursor.fetchall()

# ---------- ПРОВЕРКА ПОДПИСОК ----------
def check_user_subscriptions(user_id):
    channels = get_all_channels()
    not_subscribed = []
    
    for ch_id, title, username, invite_link in channels:
        try:
            member = bot.get_chat_member(ch_id, user_id)
            if member.status not in ['member', 'administrator', 'creator']:
                not_subscribed.append((ch_id, title, username, invite_link))
        except:
            not_subscribed.append((ch_id, title, username, invite_link))
    
    return not_subscribed

def get_subscribe_keyboard(not_subscribed_channels):
    markup = InlineKeyboardMarkup(row_width=1)
    
    for ch_id, title, username, invite_link in not_subscribed_channels:
        # Приоритет: invite_link > username > ничего
        if invite_link:
            link = invite_link
            button_text = f"📢 Подписаться: {title or 'Канал'}"
        elif username:
            link = f"https://t.me/{username}"
            button_text = f"📢 Подписаться: {title or username}"
        else:
            link = None
            button_text = f"❌ {title or 'Канал'} (нет ссылки)"
        
        if link:
            markup.add(InlineKeyboardButton(button_text, url=link))
        else:
            markup.add(InlineKeyboardButton(button_text, callback_data=f"no_link_{ch_id}"))
    
    markup.add(InlineKeyboardButton("✅ ПРОВЕРИТЬ ПОДПИСКУ", callback_data="check_subs"))
    return markup

# ---------- ЛЮБОЕ СООБЩЕНИЕ ОТ ОБЫЧНОГО ПОЛЬЗОВАТЕЛЯ ----------
@bot.message_handler(func=lambda message: message.from_user.id != OWNER_ID)
def handle_user_message(message):
    user_id = message.from_user.id
    not_subscribed = check_user_subscriptions(user_id)
    
    if not_subscribed:
        markup = get_subscribe_keyboard(not_subscribed)
        text = "🚫 **ДОСТУП ЗАПРЕЩЁН**\n\n📌 **Подпишитесь на каналы:**\n\n"
        for ch_id, title, username, invite_link in not_subscribed:
            text += f"🔹 {title or 'Канал'}\n"
            if username:
                text += f"   👤 @{username}\n"
            text += "\n"
        text += "✅ После подписки нажмите **«ПРОВЕРИТЬ ПОДПИСКУ»**"
        bot.send_message(user_id, text, parse_mode="Markdown", reply_markup=markup)
        return
    
    # Если подписан на всё — тишина
    pass

# ---------- КНОПКА ПРОВЕРКИ ПОДПИСОК ----------
@bot.callback_query_handler(func=lambda call: call.data == "check_subs" and call.from_user.id != OWNER_ID)
def check_subscriptions_callback(call):
    user_id = call.from_user.id
    not_subscribed = check_user_subscriptions(user_id)
    
    if not_subscribed:
        markup = get_subscribe_keyboard(not_subscribed)
        text = "❌ **ВЫ НЕ ПОДПИСАНЫ**\n\n📌 **Осталось подписаться:**\n\n"
        for ch_id, title, username, invite_link in not_subscribed:
            text += f"🔹 {title or 'Канал'}\n"
            if username:
                text += f"   👤 @{username}\n"
            text += "\n"
        bot.edit_message_text(text, call.message.chat.id, call.message.message_id, parse_mode="Markdown", reply_markup=markup)
        bot.answer_callback_query(call.id, "❌ Нет подписки")
    else:
        bot.edit_message_text("✅ **ДОСТУП ОТКРЫТ**\n\nСпасибо за подписки!", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
        bot.answer_callback_query(call.id, "✅ Доступ получен")

# ---------- АДМИН ПАНЕЛЬ (только владелец) ----------
@bot.message_handler(commands=['start', 'admin'])
def admin_panel(message):
    if message.from_user.id != OWNER_ID:
        user_id = message.from_user.id
        not_subscribed = check_user_subscriptions(user_id)
        if not_subscribed:
            markup = get_subscribe_keyboard(not_subscribed)
            text = "🚫 **ДОСТУП ЗАПРЕЩЁН**\n\n📌 **Подпишитесь на каналы:**"
            bot.reply_to(message, text, parse_mode="Markdown", reply_markup=markup)
        return
    
    # Владелец — панель управления
    markup = InlineKeyboardMarkup(row_width=1)
    markup.add(InlineKeyboardButton("📢 РАССЫЛКА", callback_data="start_broadcast"))
    markup.add(InlineKeyboardButton("🔗 ДОБАВИТЬ ССЫЛКУ НА КАНАЛ", callback_data="add_channel_link"))
    markup.add(InlineKeyboardButton("❌ УДАЛИТЬ КАНАЛ", callback_data="show_remove_channels"))
    markup.add(InlineKeyboardButton("📋 СПИСОК КАНАЛОВ", callback_data="list_channels"))
    bot.reply_to(message, "🔧 **АДМИН ПАНЕЛЬ**\n\nУправление обязательными подписками:", parse_mode="Markdown", reply_markup=markup)

# ---------- ДОБАВЛЕНИЕ ССЫЛКИ НА КАНАЛ ----------
@bot.callback_query_handler(func=lambda call: call.from_user.id == OWNER_ID and call.data == "add_channel_link")
def add_link_step1(call):
    channels = get_all_channels()
    if not channels:
        bot.send_message(OWNER_ID, "❌ Нет добавленных каналов. Сначала добавьте бота в канал администратором.")
        return
    
    markup = InlineKeyboardMarkup(row_width=1)
    for ch_id, title, username, invite_link in channels:
        display = title if title else (f"@{username}" if username else ch_id[:15])
        current_link = invite_link if invite_link else "Нет ссылки"
        markup.add(InlineKeyboardButton(f"🔗 {display} ({current_link[:20]})", callback_data=f"link_{ch_id}"))
    
    bot.send_message(OWNER_ID, "📌 **Выберите канал, для которого хотите добавить/изменить ссылку-приглашение:**\n\n(Ссылка будет показываться пользователям для подписки)", parse_mode="Markdown", reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.from_user.id == OWNER_ID and call.data.startswith("link_"))
def add_link_step2(call):
    ch_id = call.data.replace("link_", "")
    bot.send_message(OWNER_ID, f"🔗 **Введите ссылку-приглашение для канала ID: {ch_id}**\n\nПример: https://t.me/joinchat/xxxxxx или https://t.me/username\n\nСсылка будет показываться пользователям при проверке подписки.")
    bot.register_next_step_handler(call.message, save_channel_link, ch_id)

def save_channel_link(message, ch_id):
    if message.from_user.id != OWNER_ID:
        return
    
    link = message.text.strip()
    
    # Проверяем, что ссылка корректная
    if not (link.startswith("https://t.me/") or link.startswith("http://t.me/")):
        bot.send_message(OWNER_ID, "❌ Неверная ссылка. Ссылка должна начинаться с https://t.me/\nПопробуйте снова.")
        return
    
    if update_channel_link(ch_id, link):
        bot.send_message(OWNER_ID, f"✅ Ссылка для канала добавлена/обновлена!\n\n{link}")
    else:
        bot.send_message(OWNER_ID, "❌ Ошибка при сохранении ссылки")

# ---------- РАССЫЛКА (ТИХАЯ) ----------
@bot.callback_query_handler(func=lambda call: call.from_user.id == OWNER_ID and call.data == "start_broadcast")
def ask_broadcast_text(call):
    bot.send_message(OWNER_ID, "✏️ Введите текст для рассылки (бот отправит молча во ВСЕ каналы):")
    bot.register_next_step_handler(call.message, send_broadcast_silent)

def send_broadcast_silent(message):
    if message.from_user.id != OWNER_ID:
        return
    
    text = message.text
    channels = get_all_channels()
    
    if not channels:
        bot.send_message(OWNER_ID, "❌ Нет каналов")
        return
    
    # Тихая отправка
    for ch_id, title, username, invite_link in channels:
        try:
            bot.send_message(ch_id, f"📢 {text}")
            time.sleep(0.3)
        except:
            pass
    
    bot.send_message(OWNER_ID, "✅ Рассылка отправлена")

# ---------- УДАЛЕНИЕ КАНАЛОВ ----------
@bot.callback_query_handler(func=lambda call: call.from_user.id == OWNER_ID and call.data == "show_remove_channels")
def show_remove_list(call):
    channels = get_all_channels()
    if not channels:
        bot.send_message(OWNER_ID, "📭 Нет каналов")
        return
    
    markup = InlineKeyboardMarkup(row_width=1)
    for ch_id, title, username, invite_link in channels:
        display = title if title else (f"@{username}" if username else ch_id[:15])
        markup.add(InlineKeyboardButton(f"❌ УДАЛИТЬ: {display}", callback_data=f"remove_{ch_id}"))
    
    bot.send_message(OWNER_ID, "🗑 **Выберите канал для удаления из обязательных подписок:**", parse_mode="Markdown", reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.from_user.id == OWNER_ID and call.data.startswith("remove_"))
def execute_remove(call):
    ch_id = call.data.replace("remove_", "")
    if remove_channel(ch_id):
        bot.answer_callback_query(call.id, "✅ Удалён")
        bot.send_message(OWNER_ID, f"✅ Канал удалён")
    else:
        bot.answer_callback_query(call.id, "❌ Ошибка")

# ---------- СПИСОК КАНАЛОВ ----------
@bot.callback_query_handler(func=lambda call: call.from_user.id == OWNER_ID and call.data == "list_channels")
def list_all_channels(call):
    channels = get_all_channels()
    if not channels:
        txt = "📭 Каналов нет\n\nДобавьте бота в канал администратором — он появится автоматически."
    else:
        txt = f"📋 **КАНАЛЫ С ОБЯЗАТЕЛЬНОЙ ПОДПИСКОЙ ({len(channels)})**\n\n"
        for ch_id, title, username, invite_link in channels:
            txt += f"🔹 **{title or 'Без названия'}**\n"
            if username:
                txt += f"   👤 @{username}\n"
            txt += f"   🆔 `{ch_id}`\n"
            if invite_link:
                txt += f"   🔗 [Ссылка для подписки]({invite_link})\n"
            else:
                txt += f"   ❌ Ссылка не добавлена\n"
            txt += "\n"
    
    bot.send_message(OWNER_ID, txt, parse_mode="Markdown", disable_web_page_preview=True)

# ---------- АВТОДОБАВЛЕНИЕ КОГДА БОТА ДЕЛАЮТ АДМИНОМ ----------
@bot.my_chat_member_handler()
def on_bot_added_as_admin(message):
    new_status = message.new_chat_member.status
    old_status = message.old_chat_member.status
    
    if new_status in ["administrator", "member"] and old_status in ["left", "kicked"]:
        channel_id = str(message.chat.id)
        channel_title = message.chat.title or "Без названия"
        channel_username = message.chat.username
        
        if add_channel_auto(channel_id, channel_title, channel_username, None):
            notify = f"➕ **БОТ ДОБАВЛЕН В КАНАЛ**\n\n📌 **{channel_title}**"
            if channel_username:
                notify += f"\n🔗 @{channel_username}"
            notify += f"\n🆔 `{channel_id}`"
            notify += f"\n\n⚠️ **Добавьте ссылку-приглашение через админ-панель, чтобы пользователи могли подписаться!**"
            bot.send_message(OWNER_ID, notify, parse_mode="Markdown")
            
            try:
                bot.send_message(channel_id, "🤖 **Бот активирован**\n\nТеперь владелец может настроить ссылку для подписки через админ-панель.", parse_mode="Markdown")
            except:
                pass
    
    elif new_status in ["left", "kicked"] and old_status in ["administrator", "member"]:
        channel_id = str(message.chat.id)
        remove_channel(channel_id)
        bot.send_message(OWNER_ID, f"❌ **Бот удалён из канала:** {message.chat.title or channel_id}", parse_mode="Markdown")

# ---------- ЗАПУСК ----------
def start_bot():
    print("SWILL бот запущен")
    print("="*50)
    print("Режим: обязательные подписки на ВСЕ каналы")
    print("Пользователь видит ссылки на каналы при /start")
    print("Админ может добавлять ссылки-приглашения в админ-панели")
    print("Рассылка: тихая, только отправка")
    print(f"Владелец: {OWNER_ID}")
    print("="*50)
    bot.infinity_polling()

if __name__ == "__main__":
    start_bot()