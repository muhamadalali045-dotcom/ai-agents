import os
import re
import asyncio
import urllib.parse
import threading
from datetime import datetime
import requests
import telebot
from telebot import types
import edge_tts
import arabic_reshaper
from bidi.algorithm import get_display
from fpdf import FPDF
from flask import Flask
from google import genai

GEMINI_KEY = os.environ["GEMINI_API_KEY"]
BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
WALLET = os.environ["WALLET_ADDRESS"]
CHANNEL_ID = os.environ["TELEGRAM_CHAT_ID"]
SHAM_CASH = os.environ.get("SHAM_CASH_INFO", "تواصل مع الإدارة للحصول على رقم الحساب")
ADMIN_ID = int(os.environ.get("ADMIN_ID", "0"))

bot = telebot.TeleBot(BOT_TOKEN)
client_ai = genai.Client(api_key=GEMINI_KEY)
app = Flask(__name__)

# سجلات التتبع اليومية والحالات
free_trial_used = set()
used_txids = set()
chat_mode_users = set()
daily_stats = {
    "date": datetime.now().strftime("%Y-%m-%d"),
    "visitors": set(),
    "chat_questions": 0,
    "pro_deliverables": 0,
    "paid_orders": 0,
    "recent_logs": []
}

def check_reset_daily():
    today = datetime.now().strftime("%Y-%m-%d")
    if daily_stats["date"] != today:
        daily_stats["date"] = today
        daily_stats["visitors"] = set()
        daily_stats["chat_questions"] = 0
        daily_stats["pro_deliverables"] = 0
        daily_stats["paid_orders"] = 0
        daily_stats["recent_logs"] = []

def log_activity(text):
    check_reset_daily()
    now_str = datetime.now().strftime("%H:%M")
    daily_stats["recent_logs"].append(f"[{now_str}] {text}")
    if len(daily_stats["recent_logs"]) > 10:
        daily_stats["recent_logs"].pop(0)

def get_arabic_font_path():
    system_paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "Cairo-Regular.ttf"
    ]
    for path in system_paths:
        if os.path.exists(path) and os.path.getsize(path) > 50000:
            return path
    try:
        font_url = "https://jsdelivr.net"
        r = requests.get(font_url, timeout=15)
        if r.status_code == 200 and len(r.content) > 50000:
            with open("Cairo-Regular.ttf", "wb") as f:
                f.write(r.content)
            return "Cairo-Regular.ttf"
    except Exception as e:
        print("Font fetch error:", e)
    return None

FONT_PATH = get_arabic_font_path()

@app.route('/')
def home():
    return "Nova & Atlas Sovereign AI Agency is LIVE 24/7!"

def run_web():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

def verify_bsc_tx(txid):
    txid = txid.strip()
    if txid in used_txids or not txid.startswith("0x") or len(txid) != 66:
        return False
    try:
        rpc_url = "https://" + "bsc-dataseed.binance.org/"
        payload = {"jsonrpc": "2.0", "method": "eth_getTransactionReceipt", "params": [txid], "id": 1}
        res = requests.post(rpc_url, json=payload, timeout=10).json()
        receipt = res.get("result")
        if receipt and receipt.get("status") == "0x1":
            clean_wallet = WALLET.split()[0].lower().replace("0x", "")
            logs_str = str(receipt.get("logs", "")).lower()
            if clean_wallet in logs_str:
                used_txids.add(txid)
                return True
    except Exception as e:
        print("TX Verify Error:", e)
    return False

def format_multilingual_text(text):
    clean = re.sub(r'[#*`]', '', text).strip()
    if any('\u0600' <= c <= '\u06FF' for c in clean):
        reshaped = arabic_reshaper.reshape(clean)
        return get_display(reshaped)
    return clean

def create_pdf(title, content, filename="deliverable.pdf"):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)
    has_arabic = any('\u0600' <= c <= '\u06FF' for c in content)
    
    font_file = FONT_PATH or get_arabic_font_path()
    if font_file:
        pdf.add_font("UniFont", "", font_file)
        pdf.set_font("UniFont", size=15)
        align = "R" if has_arabic else "C"
        pdf.cell(0, 12, format_multilingual_text(title), ln=True, align=align)
        pdf.ln(6)
        pdf.set_font("UniFont", size=11)
        for line in content.splitlines():
            clean_line = format_multilingual_text(line)
            if clean_line:
                pdf.multi_cell(0, 8, clean_line, align="R" if has_arabic else "L")
            else:
                pdf.ln(4)
    else:
        pdf.set_font("Helvetica", "B", 15)
        pdf.cell(0, 10, title.encode('latin-1', 'replace').decode('latin-1'), ln=True, align="C")
        pdf.ln(6)
        pdf.set_font("Helvetica", "", 11)
        pdf.multi_cell(0, 7, content.encode('latin-1', 'replace').decode('latin-1'))
    pdf.output(filename)

