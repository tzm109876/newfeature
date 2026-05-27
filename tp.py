import telebot
from telebot import types
import json
import os
import random
import string
import uuid
import requests
from datetime import datetime
import pytz
import urllib3
import time
import re
import traceback

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# --- Configuration ---
API_TOKEN = '8684402273:AAGM1H3ljAllicvHuoRyTBSuh7aN85hohrU'
ADMIN_ID = 6931544887
bot = telebot.TeleBot(API_TOKEN)

# Data Files
PENDING_FILE = "formula_x_pending.json"
USAGE_FILE = "formula_x_usage.json"
STOCK_FILE = "formula_x_stock.json"
USERS_FILE = "formula_x_users.json"
HISTORY_FILE = "formula_x_history.json"
SETTINGS_FILE = "formula_x_settings.json" 
KEYS_FILE = "formula_x_keys.json" 
DEPOSIT_FILE = "formula_x_deposits.json"
MAX_LIMIT_GB = 3000

# --- Database Management ---
def save_db(file, data):
    with open(file, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)

def load_db(file):
    if not os.path.exists(file): return {}
    with open(file, "r", encoding="utf-8") as f:
        try: return json.load(f)
        except: return {}

# --- Access Check Logic ---
def check_access(uid):
    if uid == ADMIN_ID: return True
    db = load_db(USERS_FILE)
    user = db.get(str(uid), {})
    return user.get("is_authorized", False)

# --- Custom Settings & Stock Logic ---
def toggle_visibility(prod):
    db = load_db(SETTINGS_FILE)
    hidden = db.get("hidden_prods", [])
    if prod in hidden: hidden.remove(prod)
    else: hidden.append(prod)
    db["hidden_prods"] = hidden
    save_db(SETTINGS_FILE, db)

def is_hidden(prod):
    return prod in load_db(SETTINGS_FILE).get("hidden_prods", [])

def get_stock(prod):
    return load_db(STOCK_FILE).get(prod, [])

def pop_stock(prod):
    db = load_db(STOCK_FILE)
    if prod not in db or len(db[prod]) == 0: return None
    acc = db[prod].pop(0) 
    save_db(STOCK_FILE, db)
    return acc

def add_user(uid, name):
    db = load_db(USERS_FILE)
    if str(uid) not in db:
        db[str(uid)] = {
            "name": name, 
            "joined": datetime.now(pytz.timezone('Asia/Yangon')).strftime("%Y-%m-%d %H:%M"),
            "is_authorized": False
        }
        save_db(USERS_FILE, db)

def add_order_history(uid, oid, prod_desc, status, date_str):
    db = load_db(HISTORY_FILE)
    if str(uid) not in db: db[str(uid)] = []
    db[str(uid)].append({"oid": oid, "desc": prod_desc, "status": status, "date": date_str})
    save_db(HISTORY_FILE, db)

def get_wallet_balance(uid):
    db = load_db(USERS_FILE)
    return db.get(str(uid), {}).get("balance", 0)

def add_wallet_balance(uid, amount):
    db = load_db(USERS_FILE)
    if str(uid) not in db:
        db[str(uid)] = {"name": "", "joined": "", "is_authorized": True, "balance": 0}
    db[str(uid)]["balance"] = db[str(uid)].get("balance", 0) + amount
    save_db(USERS_FILE, db)

def deduct_wallet_balance(uid, amount):
    db = load_db(USERS_FILE)
    if str(uid) not in db:
        return False
    current = db[str(uid)].get("balance", 0)
    if current < amount:
        return False
    db[str(uid)]["balance"] = current - amount
    db[str(uid)]["total_spent"] = db[str(uid)].get("total_spent", 0) + amount
    save_db(USERS_FILE, db)
    return True

def get_total_spent(uid):
    db = load_db(USERS_FILE)
    return db.get(str(uid), {}).get("total_spent", 0)

def update_order_history(uid, oid, new_status):
    db = load_db(HISTORY_FILE)
    if str(uid) in db:
        for item in db[str(uid)]:
            if isinstance(item, dict) and item.get("oid") == oid:
                item["status"] = new_status
        save_db(HISTORY_FILE, db)

def get_server_usage(server_id):
    data = load_db(USAGE_FILE)
    return data.get(server_id, 0)

def add_server_usage(server_id, gb):
    data = load_db(USAGE_FILE)
    data[server_id] = data.get(server_id, 0) + gb
    save_db(USAGE_FILE, data)

# --- Bot On/Off Status ---
def set_bot_status(status):
    db = load_db(SETTINGS_FILE)
    db["bot_status"] = status
    save_db(SETTINGS_FILE, db)

def get_bot_status():
    return load_db(SETTINGS_FILE).get("bot_status", "on")

# --- Price Management ---
DEFAULT_PRICES = {
    "capcut":           6000,
    "alight":           1000,
    "chatgpt_go":      16500,
    "chatgpt_renew":   35000,
    "chatgpt_biz":     25000,
    "spotify_2":        9000,
    "spotify_3":        9000,
    "gemini_pro":       8000,
    "gemini_veo":      16000,
    "zoom":             2000,
    "grok_30":         14500,
    "youtube":          8000,
    "expressvpn":       1500,
    "expressvpn_year": 10000,
    "canva":            4000,
    "picsart":          7000,
    "manus":           10000,
}

PROD_LABEL = {
    "capcut":          "CapCut (Team 35D)",
    "alight":          "Alight Motion (1Y)",
    "chatgpt_go":      "ChatGPT Go (3M)",
    "chatgpt_renew":   "ChatGPT Plus Renew (1M)",
    "chatgpt_biz":     "ChatGPT Business (1M)",
    "spotify_2":       "Spotify (2M)",
    "spotify_3":       "Spotify (3M)",
    "gemini_pro":      "Gemini Pro (1Y)",
    "gemini_veo":      "Veo3 Ultra (25K Cr)",
    "zoom":            "Zoom (28D)",
    "grok_30":         "Grok Super (30D)",
    "youtube":         "YouTube Premium (1M)",
    "expressvpn":      "ExpressVPN (1M)",
    "expressvpn_year": "ExpressVPN (1Y)",
    "canva":           "Canva Edu (Lifetime)",
    "picsart":         "Picsart (1M)",
    "manus":           "Manus (7D 8000Cr)",
}

def get_price(prod):
    db = load_db(SETTINGS_FILE)
    return db.get("prices", {}).get(prod, DEFAULT_PRICES.get(prod, 0))

def set_price(prod, amount):
    db = load_db(SETTINGS_FILE)
    if "prices" not in db: db["prices"] = {}
    db["prices"][prod] = amount
    save_db(SETTINGS_FILE, db)

# --- Emoji IDs ---
def tg_emoji(emoji_id, fallback):
    return f'<tg-emoji emoji-id="{emoji_id}">{fallback}</tg-emoji>'

# Premium Emojis
E_CHATGPT_ID = "6242255100924924923"
E_ALIGHT_ID = "6239810925231084514"
E_BACK_ID = "6084482488078437565"
E_GEMINI_ID = "5796314805564346672"
E_ZOOM_ID = "6239869452750428117"
E_KPAY_ID = "6201684659458280710"
E_WAVE_ID = "6143387285938245920"
E_SPOTIFY_ID = "5352614520332240585"
E_GROK_ID = "5454065032298009119"
E_YOUTUBE_ID = "5934029049260150525"
E_STOCK_ADD_ID = "5370604433233177619"
E_HIDE_ID = "5872988737826197458" 
E_PLUS_ID = "5274008024585871702"
E_LINK_ID = "5271604874419647061"
E_BULB_ID = "5422439311196834318"
E_OUTLINE_ID = "5866384714507491897"
E_HIDDIFY_ID = "5940644462832127906"
E_MYINFO_ID = "5258011929993026890"
E_VERIFIED_ID = "5206607081334906820"
E_CONTACT_ID = "5458603043203327669"
E_CAPCUT_ID = "5364339557712020484"
E_DAYS_ID = "5382194935057372936"
E_SUMMARY_ID = "4960766907113276588"
E_QTY_ID = "5823347218056221496"
E_STORE_ID = "5229064374403998351" 
E_ORDER_ID = "5841276284155467413" 
E_HELP_ID = "5461117441612462242"   
E_MENU_ID = "5427168083074628963"   
E_QUESTION_ID = "5436113877181941026"
E_DOWN_ID = "5406745015365943482"
E_EMAIL_PREM_ID = "5253742260054409879"
E_PASS_PREM_ID = "5307843983102204243"
E_ACCESS_ID = "5296369303661067030"
E_WELCOME_ID = "5461151367559141950"
E_TOTAL_ID = "5409048419211682843"
E_EXPRESSVPN_ID = "5796153709931009517"
E_EXPRESSVPN_PLAN_ID = "5231200819986047254"
E_CANVA_ID = "6073593706600994956"
E_CANVA_PLAN_ID = "5452069934089641166"
E_PICSART_ID = "5796409337794532823"
E_PICSART_PLAN_ID = "5452069934089641166"
E_MANUS_ID = "6052855577271346213"
E_MANUS_PLAN_ID = "5452069934089641166"

# Deposit Emojis
E_DEPOSIT_ID = "5409048419211682843"
E_CHOOSE_PAY_ID = "5375338737028841420"
E_KPAY_DEP_ID = "6201684659458280710"
E_WAVE_DEP_ID = "6201616575636704005"
E_BACK_DEP_ID = "5406745015365943482"
E_APPROVED_DEP_ID = "5206607081334906820"
E_REJECTED_DEP_ID = "5210952531676504517"
E_SUCCESS_DEP_ID = "5341498088408234504"
E_USERID_DEP_ID = "5416081784641168838"

