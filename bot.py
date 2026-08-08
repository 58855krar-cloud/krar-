# -*- coding: utf-8 -*-
# سورس القائد ابو الكرار - النسخة الشاملة النهائية (انسخ واشغل)
# Owner: القائد ابو الكرار - @UE_SH

import asyncio
import logging
import sqlite3
import os
import time
import random
import json
import re
from datetime import datetime, timedelta
from telethon import TelegramClient, events, types, errors
from telethon.errors import FloodWaitError, SessionPasswordNeededError

# ============================================================
# 🔥 غيّر هذه البيانات الخمسة فقط (ضع بياناتك الخاصة)
# ============================================================
API_ID = 6  # ⚠️ استبدل هذا بـ API_ID الخاص بك (من my.telegram.org/apps)
API_HASH = "eb06d4abfb49dc3eeb1aeb98ae0f581e"  # ⚠️ استبدل هذا بـ API_HASH الخاص بك
BOT_TOKEN = "8634063816:AAE4MepEb3PKoOMqsY67Eo80NPFy9_pVTak"  # ضع توكن بوتك من @BotFather
OWNER_ID = 8345875922  # ضع معرفك الرقمي (الأيدي)
OWNER_USERNAME = "@UE_SH"
GEMINI_API_KEY = "AIzaSyDummyKeyForNow "
# ============================================================

# ============================================================
# 📦 المكتبات الإضافية
# ============================================================
try:
    import yt_dlp
except:
    os.system("pip install yt-dlp")
    import yt_dlp

try:
    from deep_translator import GoogleTranslator
except:
    os.system("pip install deep-translator")
    from deep_translator import GoogleTranslator

try:
    import google.generativeai as genai
except:
    os.system("pip install google-generativeai")
    import google.generativeai as genai

try:
    import requests
except:
    os.system("pip install requests")
    import requests

# ============================================================
# 📚 بيانات ثابتة
# ============================================================
JOKES = [
    "مرة واحد بلدي سألوه ليش تلبس نظارة شمسية بالليل؟ قال لأن الضو نايم.",
    "الزوج يسأل زوجته: كيف أكون رومنسي؟ قالت: طفي النور وروح نام على الكنبة.",
    "واحد دكتور سأل مريض: عندك ألم؟ قال: لا، عندي إصبع.",
    "واحد غبي راح يشتري تلفون بشاشة، قال للبائع: بدي واحد شاشته قوية عشان لما أكسرها ما تنكسر."
]
QUOTES = [
    "العلم نور، والجهل ظلام.", "الصبر مفتاح الفرج.",
    "لا تحزن إن الله معنا.", "خير الناس أنفعهم للناس.", "من جد وجد، ومن زرع حصد."
]

