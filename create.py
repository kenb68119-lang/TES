import json
import os
import requests
from faker import Faker
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.error import BadRequest
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

# 1. KONFIGURASI
BOT_TOKEN = "8896490862:AAHJYtDrQ52N027Aiy9qCwBZux3h9-pLLAs"
BASE_URL = "https://smsbower.page/stubs/handler_api.php"
DB_FILE = "users_data.json"
fake = Faker('en_US')

# 2. DATABASE SIMPEL
def db():
    if not os.path.exists(DB_FILE):
        return {}
    with open(DB_FILE, "r") as f:
        return json.load(f)

def save_key(user_id, key):
    data = db()
    data[str(user_id)] = key
    with open(DB_FILE, "w") as f:
        json.dump(data, f, indent=4)

def delete_key(user_id):
    data = db()
    data.pop(str(user_id), None)
    with open(DB_FILE, "w") as f:
        json.dump(data, f, indent=4)

# 3. FUNGSI API SMSBOWER
def call_api(params):
    try:
        return requests.get(BASE_URL, params=params, timeout=10).text
    except Exception:
        return "ERROR"

# 4. MENU BOT
def menu_utama(has_key):
    if has_key:
        btns = [
            [InlineKeyboardButton("💳 Cek Saldo", callback_data="saldo")],
            [InlineKeyboardButton("📘 Facebook (Max $0.024)", callback_data="buy_fb_6_0.024")],
            [InlineKeyboardButton("⚙️ Hapus API Key", callback_data="del_key")]
        ]
    else:
        btns = [[InlineKeyboardButton("🔑 Set API Key", callback_data="set_key")]]
    return InlineKeyboardMarkup(btns)

# 5. HANDLER TELEGRAM
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = str(update.effective_user.id)
    key = db().get(user_id)
    txt = "Selamat datang! Silakan pilih menu:" if key else "Silakan atur API Key SMSBower Anda terlebih dahulu."
    await update.message.reply_text(txt, reply_markup=menu_utama(bool(key)))

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if context.user_data.get("input_key"):
        key = update.message.text.strip()
        res = call_api({"api_key": key, "action": "getBalance"})
        
        if res.startswith("ACCESS_BALANCE:"):
            save_key(update.effective_user.id, key)
            context.user_data["input_key"] = False
            await update.message.reply_text(f"✅ Key disimpan! Saldo: ${res.split(':')[1]}", reply_markup=menu_utama(True))
        else:
            await update.message.reply_text("❌ API Key salah. Kirimkan ulang yang benar:")

async def handle_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = str(query.from_user.id)
    key = db().get(user_id)
    data = query.data

    try:
        if data == "set_key":
            context.user_data["input_key"] = True
            await query.edit_message_text("Kirimkan API Key SMSBower Anda di sini:")

        elif data == "del_key":
            delete_key(user_id)
            await query.edit_message_text("API Key dihapus.", reply_markup=menu_utama(False))

        elif data == "saldo":
            res = call_api({"api_key": key, "action": "getBalance"})
            bal = res.split(":")[1] if "ACCESS_BALANCE" in res else "Gagal"
            await query.edit_message_text(f"💰 Saldo Anda: ${bal}", reply_markup=menu_utama(True))

        elif data.startswith("buy_"):
            parts = data.split("_")
            service, country = parts[1], parts[2]
            max_p = parts[3] if len(parts) > 3 else None
            
            p = {"api_key": key, "action": "getNumber", "service": service, "country": country}
            if max_p: 
                p["maxPrice"] = max_p
            
            nama = fake.name_female()
            res = call_api(p)
            
            if res.startswith("ACCESS_NUMBER:"):
                _, act_id, num = res.split(":")
                
                # SIMPAN NOMOR DAN NAMA DI MEMORI PER SIKLUS
                context.user_data[f"num_{act_id}"] = num
                context.user_data[f"name_{act_id}"] = nama

                msg = f"✅ Nomor Diterima!\n\n📞 Nomor: `{num}`\n👤 NAME: `{nama}`\n🆔 ID: `{act_id}`"
                btns = InlineKeyboardMarkup([
                    [InlineKeyboardButton("🔄 Cek SMS", callback_data=f"sms_{act_id}")],
                    [InlineKeyboardButton("✅ Selesai", callback_data=f"fin_{act_id}"), InlineKeyboardButton("❌ Batal", callback_data=f"can_{act_id}")]
                ])
                await query.edit_message_text(msg, parse_mode="Markdown", reply_markup=btns)
            else:
                await query.edit_message_text(f"❌ Gagal: {res}", reply_markup=menu_utama(True))

        elif data.startswith("sms_"):
            act_id = data.replace("sms_", "")
            
            # AMBIL KEMBALI NOMOR & NAMA DARI MEMORI
            num = context.user_data.get(f"num_{act_id}", "-")
            nama = context.user_data.get(f"name_{act_id}", "-")
            
            res = call_api({"api_key": key, "action": "getStatus", "id": act_id})
            
            if res == "STATUS_WAIT_CODE":
                btns = InlineKeyboardMarkup([
                    [InlineKeyboardButton("🔄 Cek Lagi", callback_data=f"sms_{act_id}")],
                    [InlineKeyboardButton("✅ Selesai", callback_data=f"fin_{act_id}"), InlineKeyboardButton("❌ Batal", callback_data=f"can_{act_id}")]
                ])
                msg = f"📞 Nomor: `{num}`\n👤 NAME: `{nama}`\n🆔 ID: `{act_id}`\n\n⏳ Menunggu SMS..."
                await query.edit_message_text(msg, parse_mode="Markdown", reply_markup=btns)
            elif res.startswith("STATUS_OK"):
                code = res.split(":")[1]
                msg = f"📞 Nomor: `{num}`\n👤 NAME: `{nama}`\n🆔 ID: `{act_id}`\n\n🎉 Kode OTP: `{code}`"
                await query.edit_message_text(msg, parse_mode="Markdown")
            else:
                await query.edit_message_text(f"Status: {res}", reply_markup=menu_utama(True))

        elif data.startswith("can_"):
            act_id = data.replace("can_", "")
            res = call_api({"api_key": key, "action": "setStatus", "id": act_id, "status": 8})
            msg = "🚫 Nomor dibatalkan." if "ACCESS_CANCEL" in res else f"Gagal/Terlalu Cepat: {res}"
            
            # Hapus dari memori
            context.user_data.pop(f"num_{act_id}", None)
            context.user_data.pop(f"name_{act_id}", None)
            await query.edit_message_text(msg, reply_markup=menu_utama(True))

        elif data.startswith("fin_"):
            act_id = data.replace("fin_", "")
            call_api({"api_key": key, "action": "setStatus", "id": act_id, "status": 6})
            
            # Hapus dari memori
            context.user_data.pop(f"num_{act_id}", None)
            context.user_data.pop(f"name_{act_id}", None)
            await query.edit_message_text("✅ Aktivasi selesai.", reply_markup=menu_utama(True))

    except BadRequest as e:
        if "Message is not modified" in str(e):
            pass
        else:
            raise e

# 6. MAIN RUNNER
if __name__ == "__main__":
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(handle_button))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    
    print("Bot berjalan...")
    app.run_polling()