# Tags
E_TIP = tg_emoji("5841359499146825803", "⌨️")
E_STORE = tg_emoji(E_STORE_ID, "🛍️")
E_OUTLINE = tg_emoji(E_OUTLINE_ID, "📱")
E_HIDDIFY = tg_emoji(E_HIDDIFY_ID, "🔑")
E_CAPCUT = tg_emoji(E_CAPCUT_ID, "✂️")
E_ALIGHT = tg_emoji(E_ALIGHT_ID, "🌀")
E_CHATGPT = tg_emoji(E_CHATGPT_ID, "🤖")
E_SPOTIFY = tg_emoji(E_SPOTIFY_ID, "🎵")
E_GEMINI = tg_emoji(E_GEMINI_ID, "✨")
E_ZOOM = tg_emoji(E_ZOOM_ID, "📹")
E_GROK = tg_emoji(E_GROK_ID, "👁")
E_YOUTUBE = tg_emoji(E_YOUTUBE_ID, "▶️")
E_ORDER = tg_emoji(E_ORDER_ID, "🆔") 
E_PRICE = tg_emoji("5197434882321567830", "💲")
E_LINK = tg_emoji(E_LINK_ID, "🔗")
E_BULB = tg_emoji(E_BULB_ID, "💡")
E_PLUS = tg_emoji(E_PLUS_ID, "➕")
E_WAVE = tg_emoji(E_WAVE_ID, "🌊")
E_KPAY = tg_emoji(E_KPAY_ID, "🔵")
E_MYINFO = tg_emoji(E_MYINFO_ID, "👤") 
E_VERIFIED = tg_emoji(E_VERIFIED_ID, "✅")
E_DAYS = tg_emoji(E_DAYS_ID, "⏳")
E_SUMMARY = tg_emoji(E_SUMMARY_ID, "📦") 
E_QTY = tg_emoji(E_QTY_ID, "📦")
E_QUESTION = tg_emoji(E_QUESTION_ID, "❓")
E_DOWN = tg_emoji(E_DOWN_ID, "⬇️")
E_EMAIL_PREM = tg_emoji(E_EMAIL_PREM_ID, "📧")
E_PASS_PREM = tg_emoji(E_PASS_PREM_ID, "🔑")
E_ACCESS = tg_emoji(E_ACCESS_ID, "🔒")
E_WELCOME = tg_emoji(E_WELCOME_ID, "🎉")
E_TOTAL = tg_emoji(E_TOTAL_ID, "💰") 
E_EXPRESSVPN = tg_emoji(E_EXPRESSVPN_ID, "🛡️")
E_CANVA = tg_emoji(E_CANVA_ID, "🎨")
E_PICSART = tg_emoji(E_PICSART_ID, "🖼️")
E_MANUS = tg_emoji(E_MANUS_ID, "🤖")

PROD_INFO = {
    "capcut": (E_CAPCUT, "CapCut", "Team 35 Days"),
    "alight": (E_ALIGHT, "Alight Motion", "Private - 1 Year"),
    "gemini_pro": (E_GEMINI, "Gemini Pro", "1 Year"),
    "gemini_veo": (E_GEMINI, "Veo3 Ultra", "25K Credit"),
    "zoom": (E_ZOOM, "Zoom Premium", "100p | 28 Days"),
    "grok_7": (E_GROK, "Grok", "Super 7 Days"),
    "grok_30": (E_GROK, "Grok", "Super 30 Days"),
    "youtube": (E_YOUTUBE, "YouTube Premium", "Individual 1 Month"),
    "chatgpt_plus": (E_CHATGPT, "ChatGPT Plus", "1 Month"),
    "chatgpt_renew": (E_CHATGPT, "ChatGPT Plus Renew", "1 Month"),
    "chatgpt_biz": (E_CHATGPT, "ChatGPT Business", "1 Month"),
    "spotify_2": (E_SPOTIFY, "Spotify", "2 Months Individual"),
    "spotify_3": (E_SPOTIFY, "Spotify", "3 Months Individual"),
    "expressvpn": (E_EXPRESSVPN, "Express VPN", "1 Months"),
    "canva": (E_CANVA, "Canva Edu", "Lifetime"),
    "picsart": (E_PICSART, "Picsart", "1 Months"),
    "manus": (E_MANUS, "Manus", "7 Days - 8000 Credit")
}

# --- Beautiful Account Formatting ---
def format_acc_details(raw_data):
    raw = str(raw_data).strip()
    email = ""
    pwd = ""
    
    if ":" in raw:
        parts = raw.split(":", 1)
        email, pwd = parts[0].strip(), parts[1].strip()
    elif "\n" in raw:
        parts = raw.split("\n", 1)
        email, pwd = parts[0].strip(), parts[1].strip()
    else:
        return f"<code>{raw}</code>"
        
    formatted = f"{E_EMAIL_PREM} <b>Email:</b>\n<code>{email}</code>\n\n"
    formatted += f"{E_PASS_PREM} <b>Password:</b>\n<code>{pwd}</code>"
    return formatted

# --- Raw API Requests ---
def send_styled(chat_id, text, kb_json, mid=None):
    payload = {
        "chat_id": chat_id, "text": text, "parse_mode": "HTML", 
        "reply_markup": kb_json, "link_preview_options": {"is_disabled": True}
    }
    if mid:
        payload["message_id"] = mid
        res = requests.post(f"https://api.telegram.org/bot{API_TOKEN}/editMessageText", json=payload)
        if not res.json().get('ok'):
            requests.post(f"https://api.telegram.org/bot{API_TOKEN}/deleteMessage", json={"chat_id": chat_id, "message_id": mid})
            del payload["message_id"]
            return requests.post(f"https://api.telegram.org/bot{API_TOKEN}/sendMessage", json=payload)
        return res
    else:
        return requests.post(f"https://api.telegram.org/bot{API_TOKEN}/sendMessage", json=payload)

def send_photo_with_raw_keyboard(chat_id, photo_url, caption, reply_markup=None):
    payload = {"chat_id": chat_id, "photo": photo_url, "caption": caption, "parse_mode": "HTML"}
    if reply_markup:
        payload["reply_markup"] = json.dumps(reply_markup)
    res = requests.post(f"https://api.telegram.org/bot{API_TOKEN}/sendPhoto", data=payload)
    if not res.json().get('ok'):
        payload_text = {"chat_id": chat_id, "text": caption, "parse_mode": "HTML"}
        if reply_markup:
            payload_text["reply_markup"] = json.dumps(reply_markup)
        requests.post(f"https://api.telegram.org/bot{API_TOKEN}/sendMessage", data=payload_text)

# --- Keyboards ---
def get_main_menu(uid):
    rows = []
    
    all_prods = [
        ("CapCut", "capcut", "5364339557712020484"), ("Alight Motion", "alight", E_ALIGHT_ID),
        ("ChatGPT", "chatgpt", E_CHATGPT_ID), ("Spotify", "spotify", E_SPOTIFY_ID),
        ("Grok", "grok", E_GROK_ID), ("Gemini", "gemini", E_GEMINI_ID),
        ("YouTube", "youtube", E_YOUTUBE_ID), ("Zoom", "zoom", E_ZOOM_ID),
        ("Express VPN", "expressvpn", E_EXPRESSVPN_ID),
        ("Canva Edu", "canva", E_CANVA_ID),
        ("Picsart", "picsart", E_PICSART_ID),
        ("Manus 7D", "manus", E_MANUS_ID)
    ]
    
    visible_prods = [p for p in all_prods if not is_hidden(p[1])]
    db_stock = load_db(STOCK_FILE)
    for i in range(0, len(visible_prods), 2):
        row = []
        for p in visible_prods[i:i+2]:
            prod_key = p[1]
            if prod_key == "expressvpn":
                cnt_1m = len(db_stock.get("expressvpn", []))
                cnt_1y = len(db_stock.get("expressvpn_year", []))
                total = cnt_1m + cnt_1y
                if total > 0:
                    btn_text = f"{p[0]} [1M:{cnt_1m} | 1Y:{cnt_1y}]"
                    btn_style = "success"
                else:
                    btn_text = f"{p[0]} [❌]"
                    btn_style = "danger"
            elif prod_key == "spotify":
                cnt_2m = len(db_stock.get("spotify_2", []))
                cnt_3m = len(db_stock.get("spotify_3", []))
                total = cnt_2m + cnt_3m
                if total > 0:
                    btn_text = f"{p[0]} [2M:{cnt_2m} | 3M:{cnt_3m}]"
                    btn_style = "success"
                else:
                    btn_text = f"{p[0]} [❌]"
                    btn_style = "danger"
            else:
                if prod_key == "gemini":
                    cnt_pro = len(db_stock.get("gemini_pro", []))
                    cnt_veo = len(db_stock.get("gemini_veo", []))
                    total = cnt_pro + cnt_veo
                    if total > 0:
                        btn_text = f"{p[0]} [Pro:{cnt_pro} | Veo:{cnt_veo}]"
                        btn_style = "success"
                    else:
                        btn_text = f"{p[0]} [❌]"
                        btn_style = "danger"
                else:
                    stock_count = len(db_stock.get(prod_key, []))
                    if stock_count > 0:
                        btn_text = f"{p[0]} [{stock_count}]"
                        btn_style = "success"
                    else:
                        btn_text = f"{p[0]} [❌]"
                        btn_style = "danger"
            btn = {"text": btn_text, "callback_data": f"prod_{prod_key}", "icon_custom_emoji_id": p[2]}
            if btn_style:
                btn["style"] = btn_style
            row.append(btn)
        rows.append(row)
        
    if uid == ADMIN_ID:
        rows.append([
            {"text": "Add Stock", "callback_data": "admin_stock_btn", "icon_custom_emoji_id": E_STOCK_ADD_ID, "style": "primary"},
            {"text": "Visibility", "callback_data": "admin_vis_btn", "icon_custom_emoji_id": E_HIDE_ID}
        ])
    # Deposit button for all users
    rows.append([{"text": "Deposit", "callback_data": "deposit_start", "icon_custom_emoji_id": E_DEPOSIT_ID, "style": "success"}])
    rows.append([{"text": "Balance", "callback_data": "check_balance", "icon_custom_emoji_id": "5402186569006210455", "style": "danger"}])
    rows.append([{"text": "🔄 Refresh", "callback_data": "refresh_menu", "style": "success"}])
    return {"inline_keyboard": rows}

def contact_admin_kb(back_data="back_home"):
    return {"inline_keyboard": [
        [{"text": "Contact Admin", "url": "https://t.me/minkhant8792", "icon_custom_emoji_id": "5458603043203327669"}],
        [{"text": "Back", "callback_data": back_data, "icon_custom_emoji_id": E_BACK_ID, "style": "danger"}]
    ]}

# --- VPN API Logic ---


OUTLINE_APIS = {
    ""
}

def generate_outline_keys(server, gb, qty):
    api_url = OUTLINE_APIS.get(server)
    if not api_url: return []
    links = []
    bytes_limit = int(gb) * 1024 * 1024 * 1024
    try:
        for _ in range(qty):
            res = requests.post(f"{api_url}/access-keys", verify=False, timeout=10)
            if res.status_code == 201:
                data = res.json()
                key_id = data.get("id")
                requests.put(f"{api_url}/access-keys/{key_id}/data-limit", json={"limit": {"bytes": bytes_limit}}, verify=False, timeout=10)
                requests.put(f"{api_url}/access-keys/{key_id}/name", json={"name": f"FX-{gb}GB-{uuid.uuid4().hex[:8]}"}, verify=False, timeout=10)
                links.append(data.get("accessUrl"))
            time.sleep(0.5)
        return links
    except Exception as e:
        print(f"Outline API Error: {e}")
        return []

def generate_3xui_keys(days, gb, user_id, qty):
    session = requests.Session()
    try:
        login_res = session.post(f"{XUI_URL}/login", data={"username": XUI_USERNAME, "password": XUI_PASSWORD}, verify=False, timeout=10)
        if not login_res.json().get('success'): return []
        sub_links = []
        add_client_url = f"{XUI_URL}/panel/api/inbounds/addClient"
        total_bytes = int(gb) * 1024 * 1024 * 1024
        expiry_time = int((time.time() + (days * 86400)) * 1000)
        for _ in range(qty):
            client_uuid = str(uuid.uuid4())
            sub_id = ''.join(random.choices(string.ascii_lowercase + string.digits, k=16))
            payload = {"id": INBOUND_ID, "settings": json.dumps({"clients": [{"id": client_uuid, "flow": "xtls-rprx-vision", "email": f"FX-{user_id}-{uuid.uuid4().hex[:8]}", "totalGB": total_bytes, "expiryTime": expiry_time, "enable": True, "tgId": "", "subId": sub_id}]})}
            res = session.post(add_client_url, json=payload, headers={"Accept": "application/json", "Content-Type": "application/json"}, verify=False, timeout=15)
            if res.json().get('success'): sub_links.append(f"{SUB_URL_BASE}{sub_id}")
            time.sleep(0.5)
        return sub_links
    except: return []

