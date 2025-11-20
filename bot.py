from pyrogram import Client, filters
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton
import sqlite3

api_id = 23475217
api_hash = "24f97b53a4411dd2c4ccf75279439b60"
bot_token = "8166843057:AAE84PwN9nZyyDZOa4zUWJopbdpmBI1-9R8"

ADMIN_PASSWORD = "123"
SUPERADMIN_PASSWORD = "1234"

app = Client("konkurs_bot", api_id=api_id, api_hash=api_hash, bot_token=bot_token)

# --- DATABASE --- #
conn = sqlite3.connect("likes.db", check_same_thread=False)
cursor = conn.cursor()
cursor.execute("""
CREATE TABLE IF NOT EXISTS groups (
    name TEXT PRIMARY KEY,
    likes INTEGER
)
""")
conn.commit()

# --- GLOBALS --- #
voted_users = set()
admins = set()
superadmins = set()
admin_action = {}
super_temp = {}
contest_open = True

# --- DATABASE FUNCTIONS --- #
def get_groups():
    cursor.execute("SELECT name, likes FROM groups")
    return dict(cursor.fetchall())

def update_group(group, likes):
    cursor.execute("UPDATE groups SET likes=? WHERE name=?", (likes, group))
    conn.commit()

def add_group(group):
    cursor.execute("INSERT OR IGNORE INTO groups VALUES (?, ?)", (group, 0))
    conn.commit()

# --- KEYBOARDS --- #
def vote_keyboard():
    buttons = [[InlineKeyboardButton(f"{g} 👍 {l}", callback_data=f"vote:{g}")] for g, l in get_groups().items()]
    return InlineKeyboardMarkup(buttons)

def admin_panel():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📤 CSV eksport", callback_data="export")],
        [InlineKeyboardButton("🏁 Konkursni yopish", callback_data="close_contest")]
    ])

def superadmin_panel():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("➕ Like qo'shish", callback_data="add_like")],
        [InlineKeyboardButton("➖ Like ayirish", callback_data="remove_like")]
    ])

def group_select(action):
    buttons = [[InlineKeyboardButton(g, callback_data=f"{action}:{g}")] for g in get_groups().keys()]
    return InlineKeyboardMarkup(buttons)

# --- START --- #
@app.on_message(filters.command("start"))
def start(client, message):
    if not get_groups():
        # Avval guruhlar bo'lmasa avtomatik yaratiladi
        for i in range(1, 9):
            add_group(f"{i}.25")
    message.reply_text(
        "🏆 Politexnikum 1-kurs ovoz berish konkursi\nGuruhingizni tanlang:",
        reply_markup=vote_keyboard()
    )

# --- ADMIN LOGIN --- #
@app.on_message(filters.command("admin"))
def admin_login(client, message):
    try:
        password = message.text.split(" ")[1]
    except:
        message.reply_text("❗️ To'g'ri format: /admin 123")
        return
    if password == ADMIN_PASSWORD:
        admins.add(message.from_user.id)
        message.reply_text("✅ Admin panelga xush kelibsiz", reply_markup=admin_panel())
    else:
        message.reply_text("❌ Noto‘g‘ri parol")

# --- SUPERADMIN LOGIN --- #
@app.on_message(filters.command("superadmin"))
def superadmin_login(client, message):
    try:
        password = message.text.split(" ")[1]
    except:
        message.reply_text("❗️ To'g'ri format: /superadmin 1234")
        return
    if password == SUPERADMIN_PASSWORD:
        superadmins.add(message.from_user.id)
        message.reply_text("✅ Superadmin panelga xush kelibsiz", reply_markup=superadmin_panel())
    else:
        message.reply_text("❌ Noto‘g‘ri parol")

# --- CALLBACK HANDLER --- #
@app.on_callback_query()
def callbacks(client, callback):
    global contest_open
    user_id = callback.from_user.id
    data = callback.data

    # FOYDALANUVCHI OVOZ
    if data.startswith("vote:"):
        if not contest_open:
            callback.answer("❌ Konkurs yopilgan!", show_alert=True)
            return
        group = data.split(":")[1]
        if (user_id, group) in voted_users:
            callback.answer("Siz allaqachon ovoz bergansiz!", show_alert=True)
            return
        likes = get_groups().get(group, 0) + 1
        update_group(group, likes)
        voted_users.add((user_id, group))
        callback.message.edit_reply_markup(reply_markup=vote_keyboard())
        callback.answer("Ovozingiz qabul qilindi ✅")
        return

    # ADMIN/SUPERADMIN FUNKSIYALARI
    if user_id in admins or user_id in superadmins:
        if data == "export":
            import csv
            with open("likes.csv", "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(["Guruh", "Like"])
                for g, l in get_groups().items():
                    writer.writerow([g, l])
            callback.message.reply_document("likes.csv", caption="📤 CSV eksport qilindi")
        elif data == "close_contest":
            contest_open = False
            groups_data = get_groups()
            winner, likes = max(groups_data.items(), key=lambda x: x[1])
            callback.message.reply(f"🏁 Konkurs yopildi! G‘olib: {winner} — 👍 {likes}")
            callback.message.edit_text("🔒 Konkurs yopildi")
        elif data in ["add_like", "remove_like"]:
            admin_action[user_id] = data
            callback.message.edit_text(
                "Qaysi guruhni tanlaysiz?",
                reply_markup=group_select(data)
            )
        elif ":" in data:
            action, group = data.split(":")
            admin_action[user_id] = f"{action}:{group}"
            callback.message.edit_text(f"{group} uchun nechta like o'zgartiramiz? Raqam kiriting:")

# --- ADMIN/SUPERADMIN SON KIRITISH --- #
@app.on_message(filters.text)
def admin_numbers(client, message):
    user_id = message.from_user.id
    if user_id not in admin_action:
        return
    if not message.text.isdigit():
        message.reply_text("❌ Faqat raqam kiriting!")
        return
    number = int(message.text)
    action_group = admin_action[user_id]
    if ":" in action_group:
        action, group = action_group.split(":")
        if action == "add_like":
            likes = get_groups()[group] + number
            update_group(group, likes)
            message.reply_text(f"{group} ga {number} ta like qo‘shildi ✅ (Jami: {likes})", reply_markup=vote_keyboard())
        elif action == "remove_like":
            likes = max(0, get_groups()[group] - number)
            update_group(group, likes)
            message.reply_text(f"{group} dan {number} ta like ayirildi ✅ (Jami: {likes})", reply_markup=vote_keyboard())
    del admin_action[user_id]

# --- RUN --- #
app.run()
