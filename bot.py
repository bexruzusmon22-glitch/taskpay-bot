
import os
import sqlite3
from urllib.parse import quote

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

# ================= SOZLAMALAR =================

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN") or os.environ.get("BOT_TOKEN")

if not TOKEN:
    raise ValueError("FadeHost: TELEGRAM_BOT_TOKEN topilmadi!")

BOT_USERNAME = "@TaskPayBonusBot"  # @ belgisiz
UZUM_LINK = "https://b.2u.uz/ref?c=50&a=eTiQF2A69a"
ADMIN_ID = 5369727305

REFERRAL_REWARD = 100000
UZUM_REWARD = 200000

TASKS = [
    {
        "id": "math",
        "title": "🔢 Matematik savol",
        "question": "5 × 3 = ?",
        "options": ["10", "15", "20", "25"],
        "answer": "15",
        "reward": 40000,
    },
    {
        "id": "logic",
        "title": "🧠 Mantiqiy savol",
        "question": "2 + 2 × 2 = ?",
        "options": ["4", "6", "8", "10"],
        "answer": "6",
        "reward": 100000,
    },
    {
        "id": "riddle",
        "title": "🖼 Rasmli topishmoq",
        "question": "Qanoti bor, uchmaydi. Bu nima?",
        "options": ["Qush", "Samolyot", "Tegirmon", "Kapalak"],
        "answer": "Tegirmon",
        "reward": 67000,
    },
]


# ================= DATABASE =================

def db():
    return sqlite3.connect("taskpay.db")