# --- Handlers ---

@bot.message_handler(commands=['clearstock'])
def clear_stock_cmd(m):
    if m.from_user.id == ADMIN_ID:
        save_db(STOCK_FILE, {})
        bot.reply_to(m, "✅ <b>All stock has been successfully cleared.</b>\nYou can now add new accounts without them mixing up!", parse_mode="HTML")

# --- Bot On/Off Commands (Admin Only) ---
E_BOT_STATUS_ID = "5420323339723881652"

@bot.message_handler(commands=['off'])
def bot_off_cmd(m):
    if m.from_user.id != ADMIN_ID:
        return
    set_bot_status("off")
    users_db = load_db(USERS_FILE)
    icon = tg_emoji(E_BOT_STATUS_ID, "🔴")
    msg = f"{icon} <b>BOT STOP</b>"
    success = 0
    for uid_str, user_data in users_db.items():
        if not user_data.get("is_authorized", False):
            continue
        try:
            bot.send_message(int(uid_str), msg, parse_mode="HTML")
            success += 1
            time.sleep(0.05)
        except:
            pass
    bot.reply_to(m, f"✅ Bot OFF လုပ်ပြီးပါပြီ။\nUser <b>{success}</b> ယောက်ဆီ BOT STOP စာပို့ပြီးပါပြီ။", parse_mode="HTML")

@bot.message_handler(commands=['on'])
def bot_on_cmd(m):
    if m.from_user.id != ADMIN_ID:
        return
    set_bot_status("on")
    users_db = load_db(USERS_FILE)
    icon = tg_emoji(E_BOT_STATUS_ID, "🟢")
    msg = f"{icon} <b>BOT OPEN</b>"
    success = 0
    for uid_str, user_data in users_db.items():
        if not user_data.get("is_authorized", False):
            continue
        try:
            bot.send_message(int(uid_str), msg, parse_mode="HTML")
            success += 1
            time.sleep(0.05)
        except:
            pass
    bot.reply_to(m, f"✅ Bot ON လုပ်ပြီးပါပြီ။\nUser <b>{success}</b> ယောက်ဆီ BOT OPEN စာပို့ပြီးပါပြီ။", parse_mode="HTML")

# --- Alert / Broadcast to All Users (Admin Only) ---
_pending_alert = {}

@bot.message_handler(commands=['alert'])
def alert_cmd(m):
    if m.from_user.id != ADMIN_ID:
        return

    raw = m.text.strip()
    if '\n' in raw:
        alert_text = raw.split('\n', 1)[1].strip()
    elif len(raw.split(' ', 1)) > 1:
        alert_text = raw.split(' ', 1)[1].strip()
    else:
        alert_text = ""

    if alert_text:
        _pending_alert[ADMIN_ID] = alert_text
        _show_alert_preview(m.chat.id, alert_text)
    else:
        sent = bot.send_message(
            m.chat.id,
            f"{tg_emoji('5458603043203327669', '🔔')} <b>Alert message ရိုက်ထည့်ပါ:</b>\n\n"
            f"<i>Emoji, HTML tags (&lt;b&gt;, &lt;i&gt;) သုံးနိုင်သည်</i>",
            parse_mode="HTML"
        )
        bot.register_next_step_handler(sent, _process_alert_input)

def _show_alert_preview(chat_id, alert_text):
    preview = (
        f"{tg_emoji('5373141891321699086', '🔥')} <b>Preview — User အားလုံးဆီ ဤအတိုင်း ပို့မည်:</b>\n"
        f"━━━━━━━━━━━━━━━━━━\n\n"
        f"{tg_emoji('5458603043203327669', '🔔')} <b>ALERT</b>\n\n"
        f"{alert_text}\n\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"Confirm လုပ်မည်လား?"
    )
    kb = {"inline_keyboard": [
        [
            {"text": "✅ Send to All", "callback_data": "alert_confirm", "icon_custom_emoji_id": E_VERIFIED_ID, "style": "success"},
            {"text": "❌ Cancel",      "callback_data": "alert_cancel",  "icon_custom_emoji_id": E_BACK_ID,     "style": "danger"}
        ]
    ]}
    send_styled(chat_id, preview, kb)

def _process_alert_input(m):
    if m.from_user.id != ADMIN_ID:
        return
    if not m.text or not m.text.strip():
        bot.send_message(m.chat.id, "⚠️ Content ပါမနေပါ။ /alert ကို ပြန်သုံးပါ။")
        return
    _pending_alert[ADMIN_ID] = m.text.strip()
    _show_alert_preview(m.chat.id, m.text.strip())

def _do_alert_broadcast(admin_chat_id, alert_text):
    users_db = load_db(USERS_FILE)
    # /start နှိပ်ဖူးသူ (DB ထဲ ရှိသူ) အားလုံးဆီ ပို့မည်
    all_users = list(users_db.keys())
    full_msg = (
        f"{tg_emoji('5458603043203327669', '🔔')} <b>ALERT</b>\n\n"
        f"{alert_text}"
    )
    success = 0
    failed = 0
    for uid_str in all_users:
        try:
            bot.send_message(int(uid_str), full_msg, parse_mode="HTML")
            success += 1
            time.sleep(0.05)
        except:
            failed += 1

    result = (
        f"{tg_emoji(E_VERIFIED_ID, '✅')} <b>Alert Sent!</b>\n\n"
        f"✅ Success: <b>{success}</b> users\n"
        f"❌ Failed: <b>{failed}</b> users\n"
        f"📊 Total: <b>{len(all_users)}</b> users"
    )
    bot.send_message(admin_chat_id, result, parse_mode="HTML")

# --- Access Generation for Admin ---
@bot.message_handler(commands=['genkey'])
def genkey_cmd(m):
    if m.from_user.id != ADMIN_ID: return
    try:
        qty = int(m.text.split()[1])
    except:
        qty = 1
        
    db = load_db(KEYS_FILE)
    if "keys" not in db: db["keys"] = []
    
    new_keys = []
    for _ in range(qty):
        k = f"FX-{uuid.uuid4().hex[:6].upper()}"
        db["keys"].append(k)
        new_keys.append(k)
        
    save_db(KEYS_FILE, db)
    keys_str = "\n".join([f"<code>{k}</code>" for k in new_keys])
    bot.reply_to(m, f"✅ <b>Generated {qty} Keys:</b>\n\n{keys_str}", parse_mode="HTML")

# --- Channel Join Check ---
REQUIRED_CHANNEL = "@nikodigital"
REQUIRED_CHANNEL_ID = -1003809112983  # placeholder; bot must be admin in channel for getChatMember

def is_member_of_channel(uid):
    """Check if user is a member of the required channel."""
    try:
        res = requests.get(
            f"https://api.telegram.org/bot{API_TOKEN}/getChatMember",
            params={"chat_id": REQUIRED_CHANNEL, "user_id": uid},
            timeout=10
        )
        data = res.json()
        print(f"[DEBUG getChatMember] uid={uid} response={data}")
        if data.get("ok"):
            status = data["result"].get("status", "")
            return status in ("member", "administrator", "creator")
        return False
    except Exception as e:
        print(f"[DEBUG getChatMember] Exception: {e}")
        return False

def send_join_prompt(chat_id, mid=None):
    """Send channel join + verify message."""
    text = (
        f'{tg_emoji("5310170944843579391", "👑")} <b>Bot တွင်ရှိသော Premium Subscription များကို လေ့လာနိုင်ရန် အောက်တွင်ရှိသော\n'
        f'Channel ကိုဦးစွာ Join ပါ\n'
        f'Join ပြီးပါက\n'
        f'Verify ကိုနှိပ်ပါ</b>'
    )
    kb = {"inline_keyboard": [
        [
            {
                "text": "Channel Join",
                "url": "https://t.me/nikodigital",
                "icon_custom_emoji_id": "6073633168760510712",
                "style": "success"
            },
            {
                "text": "Verify",
                "callback_data": "verify_channel",
                "icon_custom_emoji_id": "5206607081334906820",
                "style": "success"
            }
        ]
    ]}
    send_styled(chat_id, text, kb, mid)

@bot.message_handler(commands=['start'])
def start_cmd(m):
    uid = m.from_user.id
    add_user(uid, m.from_user.first_name)

    # Admin bypasses channel check
    if uid != ADMIN_ID and not is_member_of_channel(uid):
        send_join_prompt(m.chat.id)
        return

    # Authorize user
    users_db = load_db(USERS_FILE)
    if str(uid) not in users_db:
        users_db[str(uid)] = {"name": m.from_user.first_name, "joined": datetime.now(pytz.timezone('Asia/Yangon')).strftime("%Y-%m-%d %H:%M"), "is_authorized": True}
    else:
        users_db[str(uid)]["is_authorized"] = True
    save_db(USERS_FILE, users_db)
    
    img_url = ""
    
    tz = pytz.timezone('Asia/Yangon')
    now = datetime.now(tz).strftime("%A, %B %d")
    
    reply_markup = {
        "keyboard": [
            [{"text": "Discover Products", "icon_custom_emoji_id": "5229064374403998351"}],
            [
                {"text": "Contact Admin", "icon_custom_emoji_id": "5458603043203327669"}, 
                {"text": "My Info", "icon_custom_emoji_id": "5258011929993026890"}
            ],
            [{"text": "Order History", "icon_custom_emoji_id": "5841276284155467413"}],
            [{"text": "Help", "icon_custom_emoji_id": "5461117441612462242"}],
            [{"text": "Main Menu", "icon_custom_emoji_id": "5427168083074628963"}]
        ],
        "resize_keyboard": True
    }
    
    caption = f"{m.from_user.first_name} — Hope your day is going smoothly\nTime: <i>{now}</i>.\n\n{E_TIP} <b>Tip:</b> Use the menu below your message box."
    send_photo_with_raw_keyboard(m.chat.id, img_url, caption, reply_markup)
    send_styled(m.chat.id, f"{E_STORE} <b>Discover our products:</b>", get_main_menu(uid))