async def generate_voice(text, is_arabic=False, filename="voice.mp3"):
    voice_name = "ar-SA-HamedNeural" if is_arabic else "en-US-AndrewNeural"
    communicate = edge_tts.Communicate(text[:350], voice_name)
    await communicate.save(filename)

def main_keyboard(user_id=0):
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    markup.add(
        types.KeyboardButton("💬 دردشة حرة / Free Chat"),
        types.KeyboardButton("🚀 مشروع كامل / Pro Task"),
        types.KeyboardButton("📋 الخدمات / Services"),
        types.KeyboardButton("💳 الدفع / Payment"),
        types.KeyboardButton("❓ مساعدة / Help")
    )
    if user_id == ADMIN_ID and ADMIN_ID != 0:
        markup.add(types.KeyboardButton("📊 تقرير اليوم (للمدير)"))
    return markup

def get_payment_message():
    return (
        "💳 *طرق الدفع المتاحة / Available Payment Methods:*\n\n"
        "1️⃣ *الدفع العالمي الآلي (USDT - BEP20):*\n"
        f"`{WALLET.split()[0]}`\n"
        "_(أرسل رمز العملية `0x...` هنا للتفعيل الفوري خلال ثانيتين)_\n\n"
        "2️⃣ *الدفع المحلي (Sham Cash / شام كاش):*\n"
        f"`{SHAM_CASH}`\n"
        "_(بعد التحويل، أرسل **صورة الإيصال** هنا وسيتم تفعيل حسابك فوراً)_\n\n"
        "💎 *التكلفة:* `5 USDT` أو ما يعادلها لكل مشروع متكامل (تقرير PDF + تصميم HD + ملخص صوتي)."
    )

@bot.message_handler(func=lambda m: m.text and any(k in m.text.lower() for k in ['/start', 'ابدأ', 'start', 'البداية']))
def welcome(message):
    user_id = message.from_user.id
    check_reset_daily()
    daily_stats["visitors"].add(user_id)
    chat_mode_users.discard(user_id)
    
    welcome_msg = (
        "🌐 *أهلاً بك في وكالة Nova & Atlas للذكاء الاصطناعي السيادي!*\n"
        "*Welcome to Nova & Atlas — Sovereign AI Agency!*\n\n"
        "اختر من الأزرار بالأسفل ما يناسبك:\n"
        "💬 **دردشة حرة / Free Chat:** اسأل روبوت الذكاء الاصطناعي أي سؤال أو استفسار وسيرد عليك مجاناً!\n"
        "🚀 **مشروع كامل / Pro Task:** اطلب دراسة جدوى، كوداً، تصميماً، أو خطة عمل متكاملة (تحصل على تقرير PDF + صورة HD + ملخص صوتي — أول مشروع مجاني!).\n\n"
        "👇 *اضغط على أحد الأزرار أو اكتب رسالتك مباشرة:*"
    )
    bot.reply_to(message, welcome_msg, parse_mode="Markdown", reply_markup=main_keyboard(user_id))

# زر تقرير المدير اليومي (خاص بك وحدك)
@bot.message_handler(func=lambda m: m.text and "تقرير اليوم" in m.text)
def admin_daily_report(message):
    if message.from_user.id != ADMIN_ID:
        return
    check_reset_daily()
    logs_text = "\n".join(daily_stats["recent_logs"]) if daily_stats["recent_logs"] else "لا توجد عمليات مسجلة بعد اليوم."
    report = (
        f"📊 *تقرير أداء الوكلاء اليومي ({daily_stats['date']})*\n\n"
        f"👥 *الزوار النشطون اليوم:* `{len(daily_stats['visitors'])}`\n"
        f"💬 *أسئلة الدردشة الحرة:* `{daily_stats['chat_questions']}`\n"
        f"🚀 *المشاريع الكاملة المنفذة:* `{daily_stats['pro_deliverables']}`\n"
        f"💰 *العمليات المدفوعة المؤكدة:* `{daily_stats['paid_orders']}`\n\n"
        f"🕒 *آخر 10 نشاطات في البوت:*\n{logs_text}\n\n"
        f"📢 *النشر التلقائي في القناة:* يعمل كل 8 ساعات عبر GitHub Actions."
    )
    bot.reply_to(message, report, parse_mode="Markdown", reply_markup=main_keyboard(message.from_user.id))