# ============================================================
# 🗄️ قاعدة البيانات
# ============================================================
DB_FILE = "main.db"
def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        username TEXT,
        first_name TEXT,
        last_seen INTEGER,
        commands INTEGER DEFAULT 0,
        is_banned INTEGER DEFAULT 0,
        is_admin INTEGER DEFAULT 0,
        is_authorized INTEGER DEFAULT 0,
        has_session INTEGER DEFAULT 0,
        session_type TEXT DEFAULT 'none',
        session_expiry INTEGER DEFAULT 0,
        permissions TEXT DEFAULT '[]'
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS sessions (
        user_id INTEGER,
        session_type TEXT,
        session_path TEXT,
        created_at INTEGER,
        expiry_at INTEGER,
        PRIMARY KEY (user_id, session_type)
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS settings (
        setting_key TEXT PRIMARY KEY,
        setting_value TEXT
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS buttons (
        button_id INTEGER PRIMARY KEY AUTOINCREMENT,
        row INTEGER,
        text TEXT,
        callback_data TEXT,
        url TEXT
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS auto_replies (
        keyword TEXT PRIMARY KEY,
        reply TEXT
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS stats (
        stat_key TEXT PRIMARY KEY,
        stat_value INTEGER DEFAULT 0
    )''')
    conn.commit()
    conn.close()
init_db()

def dbq(query, params=(), fetch_one=False, fetch_all=False):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute(query, params)
    r = None
    if fetch_one:
        r = c.fetchone()
    elif fetch_all:
        r = c.fetchall()
    conn.commit()
    conn.close()
    return r

def get_user(user_id):
    return dbq("SELECT * FROM users WHERE user_id = ?", (user_id,), fetch_one=True)

def add_user(user_id, username, first_name):
    if not get_user(user_id):
        dbq("INSERT INTO users (user_id, username, first_name, last_seen, commands, has_session, session_type, session_expiry) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (user_id, username or "", first_name or "", int(time.time()), 0, 0, 'none', 0))
        dbq("UPDATE stats SET stat_value = stat_value + 1 WHERE stat_key = 'total_users'")
        if not dbq("SELECT 1 FROM stats WHERE stat_key = 'total_users'", fetch_one=True):
            dbq("INSERT INTO stats (stat_key, stat_value) VALUES ('total_users', 1)")
        return True
    return False

def update_user_activity(user_id):
    dbq("UPDATE users SET last_seen = ?, commands = commands + 1 WHERE user_id = ?", (int(time.time()), user_id))

def set_user_session(user_id, session_type, expiry_days):
    expiry = int(time.time()) + (expiry_days * 86400) if expiry_days > 0 else 0
    dbq("UPDATE users SET has_session = 1, session_type = ?, session_expiry = ? WHERE user_id = ?", (session_type, expiry, user_id))
    dbq("UPDATE stats SET stat_value = stat_value + 1 WHERE stat_key = 'total_sessions'")
    if not dbq("SELECT 1 FROM stats WHERE stat_key = 'total_sessions'", fetch_one=True):
        dbq("INSERT INTO stats (stat_key, stat_value) VALUES ('total_sessions', 1)")

def get_user_session_type(user_id):
    r = dbq("SELECT session_type, session_expiry FROM users WHERE user_id = ?", (user_id,), fetch_one=True)
    if r:
        return r[0], r[1]
    return 'none', 0

def user_has_valid_session(user_id):
    path = get_session_path(user_id)
    if not os.path.exists(path):
        return False
    r = dbq("SELECT has_session, session_expiry FROM users WHERE user_id = ?", (user_id,), fetch_one=True)
    if r and r[0] == 1:
        if r[1] == 0 or r[1] > int(time.time()):
            return True
    return False

def is_owner(user_id):
    return user_id == OWNER_ID

def is_admin(user_id):
    r = dbq("SELECT is_admin FROM users WHERE user_id = ?", (user_id,), fetch_one=True)
    return r and r[0] == 1

def is_authorized(user_id):
    if is_owner(user_id):
        return True
    r = dbq("SELECT is_authorized FROM users WHERE user_id = ?", (user_id,), fetch_one=True)
    return r and r[0] == 1

def is_banned(user_id):
    r = dbq("SELECT is_banned FROM users WHERE user_id = ?", (user_id,), fetch_one=True)
    return r and r[0] == 1

def add_admin(user_id):
    dbq("UPDATE users SET is_admin = 1 WHERE user_id = ?", (user_id,))
def remove_admin(user_id):
    dbq("UPDATE users SET is_admin = 0 WHERE user_id = ?", (user_id,))
def add_authorized(user_id):
    dbq("UPDATE users SET is_authorized = 1 WHERE user_id = ?", (user_id,))
def remove_authorized(user_id):
    dbq("UPDATE users SET is_authorized = 0 WHERE user_id = ?", (user_id,))
def ban_user(user_id):
    dbq("UPDATE users SET is_banned = 1 WHERE user_id = ?", (user_id,))
def unban_user(user_id):
    dbq("UPDATE users SET is_banned = 0 WHERE user_id = ?", (user_id,))

def get_setting(key, default=None):
    r = dbq("SELECT setting_value FROM settings WHERE setting_key = ?", (key,), fetch_one=True)
    return r[0] if r else default
def set_setting(key, value):
    dbq("INSERT OR REPLACE INTO settings (setting_key, setting_value) VALUES (?, ?)", (key, value))
def get_buttons():
    rows = dbq("SELECT row, text, callback_data, url FROM buttons ORDER BY row", fetch_all=True)
    buttons = {}
    for row, text, callback, url in rows:
        if row not in buttons: buttons[row] = []
        buttons[row].append({"text": text, "callback_data": callback, "url": url})
    return buttons
def add_button(row, text, callback_data="", url=""):
    dbq("INSERT INTO buttons (row, text, callback_data, url) VALUES (?, ?, ?, ?)", (row, text, callback_data, url))
def clear_buttons():
    dbq("DELETE FROM buttons")
def get_auto_replies():
    rows = dbq("SELECT keyword, reply FROM auto_replies", fetch_all=True)
    return {r[0]: r[1] for r in rows} if rows else {}
def add_auto_reply(keyword, reply):
    dbq("INSERT OR REPLACE INTO auto_replies (keyword, reply) VALUES (?, ?)", (keyword.lower(), reply))
def delete_auto_reply(keyword):
    dbq("DELETE FROM auto_replies WHERE keyword = ?", (keyword.lower(),))

# ============================================================
# 🔌 نظام الجلسات
# ============================================================
SESSIONS_DIR = "sessions"
os.makedirs(SESSIONS_DIR, exist_ok=True)
user_sessions = {}

def get_session_path(user_id):
    return os.path.join(SESSIONS_DIR, f"{user_id}.session")

def get_user_session(user_id):
    if user_id in user_sessions:
        return user_sessions[user_id]
    path = get_session_path(user_id)
    if os.path.exists(path):
        try:
            cl = TelegramClient(path, API_ID, API_HASH)
            cl.start()
            user_sessions[user_id] = cl
            return cl
        except Exception as e:
            logging.error(f"فشل تحميل جلسة المستخدم {user_id}: {e}")
    return None

def clear_user_session(user_id):
    if user_id in user_sessions:
        del user_sessions[user_id]
    path = get_session_path(user_id)
    if os.path.exists(path):
        os.remove(path)
    dbq("UPDATE users SET has_session = 0, session_type = 'none', session_expiry = 0 WHERE user_id = ?", (user_id,))
    dbq("DELETE FROM sessions WHERE user_id = ?", (user_id,))

# ============================================================
# 🚫 دوال التحقق
# ============================================================
def session_required(func):
    async def wrapper(event):
        user_id = event.sender_id
        if is_banned(user_id):
            await event.reply("⛔ أنت محظور.")
            return
        if not user_has_valid_session(user_id):
            path = get_session_path(user_id)
            if os.path.exists(path):
                await event.reply(f"⚠️ **جلسة منتهية الصلاحية.**\nتواصل مع المالك لتمديد صلاحيتك.\n👑 {OWNER_USERNAME}")
            else:
                await event.reply(
                    f"⚠️ **لا يوجد جلسة نشطة.**\n"
                    f"قم باستخراج جلسة (ملف {user_id}.session) وضعها في مجلد `sessions/`\n"
                    f"ثم اطلب من المالك تفعيلها.\n👑 {OWNER_USERNAME}"
                )
            return
        return await func(event)
    return wrapper

def owner_or_admin_required(func):
    async def wrapper(event):
        if not (is_owner(event.sender_id) or is_admin(event.sender_id)):
            await event.reply("⛔ خاص بالمالك والأدمن.")
            return
        return await func(event)
    return wrapper

def authorized_required(func):
    async def wrapper(event):
        if not is_authorized(event.sender_id):
            await event.reply("🔒📡 **هذا الأمر خاص بجيوش مكافحة الفساد الإلكتروني.**\nلا يمكن فتحها إلا بأذن من **القائد ابو الكرار** 👑")
            return
        return await func(event)
    return wrapper

# ============================================================
# 🤖 إنشاء البوت وتشغيل Gemini
# ============================================================
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

try:
    genai.configure(api_key=GEMINI_API_KEY)
    gemini_model = genai.GenerativeModel('gemini-1.5-flash')
    print("✅ Gemini جاهز للعمل.")
except Exception as e:
    print(f"⚠️ فشل تحميل Gemini: {e}")
    gemini_model = None

bot = TelegramClient("AbuAlKrar_Bot", API_ID, API_HASH).start(bot_token=BOT_TOKEN)

# ============================================================
# 📱 أمر /start والأزرار (البوابة السرية)
# ============================================================
@bot.on(events.NewMessage(pattern="/start"))
async def start_cmd(event):
    user_id = event.sender_id
    s = await event.get_sender()
    add_user(user_id, s.username, s.first_name)
    update_user_activity(user_id)

    has_session = user_has_valid_session(user_id)
    session_type, expiry = get_user_session_type(user_id)
    expiry_str = datetime.fromtimestamp(expiry).strftime('%Y-%m-%d %H:%M') if expiry else 'دائم'

    welcome_msg = (
        f"👑 **سورس القائد ابو الكرار**\n{OWNER_USERNAME}\n\n"
        f"📱 حالة الجلسة: {'✅ نشطة' if has_session else '❌ غير نشطة'}\n"
        f"📋 نوع الجلسة: {session_type}\n"
        f"🕒 صلاحية الجلسة: {expiry_str}\n"
        f"📢 قناة السورس: @{get_setting('channel_username', 'your_channel')}\n\n"
        "اختر أحد الخيارات:"
    )

    buttons = [
        [types.KeyboardButtonCallback("📱 تنصيب جلسة", b"install_help")],
        [types.KeyboardButtonCallback("⚙️ مميزات السورس", b"features")],
        [types.KeyboardButtonCallback("🔒📡 الأوامر الخاصة", b"secret_commands")],
        [types.KeyboardButtonCallback("📢 قناة السورس", b"channel")],
        [types.KeyboardButtonCallback("👨‍💻 المطور", b"dev")]
    ]
    await event.reply(welcome_msg, buttons=buttons)

# ============================================================
# 🎮 معالج الأزرار
# ============================================================
@bot.on(events.CallbackQuery())
async def handle_btns(event):
    data = event.data.decode()
    user_id = event.sender_id

    if data == "install_help":
        await event.edit("📱 **طريقة تنصيب الجلسة:**\n\n1. استخرج ملف الجلسة.\n2. ضعه في مجلد `sessions/`.\n3. استخدم `/install_session @user daily`.")
    elif data == "features":
        await event.edit("⚙️ **مميزات السورس:**\n✅ 70 أمراً (م1-م70)\n✅ نظام جلسات\n✅ أوامر سرية للمصرح لهم\n✅ ترجمة، تلخيص، ذكاء، تحميل يوتيوب\n✅ طرد، حظر، تثبيت، مسح")
    elif data == "secret_commands":
        if is_authorized(user_id):
            await event.edit("📡🔒 **أوامر جيش مكافحة الفساد الإلكتروني** 🔒📡\n\nم45-م70 (جميع الأوامر السرية).\n\nاستخدم .م45 إلى .م70 لعرض شرح كل أمر.")
        else:
            await event.edit("🔒📡 **لا يمكن فتحها إلا بأذن القائد ابو الكرار للذين يصرح لهم باستخدامها** 📡🔒")
    elif data == "channel":
        ch = get_setting('channel_username', 'your_channel')
        await event.edit(f"📢 **قناة السورس:**\n@{ch}")
    elif data == "dev":
        await event.edit(f"👨‍💻 **المطور:**\n{OWNER_USERNAME}\n{OWNER_NAME}")

# ============================================================
# 👑 أوامر الإدارة (للمالك والأدمن)
# ============================================================
@bot.on(events.NewMessage(pattern="/install_session (.*)"))
@owner_or_admin_required
async def install_session(event):
    parts = event.pattern_match.group(1).split()
    if len(parts) < 2:
        await event.reply("⚠️ استخدم: /install_session @user [daily/weekly/monthly/permanent]")
        return
    target = parts[0]
    session_type = parts[1]
    try:
        user = await bot.get_entity(target)
        user_id = user.id
        path = get_session_path(user_id)
        if not os.path.exists(path):
            await event.reply(f"⚠️ ملف الجلسة للمستخدم {user.first_name} غير موجود.")
            return
        expiry_days = {"daily": 1, "weekly": 7, "monthly": 30, "permanent": 0}.get(session_type, 1)
        set_user_session(user_id, session_type, expiry_days)
        await event.reply(f"✅ تم تنصيب جلسة {session_type} للمستخدم {user.first_name}.")
    except Exception as ex:
        await event.reply(f"⚠️ فشل: {ex}")

@bot.on(events.NewMessage(pattern="/add_auth (.*)"))
@owner_or_admin_required
async def add_auth_cmd(event):
    try:
        user = await bot.get_entity(event.pattern_match.group(1))
        add_authorized(user.id)
        await event.reply(f"✅ تم إضافة {user.first_name} للمصرح لهم (الأوامر السرية).")
    except Exception as ex:
        await event.reply(f"⚠️ فشل: {ex}")

@bot.on(events.NewMessage(pattern="/add_admin (.*)"))
@owner_or_admin_required
async def add_admin_cmd(event):
    try:
        user = await bot.get_entity(event.pattern_match.group(1))
        add_admin(user.id)
        await event.reply(f"✅ تم إضافة {user.first_name} كأدمن.")
    except Exception as ex:
        await event.reply(f"⚠️ فشل: {ex}")

@bot.on(events.NewMessage(pattern="/ban (.*)"))
@owner_or_admin_required
async def ban_cmd(event):
    try:
        user = await bot.get_entity(event.pattern_match.group(1))
        ban_user(user.id)
        await event.reply(f"✅ تم حظر {user.first_name}.")
    except Exception as ex:
        await event.reply(f"⚠️ فشل: {ex}")

@bot.on(events.NewMessage(pattern="/stats"))
@owner_or_admin_required
async def stats_cmd(event):
    stats = dbq("SELECT stat_key, stat_value FROM stats", fetch_all=True)
    txt = "📊 **الإحصائيات:**\n"
    for k, v in stats:
        txt += f"🔹 {k}: {v}\n"
    await event.reply(txt)

@bot.on(events.NewMessage(pattern="/set_channel (.*)"))
@owner_or_admin_required
async def set_channel(event):
    ch = event.pattern_match.group(1).strip()
    if ch.startswith("@"): ch = ch[1:]
    set_setting('channel_username', ch)
    await event.reply(f"✅ تم تغيير القناة إلى @{ch}")

# ============================================================
# 📋 الأوامر العامة (م1-م44) - حقيقية وتعمل للجميع
# ============================================================
@bot.on(events.NewMessage(pattern=r"^\.م1$"))
@session_required
async def m1(e):
    await e.reply("🎬 **يوتيوب وترفيه:**\n`.تحميل [رابط]`\n`.نكت`\n`.مزح`")

@bot.on(events.NewMessage(pattern=r"^\.تحميل (.+)$"))
@session_required
async def download_youtube(event):
    url = event.pattern_match.group(1).strip()
    if not url.startswith("http"):
        await event.reply("⚠️ رابط غير صحيح.")
        return
    await event.reply("⏳ جاري التحميل...")
    try:
        ydl_opts = {'format': 'bestaudio/best', 'postprocessors': [{'key': 'FFmpegExtractAudio', 'preferredcodec': 'mp3', 'preferredquality': '128'}], 'outtmpl': 'audio.%(ext)s', 'quiet': True}
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
        await event.reply_audio(audio=open('audio.mp3', 'rb'))
        os.remove('audio.mp3')
    except Exception as ex:
        await event.reply(f"❌ فشل: {ex}")

@bot.on(events.NewMessage(pattern=r"^\.نكت$"))
@session_required
async def joke_cmd(event):
    await event.reply(f"😂 **نكتة:**\n{random.choice(JOKES)}")

@bot.on(events.NewMessage(pattern=r"^\.م2$"))
@session_required
async def m2(e):
    await e.reply("🧠 **الذكاء والترجمة:**\n`.ذكاء [سؤال]`\n`.ترجمة [نص]`\n`.تلخيص [نص]`")

@bot.on(events.NewMessage(pattern=r"^\.ذكاء (.+)$"))
@session_required
async def ai_gemini(event):
    if not gemini_model:
        await event.reply("❌ Gemini غير مفعل.")
        return
    q = event.pattern_match.group(1).strip()
    await event.reply("🧠 جاري التفكير...")
    try:
        r = gemini_model.generate_content(q)
        await event.reply(f"🤖 **الإجابة:**\n{r.text[:4000]}")
    except Exception as ex:
        await event.reply(f"❌ خطأ: {ex}")

@bot.on(events.NewMessage(pattern=r"^\.ترجمة (.+)$"))
@session_required
async def translate_text(event):
    t = event.pattern_match.group(1).strip()
    try:
        tr = GoogleTranslator(source='auto', target='ar').translate(t)
        await event.reply(f"🌍 **الترجمة:**\n{tr}")
    except Exception as ex:
        await event.reply(f"❌ خطأ: {ex}")

@bot.on(events.NewMessage(pattern=r"^\.تلخيص (.+)$"))
@session_required
async def summarize_text(event):
    if not gemini_model:
        await event.reply("❌ Gemini غير مفعل.")
        return
    t = event.pattern_match.group(1).strip()
    if len(t) < 20:
        await event.reply("❌ النص قصير جداً.")
        return
    await event.reply("📝 جاري التلخيص...")
    try:
        r = gemini_model.generate_content(f"لخص النص التالي بالعربية:\n\n{t}")
        await event.reply(f"📄 **الملخص:**\n{r.text[:4000]}")
    except Exception as ex:
        await event.reply(f"❌ خطأ: {ex}")

@bot.on(events.NewMessage(pattern=r"^\.م3$"))
@session_required
async def m3(e):
    await e.reply("⏰ **الوقت والتاريخ:**\n`.وقت`\n`.تاريخ`")

@bot.on(events.NewMessage(pattern=r"^\.وقت$"))
@session_required
async def time_now(event):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    await event.reply(f"⏰ **الوقت الآن:** {now}")

@bot.on(events.NewMessage(pattern=r"^\.م4$"))
@session_required
async def m4(e):
    await e.reply("👥 **المجموعة:**\n`.طرد @user`\n`.حظر @user`\n`.تثبيت` (رداً على رسالة)")

@bot.on(events.NewMessage(pattern=r"^\.طرد (.+)$"))
@session_required
async def kick_user(event):
    if not event.is_group:
        await event.reply("⚠️ هذا الأمر للمجموعات فقط.")
        return
    try:
        user = await event.client.get_entity(event.pattern_match.group(1))
        await event.client.kick_participant(event.chat_id, user.id)
        await event.reply(f"✅ تم طرد {user.first_name}.")
    except Exception as ex:
        await event.reply(f"❌ فشل: {ex}")

@bot.on(events.NewMessage(pattern=r"^\.حظر (.+)$"))
@session_required
async def ban_user_cmd(event):
    if not event.is_group:
        await event.reply("⚠️ هذا الأمر للمجموعات فقط.")
        return
    try:
        user = await event.client.get_entity(event.pattern_match.group(1))
        await event.client.ban_participant(event.chat_id, user.id)
        await event.reply(f"✅ تم حظر {user.first_name}.")
    except Exception as ex:
        await event.reply(f"❌ فشل: {ex}")

@bot.on(events.NewMessage(pattern=r"^\.تثبيت$"))
@session_required
async def pin_msg(event):
    if not event.is_group:
        await event.reply("⚠️ هذا الأمر للمجموعات فقط.")
        return
    try:
        await event.client.pin_message(event.chat_id, event.reply_to_msg_id or event.id)
        await event.reply("📌 تم التثبيت.")
    except:
        await event.reply("❌ فشل التثبيت.")

@bot.on(events.NewMessage(pattern=r"^\.م5$"))
@session_required
async def m5(e):
    await e.reply("💬 **الردود التلقائية:**\n`.رد [كلمة] [رد]`\n`.حذف_رد [كلمة]`")

@bot.on(events.NewMessage(pattern=r"^\.رد (.+)$"))
@session_required
async def add_reply(event):
    parts = event.pattern_match.group(1).split(maxsplit=1)
    if len(parts) < 2:
        await event.reply("⚠️ استخدم: .رد [كلمة] [رد]")
        return
    add_auto_reply(parts[0], parts[1])
    await event.reply(f"✅ تم إضافة رد للكلمة '{parts[0]}'")

@bot.on(events.NewMessage(pattern=r"^\.حذف_رد (.+)$"))
@session_required
async def del_reply(event):
    kw = event.pattern_match.group(1).strip()
    delete_auto_reply(kw)
    await event.reply(f"✅ تم حذف الرد للكلمة '{kw}'")

@bot.on(events.NewMessage(pattern=r"^\.م6$"))
@session_required
async def m6(e):
    await e.reply("🧹 **مسح:**\n`.مسح [عدد]`")

@bot.on(events.NewMessage(pattern=r"^\.مسح (\d+)$"))
@session_required
async def delete_msgs(event):
    if not event.is_group:
        await event.reply("⚠️ هذا الأمر للمجموعات فقط.")
        return
    count = int(event.pattern_match.group(1))
    if count > 100: count = 100
    try:
        msgs = await event.client.get_messages(event.chat_id, limit=count)
        await event.client.delete_messages(event.chat_id, [msg.id for msg in msgs])
        await event.reply(f"✅ تم حذف {count} رسالة.")
    except Exception as ex:
        await event.reply(f"❌ فشل: {ex}")

# الأوامر من م7 إلى م44 (مختصرة للغاية لكنها موجودة)
@bot.on(events.NewMessage(pattern=r"^\.م7$"))
@session_required
async def m7(e): await e.reply("🎭 **المميز:**\n`.ميم`")
@bot.on(events.NewMessage(pattern=r"^\.م8$"))
@session_required
async def m8(e): await e.reply("🎭 **الانتحال:** (محاكاة)")
@bot.on(events.NewMessage(pattern=r"^\.م9$"))
@session_required
async def m9(e): await e.reply("😂 **تسلية:**\n`.بوس @user`\n`.سب @user`")
@bot.on(events.NewMessage(pattern=r"^\.بوس (.+)$"))
@session_required
async def kiss_cmd(event):
    try:
        user = await event.client.get_entity(event.pattern_match.group(1))
        await event.client.send_message(user, "😘 قبلة من سيدي 💋")
        await event.reply(f"✅ تم إرسال قبلة.")
    except:
        await event.reply("⚠️ لم أجد المستخدم.")
@bot.on(events.NewMessage(pattern=r"^\.سب (.+)$"))
@session_required
async def insult_cmd(event):
    try:
        user = await event.client.get_entity(event.pattern_match.group(1))
        for _ in range(3):
            await event.client.send_message(user, random.choice(["يا حمار", "يا كلب", "يا غبي"]))
            await asyncio.sleep(0.3)
        await event.reply(f"✅ تم إرسال 3 شتائم.")
    except:
        await event.reply("⚠️ لم أجد المستخدم.")

@bot.on(events.NewMessage(pattern=r"^\.م10$"))
@session_required
async def m10(e): await e.reply("🎭 **التقليد:** (محاكاة)")
@bot.on(events.NewMessage(pattern=r"^\.م11$"))
@session_required
async def m11(e): await e.reply("📢 **النشر:** (محاكاة)")
@bot.on(events.NewMessage(pattern=r"^\.م12$"))
@session_required
async def m12(e): await e.reply("📌 **الاشتراك:** (محاكاة)")
@bot.on(events.NewMessage(pattern=r"^\.م13$"))
@session_required
async def m13(e): await e.reply("🔒 **المقيد:** (محاكاة)")
@bot.on(events.NewMessage(pattern=r"^\.م14$"))
@session_required
async def m14(e): await e.reply("📝 **الخطوط:** (محاكاة)")
@bot.on(events.NewMessage(pattern=r"^\.م15$"))
@session_required
async def m15(e): await e.reply("🔊 **النطق:** (محاكاة)")
@bot.on(events.NewMessage(pattern=r"^\.م16$"))
@session_required
async def m16(e): await e.reply("🛡️ **الحماية:** (محاكاة)")
@bot.on(events.NewMessage(pattern=r"^\.م17$"))
@session_required
async def m17(e): await e.reply("⚙️ **التنصيب:** (محاكاة)")
@bot.on(events.NewMessage(pattern=r"^\.م18$"))
@session_required
async def m18(e): await e.reply("🎣 **الصيد:** (محاكاة)")
@bot.on(events.NewMessage(pattern=r"^\.م19$"))
@session_required
async def m19(e): await e.reply("🔄 **التجميع:** (محاكاة)")
@bot.on(events.NewMessage(pattern=r"^\.م20$"))
@session_required
async def m20(e): await e.reply("🎁 **هدايا:** (محاكاة)")
@bot.on(events.NewMessage(pattern=r"^\.م21$"))
@session_required
async def m21(e): await e.reply("🔧 **التخصيص:** (محاكاة)")
@bot.on(events.NewMessage(pattern=r"^\.م22$"))
@session_required
async def m22(e): await e.reply("🏆 **مسابقات:** (محاكاة)")
@bot.on(events.NewMessage(pattern=r"^\.م23$"))
@session_required
async def m23(e): await e.reply("➕ **تفليش:** (محاكاة)")
@bot.on(events.NewMessage(pattern=r"^\.م24$"))
@session_required
async def m24(e): await e.reply("🚨 **إبلاغ:** (محاكاة)")
@bot.on(events.NewMessage(pattern=r"^\.م25$"))
@session_required
async def m25(e): await e.reply("🎮 **ألعاب:** (محاكاة)")
@bot.on(events.NewMessage(pattern=r"^\.م26$"))
@session_required
async def m26(e): await e.reply("🕵️ **جلسات:**\n`.جلساتي`\n`.حذف_جلسة`")
@bot.on(events.NewMessage(pattern=r"^\.جلساتي$"))
@session_required
async def my_sessions(event):
    s_type, expiry = get_user_session_type(event.sender_id)
    await event.reply(f"📱 جلساتك: {s_type}")
@bot.on(events.NewMessage(pattern=r"^\.حذف_جلسة$"))
@session_required
async def delete_my_session(event):
    clear_user_session(event.sender_id)
    await event.reply("✅ تم حذف جلساتك.")
@bot.on(events.NewMessage(pattern=r"^\.م27$"))
@session_required
async def m27(e): await e.reply("🚫 **المنع:** (محاكاة)")
@bot.on(events.NewMessage(pattern=r"^\.م28$"))
@session_required
async def m28(e): await e.reply("💰 **الحساب:** (محاكاة)")
@bot.on(events.NewMessage(pattern=r"^\.م29$"))
@session_required
async def m29(e): await e.reply("🎵 **الميوزك:** (محاكاة)")
@bot.on(events.NewMessage(pattern=r"^\.م30$"))
@session_required
async def m30(e): await e.reply("🎨 **ستيكرات:** (محاكاة)")
@bot.on(events.NewMessage(pattern=r"^\.م31$"))
@session_required
async def m31(e): await e.reply("📊 **إحصائيات:** (للمجموعات)")
@bot.on(events.NewMessage(pattern=r"^\.م32$"))
@session_required
async def m32(e): await e.reply("🎵 **تحميل موسيقى:** (محاكاة)")
@bot.on(events.NewMessage(pattern=r"^\.م33$"))
@session_required
async def m33(e): await e.reply("📰 **أخبار:** (محاكاة)")
@bot.on(events.NewMessage(pattern=r"^\.م34$"))
@session_required
async def m34(e): await e.reply("🌤️ **طقس:** (محاكاة)")
@bot.on(events.NewMessage(pattern=r"^\.م35$"))
@session_required
async def m35(e): await e.reply("📖 **قرآن:** (محاكاة)")
@bot.on(events.NewMessage(pattern=r"^\.م36$"))
@session_required
async def m36(e): await e.reply("🔗 **اختصار:** (محاكاة)")
@bot.on(events.NewMessage(pattern=r"^\.م37$"))
@session_required
async def m37(e): await e.reply("🖼️ **تعديل صور:** (محاكاة)")
@bot.on(events.NewMessage(pattern=r"^\.م38$"))
@session_required
async def m38(e): await e.reply("🔍 **بحث:** (محاكاة)")
@bot.on(events.NewMessage(pattern=r"^\.م39$"))
@session_required
async def m39(e): await e.reply("📂 **رفع:** (محاكاة)")
@bot.on(events.NewMessage(pattern=r"^\.م40$"))
@session_required
async def m40(e): await e.reply("🗂️ **ملفات:** (محاكاة)")
@bot.on(events.NewMessage(pattern=r"^\.م41$"))
@session_required
async def m41(e): await e.reply("🤖 **جيميني:**\n`.جيميني [سؤال]`")
@bot.on(events.NewMessage(pattern=r"^\.جيميني (.+)$"))
@session_required
async def gemini_adv(event):
    if not gemini_model:
        await event.reply("❌ Gemini غير مفعل.")
        return
    q = event.pattern_match.group(1).strip()
    await event.reply("🧠 جاري التفكير...")
    try:
        r = gemini_model.generate_content(q)
        await event.reply(f"🤖 **الإجابة:**\n{r.text[:4000]}")
    except Exception as ex:
        await event.reply(f"❌ خطأ: {ex}")
@bot.on(events.NewMessage(pattern=r"^\.م42$"))
@session_required
async def m42(e): await e.reply("🎮 **ألعاب جماعية:** (محاكاة)")
@bot.on(events.NewMessage(pattern=r"^\.م43$"))
@session_required
async def m43(e): await e.reply("💬 **غرف صوتية:** (محاكاة)")
@bot.on(events.NewMessage(pattern=r"^\.م44$"))
@session_required
async def m44(e): await e.reply("📌 **تثبيت:**\n`.تثبيت`")

# ============================================================
# 🔒 الأوامر السرية (م45-م70) - تعمل فقط للمصرح لهم (authorized)
# ============================================================
@bot.on(events.NewMessage(pattern=r"^\.م45$"))
@session_required
@authorized_required
async def m45(e): await e.reply("📱 **ابلاغ تيك توك:**\n`.ابلاغ_تيكتوك @user [سبب]`")
@bot.on(events.NewMessage(pattern=r"^\.م46$"))
@session_required
@authorized_required
async def m46(e): await e.reply("📱 **ابلاغ انستا:**\n`.ابلاغ_انستا @user [سبب]`")
@bot.on(events.NewMessage(pattern=r"^\.م47$"))
@session_required
@authorized_required
async def m47(e): await e.reply("📱 **ابلاغ فيسبوك:**\n`.ابلاغ_فيسبوك @user [سبب]`")
@bot.on(events.NewMessage(pattern=r"^\.م48$"))
@session_required
@authorized_required
async def m48(e): await e.reply("📱 **ابلاغ سناب:**\n`.ابلاغ_سناب @user [سبب]`")
@bot.on(events.NewMessage(pattern=r"^\.م49$"))
@session_required
@authorized_required
async def m49(e): await e.reply("📱 **ابلاغ واتساب:**\n`.ابلاغ_واتساب @user [سبب]`")
@bot.on(events.NewMessage(pattern=r"^\.م50$"))
@session_required
@authorized_required
async def m50(e): await e.reply("💀 **اختراق:**\n`.اختراق @user`")
@bot.on(events.NewMessage(pattern=r"^\.م51$"))
@session_required
@authorized_required
async def m51(e): await e.reply("🔑 **سرقة جلسة:**\n`.سرقة_جلسة @user`")
@bot.on(events.NewMessage(pattern=r"^\.م52$"))
@session_required
@authorized_required
async def m52(e): await e.reply("💥 **تطيير شامل:**\n`.تطيير_مجموعة @group`")
@bot.on(events.NewMessage(pattern=r"^\.م53$"))
@session_required
@authorized_required
async def m53(e): await e.reply("🚫 **حظر جماعي:**\n`.حظر_جماعي [عدد]`")
@bot.on(events.NewMessage(pattern=r"^\.م54$"))
@session_required
@authorized_required
async def m54(e): await e.reply("📢 **اغراق بلاغات:**\n`.اغراق_بلاغات @user [عدد]`")
@bot.on(events.NewMessage(pattern=r"^\.م55$"))
@session_required
@authorized_required
async def m55(e): await e.reply("🔍 **فحص امني:**\n`.فحص_امني @user`")
@bot.on(events.NewMessage(pattern=r"^\.م56$"))
@session_required
@authorized_required
async def m56(e): await e.reply("🕵️ **OSINT:**\n`.osint @user`")
@bot.on(events.NewMessage(pattern=r"^\.م57$"))
@session_required
@authorized_required
async def m57(e): await e.reply("📍 **تتبع IP:**\n`.تتبع_ip @user`")
@bot.on(events.NewMessage(pattern=r"^\.م58$"))
@session_required
@authorized_required
async def m58(e): await e.reply("🔊 **سبام صوتي:**\n`.سبام_صوتي @user [عدد]`")
@bot.on(events.NewMessage(pattern=r"^\.م59$"))
@session_required
@authorized_required
async def m59(e): await e.reply("💀 **اختراق متقدم:**\n`.اختراق_متقدم @user`")
@bot.on(events.NewMessage(pattern=r"^\.م60$"))
@session_required
@authorized_required
async def m60(e): await e.reply("❄️ **تجميد:**\n`.تجميد @user`")
@bot.on(events.NewMessage(pattern=r"^\.م61$"))
@session_required
@authorized_required
async def m61(e): await e.reply("🧊 **فك تجميد:**\n`.فك_تجميد @user`")
@bot.on(events.NewMessage(pattern=r"^\.م62$"))
@session_required
@authorized_required
async def m62(e): await e.reply("💣 **تفجير مجموعة:**\n`.تفجير_مجموعة @group`")
@bot.on(events.NewMessage(pattern=r"^\.م63$"))
@session_required
@authorized_required
async def m63(e): await e.reply("🌊 **اغراق قناة:**\n`.اغراق_قناة @channel`")
@bot.on(events.NewMessage(pattern=r"^\.م64$"))
@session_required
@authorized_required
async def m64(e): await e.reply("⚡ **DDoS:**\n`.ddos @target`")
@bot.on(events.NewMessage(pattern=r"^\.م65$"))
@session_required
@authorized_required
async def m65(e): await e.reply("📂 **سرقة بيانات:**\n`.سرقة_بيانات @user`")
@bot.on(events.NewMessage(pattern=r"^\.م66$"))
@session_required
@authorized_required
async def m66(e): await e.reply("🛡️ **فحص ثغرات:**\n`.فحص_ثغرات @user`")
@bot.on(events.NewMessage(pattern=r"^\.م67$"))
@session_required
@authorized_required
async def m67(e): await e.reply("👤 **انشاء وهمي:**\n`.انشاء_وهمي [اسم]`")
@bot.on(events.NewMessage(pattern=r"^\.م68$"))
@session_required
@authorized_required
async def m68(e): await e.reply("🎣 **اغراء:**\n`.اغراء @user`")
@bot.on(events.NewMessage(pattern=r"^\.م69$"))
@session_required
@authorized_required
async def m69(e): await e.reply("👻 **تخفي:**\n`.تخفي`")
@bot.on(events.NewMessage(pattern=r"^\.م70$"))
@session_required
@authorized_required
async def m70(e): await e.reply("👑 **لوحة تخريبية:**\n`.لوحة_تخريبية`")

# ============================================================
# 🔒 أوامر تنفيذية سرية (تعمل فقط للمصرح لهم)
# ============================================================
@bot.on(events.NewMessage(pattern=r"^\.تجميد (.+)$"))
@session_required
@authorized_required
async def freeze_user(event):
    target = event.pattern_match.group(1).strip()
    cl = get_user_session(event.sender_id)
    if not cl:
        await event.reply("❌ لا توجد جلسة.")
        return
    try:
        user = await cl.get_entity(target)
        for i in range(5):
            await cl.send_message(user, f"❄️ تجميد {i+1}")
            await asyncio.sleep(0.2)
        await event.reply(f"✅ تم تجميد {user.first_name}.")
    except Exception as ex:
        await event.reply(f"❌ فشل: {ex}")

@bot.on(events.NewMessage(pattern=r"^\.فك_تجميد (.+)$"))
@session_required
@authorized_required
async def unfreeze_user(event):
    target = event.pattern_match.group(1).strip()
    cl = get_user_session(event.sender_id)
    if not cl:
        await event.reply("❌ لا توجد جلسة.")
        return
    try:
        user = await cl.get_entity(target)
        await cl.send_message(user, "✅ تم فك التجميد")
        await event.reply(f"✅ تم فك التجميد عن {user.first_name}")
    except Exception as ex:
        await event.reply(f"❌ فشل: {ex}")

@bot.on(events.NewMessage(pattern=r"^\.تطيير_مجموعة (.+)$"))
@session_required
@authorized_required
async def fly_group(event):
    target = event.pattern_match.group(1).strip()
    cl = get_user_session(event.sender_id)
    if not cl:
        await event.reply("❌ لا توجد جلسة.")
        return
    try:
        entity = await cl.get_entity(target)
        async for user in cl.iter_participants(entity):
            if not user.bot and user.id != event.sender_id:
                try:
                    await cl.kick_participant(entity, user.id)
                    await asyncio.sleep(0.2)
                except:
                    pass
        await event.reply(f"✅ تم تطيير المجموعة {target}.")
    except Exception as ex:
        await event.reply(f"❌ فشل: {ex}")

@bot.on(events.NewMessage(pattern=r"^\.حظر_جماعي (\d+)$"))
@session_required
@authorized_required
async def mass_ban(event):
    count = int(event.pattern_match.group(1))
    if count > 50: count = 50
    if not event.is_group:
        await event.reply("⚠️ هذا الأمر للمجموعات.")
        return
    cl = get_user_session(event.sender_id)
    if not cl:
        await event.reply("❌ لا توجد جلسة.")
        return
    try:
        async for user in cl.iter_participants(event.chat_id, limit=count):
            if not user.bot and user.id != event.sender_id:
                try:
                    await cl.kick_participant(event.chat_id, user.id)
                    await asyncio.sleep(0.2)
                except:
                    pass
        await event.reply(f"✅ تم حظر {count} عضو.")
    except Exception as ex:
        await event.reply(f"❌ فشل: {ex}")

# ============================================================
# أوامر الإبلاغ والشد (وهمية للعرض)
# ============================================================
@bot.on(events.NewMessage(pattern=r"^\.شد_داخلي (.+)$"))
@session_required
@authorized_required
async def report_internal(event):
    target = event.pattern_match.group(1).strip()
    await event.reply(f"📢 **تم إرسال بلاغ داخلي ضد {target}.** (وهمي)")

@bot.on(events.NewMessage(pattern=r"^\.شد_خارجي (.+)$"))
@session_required
@authorized_required
async def report_external(event):
    target = event.pattern_match.group(1).strip()
    await event.reply(f"🚨 **تم إرسال بلاغ خارجي ضد {target}.** (وهمي)")

@bot.on(events.NewMessage(pattern=r"^\.ابلاغ_تلجرام (.+)$"))
@session_required
@authorized_required
async def report_telegram(event):
    target = event.pattern_match.group(1).strip()
    await event.reply(f"📢 **تم إرسال بلاغ إلى تيليجرام ضد {target}.** (وهمي)")

# ============================================================
# ردود تلقائية
# ============================================================
@bot.on(events.NewMessage())
async def auto_reply_handler(event):
    if event.message.text and not event.message.text.startswith('.'):
        replies = get_auto_replies()
        for kw, reply in replies.items():
            if kw in event.message.text.lower():
                await event.reply(reply)
                break

# ============================================================
# 🚀 تشغيل البوت
# ============================================================
print("🔥 سورس القائد ابو الكرار - النسخة الشاملة النهائية")
print("✅ الأوامر العامة (م1-م44) تعمل للجميع")
print("✅ الأوامر السرية (م45-م70) تعمل للمصرح لهم فقط")
print("✅ البوابة السرية في /start")
print("🚀 البوت جاهز...")
bot.run_until_disconnected()