@bot.message_handler(func=lambda m: m.text and any(btn in m.text for btn in ["Discover", "Contact", "My Info", "History", "Help", "Main Menu"]))
def text_reply(m):
    uid = m.from_user.id
    if uid != ADMIN_ID and get_bot_status() == "off":
        return
    if uid != ADMIN_ID and not is_member_of_channel(uid):
        send_join_prompt(m.chat.id)
        return

    text = m.text
    if "Discover" in text or "Main Menu" in text:
        msg = f"{E_WELCOME} <b>Welcome to Niko Digital Store Bot!</b>\n\n"
        msg += f"{E_CAPCUT} <b>CapCut</b> – Team 1 month plan.\n"
        msg += f"{E_ALIGHT} <b>Alight Motion</b> – Private 1 year (email + inbox link).\n"
        msg += f"{E_CHATGPT} <b>ChatGPT</b> – 1 month account upgrade.\n"
        msg += f"{E_GROK} <b>Grok</b> – Super 30 days plan.\n"
        msg += f"{E_YOUTUBE} <b>YouTube</b> – Premium Individual 1 month.\n"
        msg += f"{E_ZOOM} <b>Zoom</b> – 100 participants | 28 days.\n"
        msg += f"{E_EXPRESSVPN} <b>Express VPN</b> – 1 Month plan.\n"
        msg += f"{E_CANVA} <b>Canva Edu</b> – Lifetime plan.\n"
        msg += f"{E_PICSART} <b>Picsart</b> – 1 Month plan.\n"
        msg += f"{E_MANUS} <b>Manus 7D</b> – 8000 Credit plan.\n\n"
        msg += f"Choose an option below {E_DOWN}"
        send_styled(m.chat.id, msg, get_main_menu(uid))
        
    elif "Contact" in text:
        msg = "<b>Contact Admin</b>\nNeed help? Reach out anytime:\n@minkhant8792"
        send_styled(m.chat.id, msg, contact_admin_kb())
        
    elif "My Info" in text:
        db = load_db(USERS_FILE)
        joined = db.get(str(uid), {}).get("joined", "Unknown")
        history = load_db(HISTORY_FILE).get(str(uid), [])
        recent_lines = []
        for item in history:
            if isinstance(item, dict) and item.get("status") == "confirmed":
                recent_lines.append(f"• {item.get('desc', 'Unknown Item')} - confirmed")
            elif isinstance(item, str) and "confirmed" in item.lower():
                recent_lines.append(item)
                
        history_text = "\n".join(recent_lines[-10:]) if recent_lines else "No recent orders."
        balance = get_wallet_balance(uid)
        msg = f"{E_MYINFO} <b>My Info</b>\n\n<b>Name:</b> {m.from_user.first_name}\n<b>ID:</b> <code>{uid}</code>\n<b>Joined at:</b> {joined}\n💰 <b>Balance:</b> {balance:,} MMK\n\n<b>Recent Orders:</b>\n{history_text}"
        send_styled(m.chat.id, msg, contact_admin_kb())
        
    elif "History" in text:
        history = load_db(HISTORY_FILE).get(str(uid), [])
        history_lines = []
        for item in reversed(history): 
            if isinstance(item, dict):
                history_lines.append(f"• #{item.get('oid', 'N/A')} {item.get('desc', 'Unknown')} – {item.get('status', 'unknown')} – {item.get('date', '')}")
            else:
                history_lines.append(str(item))
                
        history_text = "\n".join(history_lines[:15]) if history_lines else "No orders found yet."
        msg = f"{E_ORDER} <b>Order History</b>\n\n{history_text}"
        send_styled(m.chat.id, msg, contact_admin_kb())
        
    elif "Help" in text:
        msg = f"{E_QUESTION} <b>Help</b>\n\n"
        msg += f"{E_CAPCUT} <b>CapCut</b> – Team plan (pay → screenshot)\n"
        msg += f"{E_ALIGHT} <b>Alight Motion</b> – Private 1 year (pay → screenshot)\n"
        msg += f"{E_CHATGPT} <b>ChatGPT</b> – 1 month account upgrade\n"
        msg += f"{E_GROK} <b>Grok</b> – Super 30 days (pay → screenshot)\n"
        msg += f"{E_YOUTUBE} <b>YouTube</b> – Premium Individual 1 month (pay → screenshot)\n"
        msg += f"{E_ZOOM} <b>Zoom</b> – 100p | 28 days (pay → screenshot)\n"
        msg += f"{E_EXPRESSVPN} <b>Express VPN</b> – 1 Month (pay → screenshot)\n"
        msg += f"{E_CANVA} <b>Canva Edu</b> – Lifetime (pay → screenshot)\n"
        msg += f"{E_PICSART} <b>Picsart</b> – 1 Month (pay → screenshot)\n"
        msg += f"{E_MANUS} <b>Manus 7D</b> – 8000 Credit (pay → screenshot)\n\n"
        msg += "Choose a product → Select plan → Pay → Send payment screenshot.\n\n"
        msg += "<b>Payment:</b> Transfer to the Wave Pay or KPay account shown. Then send a screenshot of the payment confirmation. Your order is verified automatically.\n\n"
        msg += "<b>Support:</b> Contact @minkhant8792 if you have questions."
        send_styled(m.chat.id, msg, contact_admin_kb())