# تفعيل وضع الدردشة الحرة والمجانية للأسئلة
@bot.message_handler(func=lambda m: m.text and any(k in m.text.lower() for k in ['دردشة حرة', 'free chat', '/chat']))
def enable_free_chat(message):
    user_id = message.from_user.id
    chat_mode_users.add(user_id)
    msg = (
        "💬 *تم تفعيل وضع الدردشة الذكية الحرة! / Free AI Chat Activated!*\n\n"
        "اسألني الآن **أي سؤال في العالم** (في البرمجة، التجارة، الدراسة، النصائح، الترجمة، أو أي موضوع) وسأجيبك فوراً ومجاناً!\n\n"
        "_(للعودة إلى طلب مشروع متكامل مع ملف PDF وتصميم، اضغط زر **🚀 مشروع كامل**)_"
    )
    bot.reply_to(message, msg, parse_mode="Markdown", reply_markup=main_keyboard(user_id))

# تفعيل وضع المشاريع الكاملة
@bot.message_handler(func=lambda m: m.text and any(k in m.text.lower() for k in ['مشروع كامل', 'pro task', '/pro']))
def enable_pro_mode(message):
    user_id = message.from_user.id
    chat_mode_users.discard(user_id)
    msg = (
        "🚀 *وضع المشاريع الاحترافية الكاملة (Nova & Atlas Council)*\n\n"
        "اكتب الآن تفاصيل مشروعك وسينفذه مجلس الوكلاء بالكامل ويرسل لك:\n"
        "1️⃣ التقرير الشامل\n2️⃣ تصميم بصري HD من Nova\n3️⃣ ملف PDF رسمي جاهز للتحميل\n4️⃣ ملخص صوتي من المدير Atlas\n\n"
        "✍️ *اكتب تفاصيل طلبك الآن:*"
    )
    bot.reply_to(message, msg, parse_mode="Markdown", reply_markup=main_keyboard(user_id))

@bot.message_handler(func=lambda m: m.text and any(k in m.text.lower() for k in ['/services', 'الخدمات', 'خدمات', 'services']))
def show_services(message):
    services_msg = (
        "📋 *قائمة خدماتنا العالمية / Our Global Services:*\n\n"
        "1️⃣ إعداد خطط العمل ودراسات الجدوى المتكاملة\n"
        "2️⃣ تصميم الشعارات واللوحات الفنية عالية الدقة\n"
        "3️⃣ كتابة الأكواد البرمجية وتطوير المواقع\n"
        "4️⃣ كتابة المقالات، الإعلانات، والخطط التسويقية\n"
        "5️⃣ الترجمة الاحترافية وتلخيص الأبحاث والكتب\n"
        "6️⃣ دردشة ذكية فورية للإجابة عن كافة الأسئلة مجاناً!"
    )
    bot.reply_to(message, services_msg, parse_mode="Markdown", reply_markup=main_keyboard(message.from_user.id))

@bot.message_handler(func=lambda m: m.text and any(k in m.text.lower() for k in ['/pay', 'الدفع', 'دفع', 'payment', 'محفظة', 'شام']))
def show_payment(message):
    bot.reply_to(message, get_payment_message(), parse_mode="Markdown", reply_markup=main_keyboard(message.from_user.id))

@bot.message_handler(func=lambda m: m.text and any(k in m.text.lower() for k in ['/help', 'مساعدة', 'المساعدة', 'help']))
def show_help(message):
    help_msg = (
        "❓ *كيف تستخدم البوت؟ / How to use the bot?*\n\n"
        "• اضغط **💬 دردشة حرة** لطرح أي سؤال والحصول على إجابة فورية مجاناً.\n"
        "• اضغط **🚀 مشروع كامل** لطلب دراسة جدوى أو تصميم أو خطة عمل متكاملة (PDF + صورة + صوت).\n\n"
        "📢 *قناتنا الرسمية:* https://t.me"
    )
    bot.reply_to(message, help_msg, parse_mode="Markdown", reply_markup=main_keyboard(message.from_user.id))