def init_db():
    con = db()
    cur = con.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            balance INTEGER DEFAULT 0,
            referred_by INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS completed_tasks (
            user_id INTEGER,
            task_id TEXT,
            PRIMARY KEY (user_id, task_id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS uzum_clicks (
            user_id INTEGER PRIMARY KEY
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS uzum_rewards (
            user_id INTEGER PRIMARY KEY,
            amount INTEGER DEFAULT 200000,
            status TEXT DEFAULT 'pending'
        )
    """)

    con.commit()
    con.close()


def register_user(user_id, username, referrer=None):
    con = db()
    cur = con.cursor()

    cur.execute("SELECT user_id FROM users WHERE user_id=?", (user_id,))
    exists = cur.fetchone()

    if not exists:
        valid_referrer = None

        if referrer and referrer != user_id:
            cur.execute(
                "SELECT user_id FROM users WHERE user_id=?",
                (referrer,)
            )
            if cur.fetchone():
                valid_referrer = referrer

        cur.execute("""
            INSERT INTO users (user_id, username, balance, referred_by)
            VALUES (?, ?, 0, ?)
        """, (user_id, username, valid_referrer))

        if valid_referrer:
            cur.execute("""
                UPDATE users
                SET balance = balance + ?
                WHERE user_id = ?
            """, (REFERRAL_REWARD, valid_referrer))

            con.commit()
            con.close()
            return valid_referrer

    else:
        cur.execute(
            "UPDATE users SET username=? WHERE user_id=?",
            (username, user_id)
        )

    con.commit()
    con.close()
    return None


def get_balance(user_id):
    con = db()
    cur = con.cursor()
    cur.execute("SELECT balance FROM users WHERE user_id=?", (user_id,))
    result = cur.fetchone()
    con.close()
    return result[0] if result else 0


def completed(user_id, task_id):
    con = db()
    cur = con.cursor()
    cur.execute(
        "SELECT 1 FROM completed_tasks WHERE user_id=? AND task_id=?",
        (user_id, task_id)
    )
    result = cur.fetchone()
    con.close()
    return result is not None


def add_task_reward(user_id, task):
    con = db()
    cur = con.cursor()

    cur.execute("""
        INSERT OR IGNORE INTO completed_tasks (user_id, task_id)
        VALUES (?, ?)
    """, (user_id, task["id"]))

    if cur.rowcount:
        cur.execute("""
            UPDATE users SET balance = balance + ?
            WHERE user_id=?
        """, (task["reward"], user_id))
        added = True
    else:
        added = False

    con.commit()
    con.close()
    return added


# ================= MENYU =================

def main_menu():
    return ReplyKeyboardMarkup(
        [
            ["📋 Topshiriqlar", "💰 Balans"],
            ["👥 Do‘st taklif qilish (+100 000 so‘m)"],
            ["💸 Pul yechish"],
        ],
        resize_keyboard=True
    )


# ================= START =================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user

    referrer = None
    if context.args:
        try:
            referrer = int(context.args[0])
        except ValueError:
            pass

    rewarded_referrer = register_user(
        user.id,
        user.username,
        referrer
    )

    if rewarded_referrer:
        try:
            await context.bot.send_message(
                rewarded_referrer,
                "🎉 Do‘stingiz havolangiz orqali ro‘yxatdan o‘tdi!\n"
                "💰 Hisobingizga 100 000 so‘m qo‘shildi."
            )
        except Exception:
            pass

    await update.message.reply_text(
        f"Assalomu alaykum, {user.first_name}!\n\n"
        "TaskPay botiga xush kelibsiz.\n"
        "Topshiriqlarni bajaring va pul mukofotlarini yig‘ing!",
        reply_markup=main_menu()
    )


# ================= DO‘ST TAKLIF QILISH =================

async def referral(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    referral_link = f"https://t.me/{BOT_USERNAME}?start={user_id}"

    share_text = (
        "TaskPay orqali topshiriqlarni bajarib pul mukofotlari oling! "
        "Mening havolam orqali botga qo‘shiling:"
    )

    share_url = (
        "https://t.me/share/url"
        f"?url={quote(referral_link, safe='')}"
        f"&text={quote(share_text, safe='')}"
    )

    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "📤 Do‘stlarga ulashish",
                url=share_url
            )
        ],
        [
            InlineKeyboardButton(
                "🔗 Mening havolam",
                url=referral_link
            )
        ]
    ])

    await update.message.reply_text(
        "👥 DO‘ST TAKLIF QILISH\n\n"
        "💰 Har bir yangi taklif qilingan do‘st uchun:\n"
        "100 000 SO‘M mukofot!\n\n"
        "👇 Quyidagi tugmani bosing va havolani "
        "do‘stlaringizga yuboring.\n\n"
        f"🔗 Sizning havolangiz:\n{referral_link}\n\n"
        "Do‘stingiz havola orqali botga birinchi marta "
        "kirib ro‘yxatdan o‘tsa, bonus hisobingizga qo‘shiladi.",
        reply_markup=keyboard
    )


# ================= BALANS =================

async def balance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    amount = get_balance(update.effective_user.id)

    await update.message.reply_text(
        f"💰 Sizning balansingiz: {amount:,} so‘m"
    )


# ================= TOPSHIRIQLAR =================

async def show_question(update, context, index):
    user_id = update.effective_user.id

    while index < len(TASKS) and completed(user_id, TASKS[index]["id"]):
        index += 1

    if index >= len(TASKS):
        amount = get_balance(user_id)

        keyboard = InlineKeyboardMarkup([
            [
                InlineKeyboardButton(
                    "💳 Uzum virtual karta ochish",
                    url=UZUM_LINK
                )
            ],
            [
                InlineKeyboardButton(
                    "💰 Balansni ko‘rish",
                    callback_data="show_balance"
                )
            ]
        ])

        message = (
            "🎉 Barcha savollarni bajardingiz!\n\n"
            f"💰 Hozirgi balansingiz: {amount:,} so‘m\n\n"
            "Pul mukofotini olish uchun Uzum virtual "
            "kartasini ochish havolasidan foydalaning."
        )

    else:
        task = TASKS[index]

        buttons = [
            [
                InlineKeyboardButton(
                    option,
                    callback_data=f"answer:{index}:{option}"
                )
            ]
            for option in task["options"]
        ]

        keyboard = InlineKeyboardMarkup(buttons)

        message = (
            f"{task['title']}\n\n"
            f"{task['question']}\n\n"
            f"🏆 Mukofot: {task['reward']:,} so‘m"
        )

    if update.callback_query:
        await update.callback_query.message.reply_text(
            message,
            reply_markup=keyboard
        )
    else:
        await update.message.reply_text(
            message,
            reply_markup=keyboard
        )


async def start_tasks(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await show_question(update, context, 0)


async def answer_question(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    _, index, selected = query.data.split(":", 2)
    index = int(index)

    user_id = query.from_user.id
    task = TASKS[index]

    if completed(user_id, task["id"]):
        await query.message.reply_text(
            "Bu savolni avval bajargansiz."
        )
        return

    if selected == task["answer"]:
        add_task_reward(user_id, task)
        amount = get_balance(user_id)

        keyboard = InlineKeyboardMarkup([
            [
                InlineKeyboardButton(
                    "➡️ Keyingi savol",
                    callback_data=f"next:{index + 1}"
                )
            ]
        ])

        await query.message.reply_text(
            "✅ To‘g‘ri javob!\n\n"
            f"🎉 Mukofot: {task['reward']:,} so‘m\n"
            f"💰 Yangi balans: {amount:,} so‘m",
            reply_markup=keyboard
        )

    else:
        await query.message.reply_text(
            "❌ Noto‘g‘ri javob. Yana urinib ko‘ring."
        )
        await show_question(update, context, index)


async def next_question(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    index = int(query.data.split(":")[1])
    await show_question(update, context, index)


async def show_balance_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    amount = get_balance(query.from_user.id)

    await query.message.reply_text(
        f"💰 Sizning balansingiz: {amount:,} so‘m"
    )


# ================= UZUM KARTA =================

async def uzum_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id

    con = db()
    cur = con.cursor()

    cur.execute(
        "INSERT OR IGNORE INTO uzum_clicks (user_id) VALUES (?)",
        (user_id,)
    )

    con.commit()
    con.close()

    await query.message.reply_text(
        "💳 Uzum virtual karta ochish uchun quyidagi havolaga o‘ting:",
        reply_markup=InlineKeyboardMarkup([
            [
                InlineKeyboardButton(
                    "💳 Uzum karta ochish",
                    url=UZUM_LINK
                )
            ]
        ])
    )

    try:
        await context.bot.send_message(
            ADMIN_ID,
            f"💳 Foydalanuvchi Uzum karta havolasini so‘radi.\n"
            f"ID: {user_id}\n"
            f"Username: @{query.from_user.username or 'yo‘q'}"
        )
    except Exception:
        pass


# ================= PUL YECHISH =================

async def withdraw(update: Update, context: ContextTypes.DEFAULT_TYPE):
    amount = get_balance(update.effective_user.id)

    await update.message.reply_text(
        f"💰 Sizning balansingiz: {amount:,} so‘m\n\n"
        "Mukofotni olish uchun Uzum virtual karta oching:",
        reply_markup=InlineKeyboardMarkup([
            [
                InlineKeyboardButton(
                    "💳 Uzum virtual karta ochish",
                    url=UZUM_LINK
                )
            ]
        ])
    )


# ================= ADMIN =================

async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return

    con = db()
    cur = con.cursor()

    cur.execute("SELECT COUNT(*) FROM users")
    users_count = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM uzum_clicks")
    uzum_requests = cur.fetchone()[0]

    cur.execute(
        "SELECT COUNT(*) FROM uzum_rewards WHERE status='approved'"
    )
    approved = cur.fetchone()[0]

    cur.execute("SELECT SUM(balance) FROM users")
    total_balance = cur.fetchone()[0] or 0

    con.close()

    await update.message.reply_text(
        "📊 BOT STATISTIKASI\n\n"
        f"👥 Foydalanuvchilar: {users_count}\n"
        f"💳 Uzum havolasini so‘raganlar: {uzum_requests}\n"
        f"✅ Tasdiqlangan Uzum kartalar: {approved}\n"
        f"💰 Jami balanslar: {total_balance:,} so‘m"
    )


async def uzum_approve(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return

    if not context.args:
        await update.message.reply_text(
            "Foydalanish: /uzumapprove USER_ID"
        )
        return

    try:
        user_id = int(context.args[0])
    except ValueError:
        await update.message.reply_text("USER_ID noto‘g‘ri.")
        return

    con = db()
    cur = con.cursor()

    cur.execute(
        "SELECT status FROM uzum_rewards WHERE user_id=?",
        (user_id,)
    )
    existing = cur.fetchone()

    if existing and existing[0] == "approved":
        con.close()
        await update.message.reply_text("Bu mukofot avval tasdiqlangan.")
        return

    cur.execute("""
        INSERT OR IGNORE INTO uzum_rewards (user_id, amount, status)
        VALUES (?, ?, 'pending')
    """, (user_id, UZUM_REWARD))

    cur.execute("""
        UPDATE uzum_rewards
        SET status='approved'
        WHERE user_id=?
    """, (user_id,))

    cur.execute("""
        UPDATE users
        SET balance = balance + ?
        WHERE user_id=?
    """, (UZUM_REWARD, user_id))

    con.commit()
    con.close()

    await update.message.reply_text(
        f"✅ {user_id} uchun Uzum mukofoti tasdiqlandi."
    )

    try:
        await context.bot.send_message(
            user_id,
            f"🎉 Uzum karta mukofotingiz tasdiqlandi!\n"
            f"💰 Balansingizga {UZUM_REWARD:,} so‘m qo‘shildi."
        )
    except Exception:
        pass


# ================= ASOSIY HANDLER =================

async def menu_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text

    if text == "📋 Topshiriqlar":
        await start_tasks(update, context)

    elif text == "💰 Balans":
        await balance(update, context)

    elif text.startswith("👥 Do‘st taklif qilish"):
        await referral(update, context)

    elif text == "💸 Pul yechish":
        await withdraw(update, context)


def main():
    init_db()

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("stats", stats))
    app.add_handler(CommandHandler("uzumapprove", uzum_approve))

    app.add_handler(
        CallbackQueryHandler(answer_question, pattern=r"^answer:")
    )
    app.add_handler(
        CallbackQueryHandler(next_question, pattern=r"^next:")
    )
    app.add_handler(
        CallbackQueryHandler(show_balance_callback, pattern="^show_balance$")
    )
    app.add_handler(
        CallbackQueryHandler(uzum_request, pattern="^uzum_request$")
    )

    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, menu_handler)
    )

    print("Bot ishga tushdi...")
    app.run_polling()


if __name__ == "__main__":
    main()