@bot.callback_query_handler(func=lambda call: True)
def query_handler(call):
    try: bot.answer_callback_query(call.id)
    except: pass
    
    uid, cid, mid = call.from_user.id, call.message.chat.id, call.message.message_id
    data = call.data

    if uid != ADMIN_ID and get_bot_status() == "off": return

    # Skip channel check for verify callback and admin/payment callbacks
    channel_exempt = (
        data == "verify_channel"
        or data.startswith("dep_approve_")
        or data.startswith("dep_reject_")
        or data.startswith("approve_")
        or data.startswith("reject_")
        or data in ("alert_confirm", "alert_cancel")
    )
    if uid != ADMIN_ID and not channel_exempt and not is_member_of_channel(uid):
        send_join_prompt(cid, mid)
        return

    if data.startswith("prod_"):
        stock_map = {
            "prod_capcut": ["capcut"],
            "prod_alight": ["alight"],
            "prod_youtube": ["youtube"],
            "prod_zoom": ["zoom"],
            "prod_chatgpt": ["chatgpt_plus", "chatgpt_renew", "chatgpt_biz"],
            "prod_spotify": ["spotify_2", "spotify_3"],
            "prod_grok": ["grok_30", "grok_30"],
            "prod_gemini": ["gemini_pro", "gemini_veo"],
            "prod_expressvpn": ["expressvpn", "expressvpn_year"],
            "prod_canva": ["canva"],
            "prod_picsart": ["picsart"],
            "prod_manus": ["manus"]
        }
        if data in stock_map:
            keys = stock_map[data]
            db = load_db(STOCK_FILE)
            if all(len(db.get(k, [])) == 0 for k in keys):
                text = f"⚠️ <b>Out of Stock!</b>\nThis item is currently out of stock.\n\nPlease contact admin to purchase."
                send_styled(cid, text, contact_admin_kb("back_home"), mid)
                return

    if data == "back_home":
        send_styled(cid, f"{E_STORE} <b>Discover our products:</b>", get_main_menu(uid), mid)

    elif data == "verify_channel":
        if is_member_of_channel(uid):
            # Authorize and show main menu
            users_db = load_db(USERS_FILE)
            if str(uid) not in users_db:
                users_db[str(uid)] = {"name": call.from_user.first_name, "joined": datetime.now(pytz.timezone('Asia/Yangon')).strftime("%Y-%m-%d %H:%M"), "is_authorized": True}
            else:
                users_db[str(uid)]["is_authorized"] = True
            save_db(USERS_FILE, users_db)

            tz = pytz.timezone('Asia/Yangon')
            now = datetime.now(tz).strftime("%A, %B %d")
            reply_markup = {
                "keyboard": [
                    [{"text": "Discover Products", "icon_custom_emoji_id": "5229064374403998351"}],
                    [
                        {"text": "Contact Admin", "icon_custom_emoji_id": "5458603043203327669"},
                        {"text": "My Info", "icon_custom_emoji_id": "5258011929993026890"}
                    ],
                    [{"text": "Order History", "icon_custom_emoji_id": "5841276284155467413"}],
                    [{"text": "Help", "icon_custom_emoji_id": "5461117441612462242"}],
                    [{"text": "Main Menu", "icon_custom_emoji_id": "5427168083074628963"}]
                ],
                "resize_keyboard": True
            }
            caption = f"{call.from_user.first_name} — Hope your day is going smoothly\nTime: <i>{now}</i>.\n\n{E_TIP} <b>Tip:</b> Use the menu below your message box."
            send_photo_with_raw_keyboard(cid, "", caption, reply_markup)
            send_styled(cid, f"{E_STORE} <b>Discover our products:</b>", get_main_menu(uid), mid)
        else:
            send_join_prompt(cid, mid)
        return

    elif data == "refresh_menu":
        send_styled(cid, f"{E_STORE} <b>Discover our products:</b>", get_main_menu(uid), mid)

    elif data == "alert_confirm" and uid == ADMIN_ID:
        alert_text = _pending_alert.pop(ADMIN_ID, None)
        if not alert_text:
            send_styled(cid, "⚠️ No pending alert. /alert ကို ပြန်သုံးပါ။", {"inline_keyboard": []}, mid)
            return
        send_styled(cid, f"{tg_emoji('5373141891321699086', '🔥')} <b>Sending alert...</b> ခဏစောင့်ပါ။", {"inline_keyboard": []}, mid)
        _do_alert_broadcast(cid, alert_text)
        return

    elif data == "alert_cancel" and uid == ADMIN_ID:
        _pending_alert.pop(ADMIN_ID, None)
        send_styled(cid, "❌ <b>Alert cancelled.</b>", {"inline_keyboard": []}, mid)
        return

    elif data == "out_of_stock":
        text = f"⚠️ <b>Out of Stock!</b>\nThis item is currently out of stock.\n\nPlease contact admin to purchase."
        send_styled(cid, text, contact_admin_kb("back_home"), mid)

    elif data == "prod_capcut":
        p = get_price("capcut")
        kb = {"inline_keyboard": [[{"text": f"Team | 35 Days | {p:,} MMK", "callback_data": f"buy_acc_capcut_{p}"}], [{"text": "Back", "callback_data": "back_home", "icon_custom_emoji_id": E_BACK_ID, "style": "danger"}]]}
        send_styled(cid, f"{E_CAPCUT} <b>CapCut Premium:</b>", kb, mid)

    elif data == "prod_alight":
        p = get_price("alight")
        kb = {"inline_keyboard": [[{"text": f"Private - 1 Year | {p:,} MMK", "callback_data": f"buy_acc_alight_{p}"}], [{"text": "Back", "callback_data": "back_home", "icon_custom_emoji_id": E_BACK_ID, "style": "danger"}]]}
        send_styled(cid, f"{E_ALIGHT} <b>Alight Motion:</b>", kb, mid)

    elif data == "prod_chatgpt":
        p_go    = get_price("chatgpt_go")
        p_renew = get_price("chatgpt_renew")
        p_biz   = get_price("chatgpt_biz")
        kb = {"inline_keyboard": [
            [{"text": f"Go 3 Month | {p_go:,} MMK",             "callback_data": f"buy_acc_chatgpt_go_{p_go}"}],
            [{"text": f"Plus Renew 1 Month | {p_renew:,} MMK",  "callback_data": f"buy_acc_chatgpt_renew_{p_renew}"}],
            [{"text": f"BUSINESS 1 Month | {p_biz:,} MMK",      "callback_data": f"buy_acc_chatgpt_biz_{p_biz}"}],
            [{"text": "Back", "callback_data": "back_home", "icon_custom_emoji_id": E_BACK_ID, "style": "danger"}]
        ]}
        text = f"{E_CHATGPT} <b>Select a plan:</b>\n\n• <b>Go & Plus Renew:</b> Private, Full Warranty.\n• <b>Business:</b> Private, 1 Time Replacement."
        send_styled(cid, text, kb, mid)
        
    elif data == "prod_spotify":
        db = load_db(STOCK_FILE)
        stock_2m = db.get("spotify_2", [])
        stock_3m = db.get("spotify_3", [])
        cnt_2m = len(stock_2m)
        cnt_3m = len(stock_3m)
        p_2m = get_price("spotify_2")
        p_3m = get_price("spotify_3")

        if stock_2m or stock_3m:
            rows = []
            if stock_2m:
                rows.append([{"text": f"Spotify 2 Months [{cnt_2m}] / {p_2m:,} MMK", "callback_data": f"buy_acc_spotify_2_{p_2m}", "icon_custom_emoji_id": E_SPOTIFY_ID, "style": "success"}])
            else:
                rows.append([{"text": f"Spotify 2 Months [❌] / {p_2m:,} MMK", "callback_data": "out_of_stock", "icon_custom_emoji_id": E_SPOTIFY_ID, "style": "danger"}])
            if stock_3m:
                rows.append([{"text": f"Spotify 3 Months [{cnt_3m}] / {p_3m:,} MMK", "callback_data": f"buy_acc_spotify_3_{p_3m}", "icon_custom_emoji_id": E_SPOTIFY_ID, "style": "success"}])
            else:
                rows.append([{"text": f"Spotify 3 Months [❌] / {p_3m:,} MMK", "callback_data": "out_of_stock", "icon_custom_emoji_id": E_SPOTIFY_ID, "style": "danger"}])
            rows.append([{"text": "Back", "callback_data": "back_home", "icon_custom_emoji_id": E_BACK_ID, "style": "danger"}])
            kb = {"inline_keyboard": rows}
            send_styled(cid, f"{E_SPOTIFY} <b>Spotify:</b>", kb, mid)
        else:
            text = f"⚠️ <b>Out of Stock!</b>\nSpotify is currently out of stock.\n\nPlease contact admin to purchase."
            kb = {"inline_keyboard": [
                [{"text": "Contact Admin", "url": "https://t.me/minkhant8792", "icon_custom_emoji_id": "5458603043203327669"}],
                [{"text": "Back", "callback_data": "back_home", "icon_custom_emoji_id": E_BACK_ID, "style": "danger"}]
            ]}
            send_styled(cid, text, kb, mid)

    elif data == "prod_gemini":
        p_gpro = get_price("gemini_pro")
        p_veo  = get_price("gemini_veo")
        kb = {"inline_keyboard": [
            [{"text": f"Gemini Pro | 1 Year | {p_gpro:,} MMK",     "callback_data": f"buy_acc_gemini_pro_{p_gpro}"}],
            [{"text": f"Veo3 Ultra | 25K Credit | {p_veo:,} MMK",  "callback_data": f"buy_acc_gemini_veo_{p_veo}"}],
            [{"text": "Back", "callback_data": "back_home", "icon_custom_emoji_id": E_BACK_ID, "style": "danger"}]
        ]}
        send_styled(cid, f"{E_GEMINI} <b>Select Gemini Plan:</b>", kb, mid)

    elif data == "prod_zoom":
        p = get_price("zoom")
        kb = {"inline_keyboard": [[{"text": f"100p | 14 Days | {p:,} MMK", "callback_data": f"buy_acc_zoom_{p}"}], [{"text": "Back", "callback_data": "back_home", "icon_custom_emoji_id": E_BACK_ID, "style": "danger"}]]}
        send_styled(cid, f"{E_ZOOM} <b>Zoom Premium:</b>", kb, mid)

    elif data == "prod_grok":
        p = get_price("grok_30")
        kb = {"inline_keyboard": [[{"text": f"Super 30 Days | {p:,} MMK", "callback_data": f"buy_acc_grok_30_{p}"}], [{"text": "Back", "callback_data": "back_home", "icon_custom_emoji_id": E_BACK_ID, "style": "danger"}]]}
        send_styled(cid, f"{E_GROK} <b>Grok Select Plan:</b>", kb, mid)

    elif data == "prod_youtube":
        p = get_price("youtube")
        kb = {"inline_keyboard": [[{"text": f"Premium Individual 1 Month | {p:,} MMK", "callback_data": f"buy_acc_youtube_{p}"}], [{"text": "Back", "callback_data": "back_home", "icon_custom_emoji_id": E_BACK_ID, "style": "danger"}]]}
        send_styled(cid, f"{E_YOUTUBE} <b>YouTube Premium:</b>", kb, mid)

    elif data == "prod_expressvpn":
        stock_1m = get_stock("expressvpn")
        stock_1y = get_stock("expressvpn_year")
        cnt_1m = len(stock_1m)
        cnt_1y = len(stock_1y)
        p_1m = get_price("expressvpn")
        p_1y = get_price("expressvpn_year")
        if stock_1m or stock_1y:
            rows = []
            if stock_1m:
                rows.append([{"text": f"Express VPN - 1 Month [{cnt_1m}] / {p_1m:,} MMK", "callback_data": f"buy_acc_expressvpn_{p_1m}", "icon_custom_emoji_id": "5231200819986047254", "style": "success"}])
            else:
                rows.append([{"text": f"Express VPN - 1 Month [❌] / {p_1m:,} MMK", "callback_data": "out_of_stock", "icon_custom_emoji_id": "5231200819986047254", "style": "danger"}])
            if stock_1y:
                rows.append([{"text": f"Express VPN - 1 Year [{cnt_1y}] / {p_1y:,} MMK", "callback_data": f"buy_acc_expressvpn_year_{p_1y}", "icon_custom_emoji_id": "5231200819986047254", "style": "success"}])
            else:
                rows.append([{"text": f"Express VPN - 1 Year [❌] / {p_1y:,} MMK", "callback_data": "out_of_stock", "icon_custom_emoji_id": "5231200819986047254", "style": "danger"}])
            rows.append([{"text": "Back", "callback_data": "back_home", "icon_custom_emoji_id": E_BACK_ID, "style": "danger"}])
            kb = {"inline_keyboard": rows}
            send_styled(cid, f"{E_EXPRESSVPN} <b>Express VPN:</b>", kb, mid)
        else:
            text = f"⚠️ <b>Out of Stock!</b>\nExpress VPN is currently out of stock.\n\nPlease contact admin to purchase."
            kb = {"inline_keyboard": [
                [{"text": "Contact Admin", "url": "https://t.me/minkhant8792", "icon_custom_emoji_id": "5458603043203327669"}],
                [{"text": "Back", "callback_data": "back_home", "icon_custom_emoji_id": E_BACK_ID, "style": "danger"}]
            ]}
            send_styled(cid, text, kb, mid)

    elif data == "prod_canva":
        p = get_price("canva")
        stock = get_stock("canva")
        if stock:
            kb = {"inline_keyboard": [
                [{"text": f"Canva Edu Lifetime / {p:,} MMK", "callback_data": f"buy_acc_canva_{p}", "icon_custom_emoji_id": E_CANVA_PLAN_ID, "style": "success"}],
                [{"text": "Back", "callback_data": "back_home", "icon_custom_emoji_id": E_BACK_ID, "style": "danger"}]
            ]}
            send_styled(cid, f"{E_CANVA} <b>Canva Edu:</b>", kb, mid)
        else:
            text = f"⚠️ <b>Out of Stock!</b>\nCanva Edu is currently out of stock.\n\nPlease contact admin to purchase."
            kb = {"inline_keyboard": [
                [{"text": "Contact Admin", "url": "https://t.me/minkhant8792", "icon_custom_emoji_id": "5458603043203327669"}],
                [{"text": "Back", "callback_data": "back_home", "icon_custom_emoji_id": E_BACK_ID, "style": "danger"}]
            ]}
            send_styled(cid, text, kb, mid)

    elif data == "prod_picsart":
        p = get_price("picsart")
        stock = get_stock("picsart")
        if stock:
            kb = {"inline_keyboard": [
                [{"text": f"Picsart 1 Month / {p:,} MMK", "callback_data": f"buy_acc_picsart_{p}", "icon_custom_emoji_id": E_PICSART_PLAN_ID, "style": "success"}],
                [{"text": "Back", "callback_data": "back_home", "icon_custom_emoji_id": E_BACK_ID, "style": "danger"}]
            ]}
            send_styled(cid, f"{E_PICSART} <b>Picsart:</b>", kb, mid)
        else:
            text = f"⚠️ <b>Out of Stock!</b>\nPicsart is currently out of stock.\n\nPlease contact admin to purchase."
            kb = {"inline_keyboard": [
                [{"text": "Contact Admin", "url": "https://t.me/minkhant8792", "icon_custom_emoji_id": "5458603043203327669"}],
                [{"text": "Back", "callback_data": "back_home", "icon_custom_emoji_id": E_BACK_ID, "style": "danger"}]
            ]}
            send_styled(cid, text, kb, mid)

    elif data == "prod_manus":
        p = get_price("manus")
        stock = get_stock("manus")
        if stock:
            kb = {"inline_keyboard": [
                [{"text": f"Manus 7D 8000 Credit / {p:,} MMK", "callback_data": f"buy_acc_manus_{p}", "icon_custom_emoji_id": E_MANUS_PLAN_ID, "style": "success"}],
                [{"text": "Back", "callback_data": "back_home", "icon_custom_emoji_id": E_BACK_ID, "style": "danger"}]
            ]}
            send_styled(cid, f"{E_MANUS} <b>Manus 7D - 8000 Credit:</b>", kb, mid)
        else:
            text = f"⚠️ <b>Out of Stock!</b>\nManus is currently out of stock.\n\nPlease contact admin to purchase."
            kb = {"inline_keyboard": [
                [{"text": "Contact Admin", "url": "https://t.me/minkhant8792", "icon_custom_emoji_id": "5458603043203327669"}],
                [{"text": "Back", "callback_data": "back_home", "icon_custom_emoji_id": E_BACK_ID, "style": "danger"}]
            ]}
            send_styled(cid, text, kb, mid)

    elif data == "admin_stock_btn" and uid == ADMIN_ID:
        prods = [
            ("CapCut", "capcut", "5364339557712020484"), ("Alight Motion", "alight", E_ALIGHT_ID), 
            ("Gemini Pro", "gemini_pro", E_GEMINI_ID), ("Gemini Veo", "gemini_veo", E_GEMINI_ID), 
            ("Zoom", "zoom", E_ZOOM_ID), ("Grok 7D", "grok_7", E_GROK_ID), 
            ("Grok 30D", "grok_30", E_GROK_ID), ("YouTube", "youtube", E_YOUTUBE_ID),
            ("CGPT Go", "chatgpt_go", E_CHATGPT_ID), ("CGPT Renew", "chatgpt_renew", E_CHATGPT_ID),
            ("CGPT Biz", "chatgpt_biz", E_CHATGPT_ID), ("Spotify 2M", "spotify_2", E_SPOTIFY_ID),
            ("Spotify 3M", "spotify_3", E_SPOTIFY_ID), ("Express VPN 1M", "expressvpn", E_EXPRESSVPN_ID),
            ("Express VPN 1Y", "expressvpn_year", E_EXPRESSVPN_ID),
            ("Canva Edu", "canva", E_CANVA_ID), ("Picsart", "picsart", E_PICSART_ID),
            ("Manus 7D", "manus", E_MANUS_ID)
        ]
        kb = {"inline_keyboard": [[{"text": n, "callback_data": f"astk_{p}", "icon_custom_emoji_id": e}] for n, p, e in prods] + [[{"text": "Back", "callback_data": "back_home", "icon_custom_emoji_id": E_BACK_ID, "style": "danger"}]]}
        send_styled(cid, "<b>Admin: Select product to add stock:</b>", kb, mid)

    elif data == "admin_vis_btn" and uid == ADMIN_ID:
        prods = [
            ("CapCut", "capcut", "5364339557712020484"), ("Alight", "alight", E_ALIGHT_ID), 
            ("ChatGPT", "chatgpt", E_CHATGPT_ID), ("Spotify", "spotify", E_SPOTIFY_ID), 
            ("Grok", "grok", E_GROK_ID), ("Gemini", "gemini", E_GEMINI_ID), 
            ("YouTube", "youtube", E_YOUTUBE_ID), ("Zoom", "zoom", E_ZOOM_ID),
            ("Express VPN 1M", "expressvpn", E_EXPRESSVPN_ID),
            ("Express VPN 1Y", "expressvpn_year", E_EXPRESSVPN_ID),
            ("Canva Edu", "canva", E_CANVA_ID),
            ("Picsart", "picsart", E_PICSART_ID),
            ("Manus 7D", "manus", E_MANUS_ID)
        ]
        kb = {"inline_keyboard": []}
        for n, p, e in prods:
            status = "🔴 Hidden" if is_hidden(p) else "🟢 Visible"
            kb["inline_keyboard"].append([{"text": f"{n} [{status}]", "callback_data": f"tvis_{p}", "icon_custom_emoji_id": e}])
        kb["inline_keyboard"].append([{"text": "Back", "callback_data": "back_home", "icon_custom_emoji_id": E_BACK_ID, "style": "danger"}])
        send_styled(cid, f"{tg_emoji(E_HIDE_ID, '👁‍🗨')} <b>Manage Visibility:</b>\nClick to toggle Hide/Show", kb, mid)

    elif data.startswith("tvis_") and uid == ADMIN_ID:
        p = data.split("_")[1]
        toggle_visibility(p)
        query_handler(types.CallbackQuery(id=call.id, from_user=call.from_user, data="admin_vis_btn", chat_instance=call.chat_instance, message=call.message, json_string=""))

    elif data.startswith("astk_") and uid == ADMIN_ID:
        p = data.split("_", 1)[1]
        sent = bot.send_message(cid, f"✍️ Send account details for <b>{p.upper()}</b>\n(Email and Password will be auto-formatted beautifully):", parse_mode="HTML")
        bot.register_next_step_handler(sent, process_stock, p)

    elif data.startswith("srv_"):
        parts = data.split("_")
        prod_type = parts[1]
        server = parts[2]
        
        icon = E_OUTLINE if prod_type == "out" else E_HIDDIFY
        name = "Outline VPN" if prod_type == "out" else "Hiddify / V2Ray"
        flag = "🇸🇬" if server == "sg" else "🇺🇸"
        srv_name = "Singapore" if server == "sg" else "USA"
        
        text = f"{icon} <b>{name} - {flag} {srv_name}</b>\n\nSelect a plan:"
        kb = {"inline_keyboard": [
            [{"text": "50 GB | 4,500 MMK | 1 Month", "callback_data": f"plan_{prod_type}_{server}_50"}],
            [{"text": "100 GB | 7,000 MMK | 1 Month", "callback_data": f"plan_{prod_type}_{server}_100"}],
            [{"text": "150 GB | 8,000 MMK | 1 Month", "callback_data": f"plan_{prod_type}_{server}_150"}],
            [{"text": "200 GB | 10,000 MMK | 1 Month", "callback_data": f"plan_{prod_type}_{server}_200"}],
            [{"text": "Back", "callback_data": f"prod_{'out' if prod_type == 'out' else 'hid'}", "icon_custom_emoji_id": E_BACK_ID, "style": "danger"}]
        ]}
        send_styled(cid, text, kb, mid)

    elif data.startswith("plan_"):
        parts = data.split("_")
        prod_type = parts[1]
        server = parts[2]
        gb_val = int(parts[3])
        sent = bot.send_message(cid, "✍️ <b>Please type the quantity you want to buy (e.g., 5):</b>", parse_mode="HTML")
        bot.register_next_step_handler(sent, process_vpn_qty, prod_type, server, gb_val)

    elif data.startswith("buy_acc_"):
        stripped = data[8:]
        last_us_idx = stripped.rfind('_')
        prod = stripped[:last_us_idx]
        price = int(stripped[last_us_idx+1:])
        
        if not get_stock(prod):
            text = f"⚠️ <b>Out of Stock!</b>\nThis item is currently out of stock.\n\nPlease contact admin to purchase."
            send_styled(cid, text, contact_admin_kb("back_home"), mid)
            return

        balance = get_wallet_balance(uid)
        
        if balance >= price:
            # Deduct from wallet and deliver immediately
            acc = pop_stock(prod)
            if not acc:
                text = f"⚠️ <b>Out of Stock!</b>\nThis item is currently out of stock."
                send_styled(cid, text, contact_admin_kb("back_home"), mid)
                return
            deduct_wallet_balance(uid, price)
            oid = ''.join(random.choices(string.digits, k=5))
            info = PROD_INFO.get(prod, (E_STORE, prod.replace('_', ' ').title(), ""))
            icon, prod_name, plan_desc = info[0], info[1], info[2]
            acc_formatted = format_acc_details(acc['data'])
            text = f"{tg_emoji('5206607081334906820', '✅')} <b>Order confirmed!</b>\n\n"
            text += f"{icon} <b>{prod_name} — {plan_desc}</b>\n"
            text += f"{tg_emoji('5841276284155467413', '🆔')} Order ID: #{oid}\n\n"
            text += f"<b>Your account:</b>\n{acc_formatted}\n\n"
            new_balance = get_wallet_balance(uid)
            text += f"💰 <b>Remaining Balance: {new_balance:,} MMK</b>"
            
            markup_inline = {"inline_keyboard": [[{"text": "Contact Admin (if problem)", "url": "https://t.me/minkhant8792", "icon_custom_emoji_id": "5458603043203327669"}]]}
            
            tz = pytz.timezone('Asia/Yangon')
            date_str = datetime.now(tz).strftime('%Y-%m-%d')
            add_order_history(uid, oid, prod_name, "confirmed", date_str)
            
            send_styled(cid, text, markup_inline, mid)
            return

        oid = ''.join(random.choices(string.digits, k=5))
        pending = load_db(PENDING_FILE)
        pending[oid] = {"uid": uid, "product": prod, "total": price, "qty": 1, "gb": 0, "server": "none"}
        save_db(PENDING_FILE, pending)
        
        kb = {"inline_keyboard": [
            [{"text": "Wave Pay", "callback_data": f"pay_wav_{oid}", "icon_custom_emoji_id": E_WAVE_ID}],
            [{"text": "KPay", "callback_data": f"pay_kpy_{oid}", "icon_custom_emoji_id": E_KPAY_ID}],
            [{"text": "Cancel Order", "callback_data": "back_home", "icon_custom_emoji_id": E_BACK_ID, "style": "danger"}]
        ]}
        
        icon = PROD_INFO.get(prod, (E_STORE, "Product", ""))[0]
        prod_name = PROD_INFO.get(prod, (E_STORE, prod.replace('_', ' ').title(), ""))[1]
        plan_desc = PROD_INFO.get(prod, (E_STORE, "", ""))[2]
        
        summary = f"{tg_emoji('4960766907113276588', '📦')} <b>Order Summary</b>\n\n"
        if plan_desc:
            summary += f"{icon} {prod_name} - {plan_desc}\n"
        else:
            summary += f"{icon} {prod_name}\n"
        summary += f"{tg_emoji('5823347218056221496', '📦')} Quantity: 1\n"
        summary += f"{E_PRICE} Total: <b>{price:,} MMK</b>\n"
        summary += f"💰 Your Balance: <b>{balance:,} MMK</b> (Insufficient — please deposit or pay directly)\n"
        summary += f"{tg_emoji('5841276284155467413', '🆔')} Order ID: #{oid}\n\n"
        summary += f"Select Payment Method:"
        
        send_styled(cid, summary, kb, mid)

    elif data.startswith("pay_"):
        parts = data.split("_")
        method = parts[1]
        oid = parts[-1]
        
        pending = load_db(PENDING_FILE)
        if oid not in pending: return
        order = pending[oid]
        prod_type = order['product']
        total = order['total']

        bank_logo = E_WAVE if method == "wav" else E_KPAY
        bank_name = "Wave Pay" if method == "wav" else "KPay"
        
        if True:
            info = PROD_INFO.get(prod_type, (E_STORE, prod_type.replace('_', ' ').title(), ""))
            icon, prod_name, plan_desc = info[0], info[1], info[2]
            
        summary = f"{icon} {order['qty']}x {prod_name}"
        if plan_desc:
            summary += f" - {plan_desc}"
        summary += f"\n{E_PRICE} Price: <b>{total:,} MMK</b>\n"
        summary += f"{tg_emoji('5841276284155467413', '🆔')} Order ID: #{oid}\n\n"
        summary += f"{bank_logo} Pay via {bank_name}\n\n"
        summary += f"{tg_emoji('5407025283456835913', '📱')} Account: <code>09682764695</code>\n"
        summary += f"{tg_emoji('5258011929993026890', '👤')} Name: Ko Thant Zin Maung\n"
        summary += f"{tg_emoji('5801018335919347111', '📌')} Note: Payment\n\n"
        summary += f"{tg_emoji('5258205968025525531', '📸')} Please send your payment screenshot to complete the order."
        
        kb = {"inline_keyboard": [[{"text": "Cancel Order", "callback_data": "back_home", "icon_custom_emoji_id": E_BACK_ID, "style": "danger"}]]}
        send_styled(cid, summary, kb, mid)

    elif data == "check_balance":
        db = load_db(USERS_FILE)
        user_data = db.get(str(uid), {})
        username = call.from_user.username or call.from_user.first_name
        balance = user_data.get("balance", 0)
        total_spent = user_data.get("total_spent", 0)
        
        bal_text = (
            f"{tg_emoji('6334554845764131634', '🆔')} <b>User ID</b> — <code>{uid}</code>\n"
            f"{tg_emoji('5337080053119336309', '👤')} <b>Username</b> — @{username}\n"
            f"{tg_emoji('5409048419211682843', '💰')} <b>Your Balance</b> — <b>{balance:,} MMK</b>\n"
            f"{tg_emoji('5458603043203327669', '💸')} <b>Total Spent</b> — <b>{total_spent:,} MMK</b>"
        )
        kb = {"inline_keyboard": [
            [{"text": "Back", "callback_data": "back_home", "icon_custom_emoji_id": E_BACK_ID, "style": "danger"}]
        ]}
        send_styled(cid, bal_text, kb, mid)

    elif data == "deposit_start":
        kb = {"inline_keyboard": [
            [{"text": "KPay", "callback_data": "deposit_kpay", "icon_custom_emoji_id": E_KPAY_DEP_ID, "style": "danger"}],
            [{"text": "Wave", "callback_data": "deposit_wave", "icon_custom_emoji_id": E_WAVE_DEP_ID, "style": "danger"}],
            [{"text": "Back", "callback_data": "back_home", "icon_custom_emoji_id": E_BACK_DEP_ID, "style": "success"}]
        ]}
        choose_text = f"{tg_emoji(E_CHOOSE_PAY_ID, '💳')} <b>Choose payment method</b>"
        send_styled(cid, choose_text, kb, mid)

    elif data in ["deposit_kpay", "deposit_wave"]:
        method_label = "KPay" if data == "deposit_kpay" else "Wave"
        method_key = "kpay" if data == "deposit_kpay" else "wave"
        bank_emoji = tg_emoji(E_KPAY_DEP_ID, "🔵") if data == "deposit_kpay" else tg_emoji(E_WAVE_DEP_ID, "🌊")
        
        dep_info = (
            f"<b>To your deposit successful\n"
            f"Please copy the phone\n\n"
            f"Phone - 09682764695\n\n"
            f"Name - Thant Zin Maung\n\n"
            f"Then , sent your receipt</b>"
        )
        kb = {"inline_keyboard": [
            [{"text": "Back", "callback_data": "deposit_start", "icon_custom_emoji_id": E_BACK_DEP_ID, "style": "success"}]
        ]}
        
        # Store pending deposit info for this user
        dep_db = load_db(DEPOSIT_FILE)
        dep_db[str(uid)] = {"method": method_key, "status": "waiting_receipt"}
        save_db(DEPOSIT_FILE, dep_db)
        
        send_styled(cid, dep_info, kb, mid)

    elif data.startswith("dep_approve_"):
        parts = data.split("_")
        target_uid = parts[2]
        amount = int(parts[3])
        bot.edit_message_reply_markup(cid, mid, reply_markup=None)
        if amount == 0:
            sent = bot.send_message(cid, f"✍️ Enter deposit amount (MMK) for user <code>{target_uid}</code>:", parse_mode="HTML")
            bot.register_next_step_handler(sent, process_deposit_amount, target_uid)
        else:
            add_wallet_balance(target_uid, amount)
            dep_db = load_db(DEPOSIT_FILE)
            dep_db[target_uid] = {"status": "approved"}
            save_db(DEPOSIT_FILE, dep_db)
            success_text = f"{tg_emoji(E_SUCCESS_DEP_ID, '✅')} <b>Your submitted deposit of {amount:,} MMK has been successfully received.</b>"
            bot.send_message(int(target_uid), success_text, parse_mode="HTML")
            new_caption = (call.message.caption or "") + f"\n\n{tg_emoji(E_APPROVED_DEP_ID, '✅')} <b>DEPOSIT APPROVED — {amount:,} MMK</b>"
            bot.edit_message_caption(new_caption, cid, mid, parse_mode="HTML")

    elif data.startswith("dep_reject_"):
        target_uid = data.split("_")[2]
        bot.edit_message_reply_markup(cid, mid, reply_markup=None)
        bot.send_message(int(target_uid), "Please check again your receipt.", parse_mode="HTML")
        new_caption = (call.message.caption or "") + f"\n\n{tg_emoji(E_REJECTED_DEP_ID, '❌')} <b>DEPOSIT REJECTED</b>"
        bot.edit_message_caption(new_caption, cid, mid, parse_mode="HTML")

    elif data.startswith("approve_"):
        bot.edit_message_reply_markup(cid, mid, reply_markup=None)
        oid = call.data.split("_")[1]
        pending = load_db(PENDING_FILE)
        if oid not in pending: return
        
        order = pending[oid]
        bot.edit_message_caption(f"⌛ <b>Processing Order #{oid}...</b>", cid, mid, parse_mode="HTML")
        
        prod_type = order.get('product')
        tz = pytz.timezone('Asia/Yangon')
        date_str = datetime.now(tz).strftime('%Y-%m-%d')
        
        if True:
            acc = pop_stock(prod_type)
            if not acc:
                bot.send_message(ADMIN_ID, f"❌ <b>OUT OF STOCK!</b>\nCannot deliver {prod_type} for Order #{oid}. Please manually send to user <code>{order['uid']}</code>.", parse_mode="HTML")
                bot.edit_message_caption(f"❌ <b>FAILED:</b> Out of Stock for Order #{oid}.", cid, mid, parse_mode="HTML")
                return
            
            info = PROD_INFO.get(prod_type, (E_STORE, prod_type.replace('_', ' ').title(), ""))
            icon, prod_name, plan_desc = info[0], info[1], info[2]
            
            acc_formatted = format_acc_details(acc['data'])
            text = f"{tg_emoji('5206607081334906820', '✅')} <b>Order confirmed!</b>\n\n"
            text += f"{icon} <b>{prod_name} — {plan_desc}</b>\n"
            text += f"{tg_emoji('5841276284155467413', '🆔')} Order ID: #{oid}\n\n"
            text += f"<b>Your account:</b>\n{acc_formatted}\n\n"
            
            markup = {"inline_keyboard": []}

            if prod_type == "capcut":
                text += f"<b>Instructions:</b>\n• Sign in to CapCut with Email & Password.\n• Allowed: 4 Devices 📱\n• Auto-renews every 7 days (5 times).\n• ⚠️ <b>Do NOT change Password</b>"
            elif prod_type == "alight":
                text += f"<b>Instructions:</b>\n• Open Alight Motion ➔ Sign in.\n• Choose 'Sign in with email' & enter the Email.\n• Open Inbox via button below for the login link."
                email_match = re.search(r'[\w\.-]+@[\w\.-]+', acc['data'])
                if email_match:
                    markup["inline_keyboard"].append([{"text": "Mail Access 📥", "url": f"https://generator.email/{email_match.group(0)}"}])
            elif "spotify" in prod_type:
                text += f"<b>Instructions:</b>\n• Open Spotify App.\n• Sign in with the credentials above.\n• ⚠️ Keep credentials private. Do not change password."
            elif "chatgpt" in prod_type:
                text += f"<b>Instructions:</b>\n• Go to chatgpt.com or use the App.\n• Login using the provided details.\n• ⚠️ Do not change any settings."
            elif "grok" in prod_type:
                text += f"<b>Instructions:</b>\n• Sign in with the credentials above.\n• ⚠️ <b>Do NOT change Mail & Password</b>."
            elif prod_type == "picsart":
                text += f"<b>Instructions:</b>\n• Open Picsart App or go to picsart.com.\n• Sign in with the credentials above.\n• ⚠️ <b>Do NOT change Password</b>."
            else:
                text += f"<b>Instructions:</b>\n• Sign in with the credentials above.\n• Use within agreed terms."

            markup["inline_keyboard"].append([{"text": "Contact Admin (if problem)", "url": "https://t.me/minkhant8792", "icon_custom_emoji_id": "5458603043203327669"}])
            
            bot.send_message(order['uid'], text, reply_markup=json.dumps(markup), parse_mode="HTML")
            bot.send_message(order['uid'], f"{tg_emoji('5206607081334906820', '✅')} <b>Payment Verified!</b>\nPlease check the above message for your account details.", parse_mode="HTML")
            
            bot.edit_message_caption(f"{tg_emoji('5206607081334906820', '✅')} <b>DELIVERED:</b> Order #{oid}\n{prod_name} details sent.", cid, mid, parse_mode="HTML")
            update_order_history(order['uid'], oid, "confirmed")
            del pending[oid]

        save_db(PENDING_FILE, pending)

    elif data.startswith("reject_") or data.startswith("rjw_"):
        bot.edit_message_reply_markup(cid, mid, reply_markup=None)
        if data.startswith("reject_"):
            oid = data.split("_")[1]
            pending = load_db(PENDING_FILE)
            if oid in pending:
                uid_to_notify = pending[oid]['uid']
                del pending[oid]
                save_db(PENDING_FILE, pending)
                bot.send_message(uid_to_notify, "❌ <b>Payment Rejected</b>\n\nYour payment slip was invalid or incomplete. Please contact the admin for support.", parse_mode="HTML")
                update_order_history(uid_to_notify, oid, "cancelled")
        else:
            uid_to_notify = data.split("_")[1]
            bot.send_message(uid_to_notify, "❌ <b>Payment Rejected</b>\n\nYour web order payment slip was invalid or incomplete. Please contact the admin for support.", parse_mode="HTML")
        
        caption = call.message.caption or ""
        new_caption = caption + "\n\n❌ <b>ORDER REJECTED</b>"
        bot.edit_message_caption(new_caption, cid, mid, parse_mode="HTML")