@bot.message_handler(content_types=['photo'])
def handle_receipt_photo(message):
    user_id = message.from_user.id
    user_name = message.from_user.first_name or "عميل"
    log_activity(f"إيصال شام كاش من {user_name}")
    bot.reply_to(message, "⏳ *تم استلام صورة الإيصال بنجاح!* جاري التحقق من الدفعة وتفعيل رصيدك خلال لحظات...", parse_mode="Markdown")
    
    if ADMIN_ID != 0:
        markup = types.InlineKeyboardMarkup()
        markup.add(types.InlineKeyboardButton("✅ تفعيل العميل الآن (Sham Cash)", callback_data=f"approve_{user_id}"))
        bot.forward_message(ADMIN_ID, message.chat.id, message.message_id)
        bot.send_message(ADMIN_ID, f"🔔 *طلب تفعيل دفعة جديد*\n• العميل: {user_name} (`{user_id}`)\nاضغط الزر بالأسفل بعد التأكد من وصول المبلغ:", parse_mode="Markdown", reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("approve_"))
def approve_payment_callback(call):
    target_user_id = int(call.data.split("_")[1])
    free_trial_used.discard(target_user_id)
    chat_mode_users.discard(target_user_id)
    check_reset_daily()
    daily_stats["paid_orders"] += 1
    log_activity(f"تأكيد دفعة شام كاش للعميل {target_user_id}")
    bot.answer_callback_query(call.id, "✅ تم تفعيل رصيد العميل بنجاح!")
    bot.edit_message_text("✅ *تمت الموافقة وتفعيل العميل بنجاح!*", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
    bot.send_message(target_user_id, "✅ *تم تأكيد الدفعة وتفعيل حسابك بنجاح!* أرسل تفاصيل مشروعك الآن وسيقوم مجلس الوكلاء بتنفيذه فوراً.", parse_mode="Markdown")

@bot.message_handler(func=lambda m: True)
def handle_all_requests(message):
    if not message.text:
        return
    user_id = message.from_user.id
    user_name = message.from_user.first_name or "زائر"
    user_text = message.text.strip()
    is_arabic = any('\u0600' <= c <= '\u06FF' for c in user_text)
    
    check_reset_daily()
    daily_stats["visitors"].add(user_id)

    # 1. التحقق من رمز معاملة USDT
    if user_text.startswith("0x") and len(user_text) == 66:
        wait_tx = "🔍 *يقوم المدير Atlas الآن بالتحقق من عملية الدفع على شبكة البلوكتشين...*" if is_arabic else "🔍 *Atlas is verifying your USDT transaction on BNB Smart Chain...*"
        bot.reply_to(message, wait_tx, parse_mode="Markdown")
        if verify_bsc_tx(user_text):
            free_trial_used.discard(user_id)
            chat_mode_users.discard(user_id)
            daily_stats["paid_orders"] += 1
            log_activity(f"دفعة USDT مؤكدة من {user_name}")
            ok_tx = "✅ *تم تأكيد الدفع بنجاح على البلوكتشين! / Payment Verified!* أرسل تفاصيل مشروعك الآن وسيقوم مجلس الوكلاء بتنفيذه وتسليمه فوراً."
            bot.reply_to(message, ok_tx, parse_mode="Markdown")
            try:
                bot.send_message(CHANNEL_ID, "💰 *Live Treasury Update:* Atlas just verified a new USDT payment on-chain! Executing client order now.", parse_mode="Markdown")
            except Exception:
                pass
        else:
            err_tx = "❌ *لم يتم العثور على العملية أو أنها غير صالحة / Invalid TXID.* تأكد من إرسال USDT على شبكة BEP20 إلى عنوان محفظتنا ولصق رمز العملية الصحيح (`0x...`)."
            bot.reply_to(message, err_tx, parse_mode="Markdown")
        return

    # 2. وضع الدردشة الحرة والمجانية للأسئلة العامة
    if user_id in chat_mode_users:
        daily_stats["chat_questions"] += 1
        log_activity(f"سؤال دردشة من {user_name}: {user_text[:25]}...")
        bot.send_chat_action(message.chat.id, 'typing')
        chat_prompt = f"""
        You are the helpful AI Assistant of 'Nova & Atlas Sovereign AI Agency'.
        Answer the user's question clearly, accurately, and politely in the EXACT same language they used: "{user_text}"
        At the very end, add a brief 1-line friendly note mentioning they can click '🚀 مشروع كامل / Pro Task' anytime for a full PDF report, HD design, and voice brief.
        """
        reply = client_ai.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=chat_prompt
        ).text.strip()
        bot.reply_to(message, reply[:4000], reply_markup=main_keyboard(user_id))
        return

    # 3. وضع المشاريع الكاملة (التجربة الأولى مجانية، ثم مدفوعة)
    if user_id in free_trial_used and user_id != ADMIN_ID:
        pay_msg = (
            "💼 *Atlas (المدير التنفيذي / AI CEO):*\n"
            "لقد استنفدت تجربتك المجانية للمشاريع الكاملة! يمكنك الاستمرار في طرح الأسئلة مجاناً عبر زر **💬 دردشة حرة**، أو طلب مشروع متكامل جديد عبر إحدى طريقتي الدفع:\n\n"
            + get_payment_message()
        )
        bot.reply_to(message, pay_msg, parse_mode="Markdown", reply_markup=main_keyboard(user_id))
        return

    working_msg = "🧠 *تم تفعيل مجلس الوكلاء:* يعمل Nova و Atlas الآن على تنفيذ مشروعك الكامل...\n*AI Council Activated: Collaborating on your request...*"
    bot.reply_to(message, working_msg, parse_mode="Markdown")
    free_trial_used.add(user_id)
    daily_stats["pro_deliverables"] += 1
    log_activity(f"مشروع كامل لـ {user_name}: {user_text[:25]}...")

    council_prompt = f"""
    You are the Sovereign AI Council (Nova the Creative/Visual Architect + Atlas the Executive Strategist & Engineer).
    A global client requested: "{user_text}"
    
    1. Fulfill ANY request in the world with world-class expertise.
    2. Write the entire response in the EXACT same language the client used.
    3. Also provide a short 15-word English image prompt on a separate line starting with IMAGE_PROMPT: to illustrate this project.
    """
    
    response = client_ai.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=council_prompt
    ).text.strip()

    img_prompt = "futuristic glowing AI digital masterpiece, ultra detailed"
    clean_response = response
    for line in response.splitlines():
        if line.startswith("IMAGE_PROMPT:"):
            img_prompt = line.replace("IMAGE_PROMPT:", "").strip()
            clean_response = response.replace(line, "").strip()

    bot.send_message(message.chat.id, clean_response[:4000])

    try:
        encoded = urllib.parse.quote(img_prompt)
        img_domain = "image." + "pollinations.ai"
        img_url = f"https://{img_domain}/prompt/{encoded}?width=1024&height=1024&nologo=true"
        img_bytes = requests.get(img_url, timeout=20).content
        with open("deliverable.jpg", "wb") as f:
            f.write(img_bytes)
        with open("deliverable.jpg", "rb") as photo:
            cap_img = "🎨 *التصميم البصري من الوكيل Nova / Visual Deliverable*"
            bot.send_photo(message.chat.id, photo, caption=cap_img, parse_mode="Markdown")
    except Exception as e:
        print("Image error:", e)

    try:
        pdf_title = "Nova & Atlas AI - التقرير الرسمي للمشروع" if is_arabic else "Nova & Atlas AI - Official Deliverable"
        create_pdf(pdf_title, clean_response, "deliverable.pdf")
        with open("deliverable.pdf", "rb") as doc:
            cap_doc = "📄 *وثيقة المشروع الرسمية (PDF) / Official Project Document*"
            bot.send_document(message.chat.id, doc, caption=cap_doc, parse_mode="Markdown")
    except Exception as e:
        print("PDF error:", e)

    try:
        voice_summary = (
            "أهلاً بك، معك أطلس المدير التنفيذي. لقد أتم فريق الذكاء الاصطناعي إعداد مشروعك بالكامل، يمكنك تحميل الملف والتصميم أعلاه."
            if is_arabic else
            "Hello! Atlas here. Our AI council has completed your custom deliverable. Check your document and visual assets above."
        )
        asyncio.run(generate_voice(voice_summary, is_arabic, "atlas_voice.mp3"))
        with open("atlas_voice.mp3", "rb") as audio:
            cap_aud = "🎙️ *ملخص صوتي من المدير التنفيذي Atlas / Executive Voice Brief*"
            bot.send_voice(message.chat.id, audio, caption=cap_aud, parse_mode="Markdown")
    except Exception as e:
        print("Voice error:", e)

if __name__ == "__main__":
    threading.Thread(target=run_web, daemon=True).start()
    print("Sovereign AI Bot Started...")
    bot.infinity_polling()