def process_vpn_qty(message, prod_type, server, gb_val):
    try:
        qty_str = message.text.strip()
        if not qty_str.isdigit():
            sent = bot.send_message(message.chat.id, "⚠️ Invalid input. Enter a number:", parse_mode="HTML")
            bot.register_next_step_handler(sent, process_vpn_qty, prod_type, server, gb_val)
            return
            
        qty = int(qty_str)
        if qty <= 0: raise ValueError
        
        srv_key = f"{prod_type}_{server}"
        current_usage = get_server_usage(srv_key)
        
        if (current_usage + (gb_val * qty)) > MAX_LIMIT_GB:
            remaining = MAX_LIMIT_GB - current_usage
            bot.send_message(message.chat.id, f"⚠️ <b>Out of Stock!</b>\nServer limit reached. Remaining: {remaining} GB.", parse_mode="HTML")
            return

        prices = {50: 4500, 100: 7000, 150: 8000, 200: 10000}
        total = prices[gb_val] * qty
        oid = ''.join(random.choices(string.digits, k=5))
        
        pending = load_db(PENDING_FILE)
        pending[oid] = {"uid": message.chat.id, "product": prod_type, "server": server, "gb": gb_val, "qty": qty, "total": total}
        save_db(PENDING_FILE, pending)
        
        kb = {"inline_keyboard": [
            [{"text": "Wave Pay", "callback_data": f"pay_wav_{oid}", "icon_custom_emoji_id": E_WAVE_ID}],
            [{"text": "KPay", "callback_data": f"pay_kpy_{oid}", "icon_custom_emoji_id": E_KPAY_ID}],
            [{"text": "Cancel Order", "callback_data": "back_home", "icon_custom_emoji_id": E_BACK_ID, "style": "danger"}]
        ]}
        
        icon = E_OUTLINE if prod_type == "out" else E_HIDDIFY
        prod_name = "Outline VPN" if prod_type == "out" else "Hiddify / V2Ray"
        
        summary = f"{tg_emoji('4960766907113276588', '📦')} <b>Order Summary</b>\n\n"
        summary += f"{icon} {prod_name} - {gb_val} GB | 1 Month\n"
        summary += f"{tg_emoji('5823347218056221496', '📦')} Quantity: {qty}\n"
        summary += f"{E_PRICE} Total: <b>{total:,} MMK</b>\n"
        summary += f"{tg_emoji('5841276284155467413', '🆔')} Order ID: #{oid}\n\n"
        summary += f"Select Payment Method:"
        
        send_styled(message.chat.id, summary, kb)
    except:
        bot.send_message(message.chat.id, "⚠️ Invalid quantity.", parse_mode="HTML")

def process_stock(m, p):
    db = load_db(STOCK_FILE)
    if p not in db: db[p] = []
    
    db[p].append({
        "data": m.text,
        "timestamp": time.time()
    })
    
    save_db(STOCK_FILE, db) 
    bot.reply_to(m, f"✅ Stock successfully added to <b>{p.upper()}</b>.\nTotal Available: {len(db[p])}", parse_mode="HTML")

@bot.message_handler(content_types=['photo'])
def handle_payment_slip(message):
    uid = message.from_user.id
    
    # Check if user has a pending deposit first
    dep_db = load_db(DEPOSIT_FILE)
    if str(uid) in dep_db and dep_db[str(uid)].get("status") == "waiting_receipt":
        dep_info = dep_db[str(uid)]
        method = dep_info.get("method", "unknown")
        username = message.from_user.username or message.from_user.first_name
        
        markup = types.InlineKeyboardMarkup()
        markup.add(
            types.InlineKeyboardButton(
                f"✅ Approved",
                callback_data=f"dep_approve_{uid}_AMOUNT"
            ),
            types.InlineKeyboardButton(
                f"❌ Rejected",
                callback_data=f"dep_reject_{uid}"
            )
        )
        
        # We need amount from user - ask admin to fill in; store a placeholder
        # Since amount must come from the slip, we prompt admin via caption
        admin_caption = (
            f"{tg_emoji('5458603043203327669', '🔔')} <b>New Deposit Slip!</b>\n\n"
            f"{tg_emoji(E_USERID_DEP_ID, '👤')} <b>User Id</b> — <code>{uid}</code>\n"
            f"{tg_emoji(E_USERID_DEP_ID, '👤')} <b>Username</b> — @{username}\n"
            f"💳 Method: {method.upper()}\n\n"
            f"⚠️ Reply with: <code>/dep_amt {uid} AMOUNT</code> to approve with correct amount, "
            f"or use the Approve/Reject buttons below (Approve uses 0 if not set)."
        )
        
        # Build inline keyboard with raw API to support custom emoji
        adm_kb = {"inline_keyboard": [
            [
                {"text": "Approved", "callback_data": f"dep_approve_{uid}_0", "icon_custom_emoji_id": E_APPROVED_DEP_ID, "style": "success"},
                {"text": "Rejected", "callback_data": f"dep_reject_{uid}", "icon_custom_emoji_id": E_REJECTED_DEP_ID, "style": "success"}
            ]
        ]}
        
        payload = {
            "chat_id": ADMIN_ID,
            "photo": message.photo[-1].file_id,
            "caption": admin_caption,
            "parse_mode": "HTML",
            "reply_markup": json.dumps(adm_kb)
        }
        requests.post(f"https://api.telegram.org/bot{API_TOKEN}/sendPhoto", data=payload)
        
        # Update deposit status
        dep_db[str(uid)]["status"] = "pending_approval"
        save_db(DEPOSIT_FILE, dep_db)
        
        bot.reply_to(message, "⏳ <b>Verify your receipt screenshot, please wait</b>", parse_mode="HTML")
        return
    
    pending = load_db(PENDING_FILE)
    user_orders = [oid for oid, val in pending.items() if val.get('uid') == uid]
    if not user_orders:
        return 
        
    order_id = user_orders[-1]
    
    for old_oid in user_orders[:-1]:
        del pending[old_oid]
    save_db(PENDING_FILE, pending)

    markup = types.InlineKeyboardMarkup()
    markup.add(
        types.InlineKeyboardButton("✅ Approve", callback_data=f"approve_{order_id}"), 
        types.InlineKeyboardButton("❌ Reject", callback_data=f"reject_{order_id}")
    )
    
    order = pending[order_id]
    prod_type = order.get('product', '')
    
    prod_desc_raw = PROD_INFO.get(prod_type, ("", prod_type.title(), ""))[1]
    prod_desc = f"{prod_desc_raw}"
    if 'total' in order:
        prod_desc += f" {order['total']:,} MMK"

    caption = f"{tg_emoji('5458603043203327669', '🔔')} <b>New Payment Slip!</b>\n\n{tg_emoji('5841276284155467413', '🆔')} Order: #{order_id}\n{tg_emoji('5258011929993026890', '👤')} User: <code>{uid}</code>\n{tg_emoji('5409048419211682843', '💰')} Total: {order['total']:,} MMK\n{tg_emoji('4960766907113276588', '📦')} Product: {prod_desc} (Qty: {order['qty']})"
    
    bot.send_photo(ADMIN_ID, message.photo[-1].file_id, caption=caption, reply_markup=markup, parse_mode="HTML")
    bot.reply_to(message, "⏳ <b>Verifying your receipt...</b>\nPlease wait a moment while the admin checks your payment.", parse_mode="HTML")
    
    tz = pytz.timezone('Asia/Yangon')
    date_str = datetime.now(tz).strftime('%Y-%m-%d')
    add_order_history(uid, order_id, prod_desc, "pending", date_str)

def process_deposit_amount(message, target_uid):
    try:
        amount = int(message.text.strip().replace(",", ""))
        if amount <= 0:
            raise ValueError
    except ValueError:
        sent = bot.send_message(message.chat.id, "⚠️ Invalid amount. Enter a positive number:")
        bot.register_next_step_handler(sent, process_deposit_amount, target_uid)
        return
    
    add_wallet_balance(target_uid, amount)
    dep_db = load_db(DEPOSIT_FILE)
    dep_db[str(target_uid)] = {"status": "approved"}
    save_db(DEPOSIT_FILE, dep_db)
    
    success_text = f"{tg_emoji(E_SUCCESS_DEP_ID, '✅')} <b>Your submitted deposit of {amount:,} MMK has been successfully received.</b>"
    bot.send_message(int(target_uid), success_text, parse_mode="HTML")
    bot.send_message(message.chat.id, f"✅ Deposit of {amount:,} MMK approved for user {target_uid}.")

@bot.message_handler(commands=['dep_amt'])
def dep_amt_cmd(m):
    if m.from_user.id != ADMIN_ID:
        return
    parts = m.text.strip().split()
    if len(parts) != 3:
        bot.reply_to(m, "Usage: /dep_amt USER_ID AMOUNT")
        return
    try:
        target_uid = parts[1]
        amount = int(parts[2])
    except ValueError:
        bot.reply_to(m, "Invalid amount.")
        return
    
    dep_db = load_db(DEPOSIT_FILE)
    if target_uid not in dep_db:
        bot.reply_to(m, "No pending deposit for this user.")
        return
    
    add_wallet_balance(target_uid, amount)
    dep_db[target_uid]["status"] = "approved"
    save_db(DEPOSIT_FILE, dep_db)
    
    success_text = f"{tg_emoji(E_SUCCESS_DEP_ID, '✅')} <b>Your submitted deposit of {amount:,} MMK has been successfully received.</b>"
    bot.send_message(int(target_uid), success_text, parse_mode="HTML")
    bot.reply_to(m, f"✅ Deposit of {amount:,} MMK approved for user {target_uid}.")

# ============================================================
# --- /setprice & /prices Commands (Admin Only) ---
# ============================================================

@bot.message_handler(commands=['setprice'])
def setprice_cmd(m):
    if m.from_user.id != ADMIN_ID:
        return
    parts = m.text.strip().split()
    if len(parts) != 3:
        prod_list = "\n".join([f"  <code>{k}</code> — {v}" for k, v in PROD_LABEL.items()])
        bot.reply_to(m,
            f"⚠️ <b>Format:</b> <code>/setprice PRODUCT PRICE</code>\n\n"
            f"<b>Product keys:</b>\n{prod_list}\n\n"
            f"<b>Example:</b> <code>/setprice spotify_2 8500</code>",
            parse_mode="HTML"
        )
        return
    prod_key = parts[1].lower()
    if prod_key not in DEFAULT_PRICES:
        bot.reply_to(m, f"❌ Product key <code>{prod_key}</code> မှားနေတယ်။\n/setprice ကို argument မပါဘဲ ရိုက်ကြည့်ပါ။", parse_mode="HTML")
        return
    try:
        new_price = int(parts[2].replace(",", ""))
        if new_price <= 0: raise ValueError
    except ValueError:
        bot.reply_to(m, "❌ ဈေးနှုန်း မှားနေတယ်။ ဥပမာ: <code>/setprice spotify_2 8500</code>", parse_mode="HTML")
        return
    old_price = get_price(prod_key)
    set_price(prod_key, new_price)
    label = PROD_LABEL.get(prod_key, prod_key)
    bot.reply_to(m,
        f"✅ <b>Price Updated!</b>\n\n"
        f"📦 Product: <b>{label}</b>\n"
        f"💰 Old Price: <b>{old_price:,} MMK</b>\n"
        f"💰 New Price: <b>{new_price:,} MMK</b>",
        parse_mode="HTML"
    )

@bot.message_handler(commands=['prices'])
def prices_cmd(m):
    if m.from_user.id != ADMIN_ID:
        return
    lines = []
    for prod_key, label in PROD_LABEL.items():
        price = get_price(prod_key)
        default = DEFAULT_PRICES.get(prod_key, 0)
        marker = " ✏️" if price != default else ""
        lines.append(f"• <b>{label}</b> — {price:,} MMK{marker}")
    msg = (
        f"💲 <b>Current Price List</b>\n"
        f"<i>(✏️ = manually changed)</i>\n"
        f"━━━━━━━━━━━━━━━━━━\n\n"
        + "\n".join(lines)
        + "\n\n<i>Use /setprice PRODUCT PRICE to change.</i>"
    )
    bot.reply_to(m, msg, parse_mode="HTML")

if __name__ == "__main__":
    while True:
        try:
            bot.infinity_polling(timeout=20, long_polling_timeout=15)
        except Exception as e:
            time.sleep(3)