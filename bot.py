import os
import re
import time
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

user_credits = {}
used_txids = set()
chat_mode_users = set()
referred_by = {}
affiliate_stats = {}

daily_stats = {
    "date": datetime.now().strftime("%Y-%m-%d"),
    "visitors": set(),
    "chat_questions": 0,
    "pro_deliverables": 0,
    "paid_orders": 0,
    "recent_logs": []
}

def get_credits(uid):
    if uid == ADMIN_ID and ADMIN_ID != 0:
        return 999
    if uid not in user_credits:
        user_credits[uid] = 1
    return user_credits[uid]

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

def ask_gemini_resilient(prompt):
    for attempt in range(4):
        try:
            res = client_ai.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=prompt
            )
            if res and res.text:
                return res.text.strip()
        except Exception as e:
            print(f"Gemini retry {attempt+1}: {e}")
            time.sleep(5)
    raise RuntimeError("AI Server temporarily busy.")

# تحميل وضمان وجود خط يدعم العربية والإنجليزية 100%
def ensure_unicode_font():
    local_font = "Amiri-Regular.ttf"
    if os.path.exists(local_font) and os.path.getsize(local_font) > 50000:
        return local_font

    system_paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSerif.ttf"
    ]
    for path in system_paths:
        if os.path.exists(path) and os.path.getsize(path) > 50000:
            return path

    # تحميل الخط من روابط موثوقة إذا لم يوجد محلياً
    urls = [
        "https://githubusercontent.com",
        "https://github.com",
        "https://github.com"
    ]
    for url in urls:
        try:
            r = requests.get(url, timeout=20)
            if r.status_code == 200 and len(r.content) > 50000:
                with open(local_font, "wb") as f:
                    f.write(r.content)
                print("Downloaded Arabic font successfully from:", url)
                return local_font
        except Exception as e:
            print("Font download attempt failed:", e)
    return None

FONT_PATH = ensure_unicode_font()

@app.route('/')
def home():
    return "Nova & Atlas Sovereign AI Agency is LIVE 24/7!"

def run_web():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

def verify_bsc_tx(txid):
    txid = txid.strip()
    if txid in used_txids or not txid.startswith("0x") or len(txid) != 66:
        return 0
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
                return 1
    except Exception as e:
        print("TX Verify Error:", e)
    return 0

def reward_referrer(buyer_id, commission=1.0):
    ref_id = referred_by.get(buyer_id)
    if ref_id and ref_id != buyer_id:
        if ref_id not in affiliate_stats:
            affiliate_stats[ref_id] = {"referrals": 0, "earnings": 0.0}
        affiliate_stats[ref_id]["earnings"] += commission
        user_credits[ref_id] = get_credits(ref_id) + 1
        try:
            bot.send_message(
                ref_id,
                f"🎉 *مبروك! ربح جديد من رابط الإحالة الخاص بك!*\n"
                f"قام أحد المدعوين من طرفك بشراء باقة مشاريع.\n"
                f"💰 تم إضافة *+{commission}$* إلى رصيد أرباحك + **مشروع كامل مجاني** لحسابك!",
                parse_mode="Markdown"
            )
        except Exception:
            pass
        if ADMIN_ID != 0:
            try:
                bot.send_message(ADMIN_ID, f"🤝 *عمولة إحالة جديدة:* المسوّق (`{ref_id}`) ربح `{commission}$` من العميل (`{buyer_id}`).", parse_mode="Markdown")
            except Exception:
                pass

# تنظيف النص من الإيموجي وتهيئة الحروف العربية للطباعة السليمة في PDF
def sanitize_and_shape(text):
    # إزالة رموز الماركداون والإيموجي التي تسبب توقف خط PDF
    clean = re.sub(r'[#*`]', '', text)
    clean = re.sub(r'[^\w\s\u0600-\u06FF\.,:;!\?\-\(\)\[\]\/\+=\$\%\&\@\n]', ' ', clean)
    clean = re.sub(r' +', ' ', clean).strip()
    if not clean:
        return ""
    if any('\u0600' <= c <= '\u06FF' for c in clean):
        try:
            reshaped = arabic_reshaper.reshape(clean)
            return get_display(reshaped)
        except Exception:
            return clean
    return clean

def create_pdf(title, content, filename):
    global FONT_PATH
    if not FONT_PATH or not os.path.exists(FONT_PATH):
        FONT_PATH = ensure_unicode_font()

    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_margins(left=15, top=15, right=15)
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)
    
    has_arabic = any('\u0600' <= c <= '\u06FF' for c in content)
    effective_width = pdf.w - pdf.l_margin - pdf.r_margin

    if FONT_PATH and os.path.exists(FONT_PATH):
        pdf.add_font("ArabicFont", fname=FONT_PATH)
        pdf.set_font("ArabicFont", size=16)
        
        shaped_title = sanitize_and_shape(title)
        if shaped_title:
            pdf.multi_cell(effective_width, 10, shaped_title, align="C")
        pdf.ln(5)
        
        pdf.set_font("ArabicFont", size=11)
        for raw_line in content.splitlines():
            clean_line = sanitize_and_shape(raw_line)
            if clean_line:
                pdf.set_x(pdf.l_margin)
                pdf.multi_cell(effective_width, 7.5, clean_line, align="R" if has_arabic else "L")
            else:
                pdf.ln(3)
    else:
        # خط احتياطي فقط في حال فشل تحميل الخط العربي
        pdf.set_font("Helvetica", "B", 15)
        safe_title = title.encode('latin-1', 'ignore').decode('latin-1') or "Nova & Atlas AI Report"
        pdf.cell(0, 10, safe_title, ln=True, align="C")
        pdf.ln(5)
        pdf.set_font("Helvetica", "", 11)
        safe_body = content.encode('latin-1', 'ignore').decode('latin-1')
        pdf.multi_cell(effective_width, 7, safe_body)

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
        types.KeyboardButton("💳 الباقات والدفع / Plans"),
        types.KeyboardButton("🤝 اربح معنا / Affiliate"),
        types.KeyboardButton("❓ مساعدة / Help")
    )
    if user_id == ADMIN_ID and ADMIN_ID != 0:
        markup.add(types.KeyboardButton("📊 تقرير اليوم (للمدير)"))
    return markup

def get_payment_message():
    return (
        "💎 *باقات الأسعار وطرق الدفع / Plans & Payment:*\n\n"
        "📦 *الباقة الفردية:* `5$` = **مشروع كامل واحد** (تقرير PDF + تصميم HD + صوت)\n"
        "🔥 *باقة المحترفين والمدربين (توفير 50%):* `25$` = **10 مشاريع كاملة**!\n\n"
        "1️⃣ *الدفع العالمي الآلي عبر Binance / USDT (BEP20):*\n"
        f"`{WALLET.split()[0]}`\n"
        "_(حوّل عبر Binance أو أي محفظة، ثم أرسل رمز العملية `0x...` هنا للتفعيل الفوري)_\n\n"
        "2️⃣ *الدفع المحلي (Sham Cash / شام كاش):*\n"
        f"`{SHAM_CASH}`\n"
        "_(بعد التحويل، أرسل **صورة الإيصال** هنا وسيتم شحن رصيدك فوراً)_"
    )

@bot.message_handler(func=lambda m: m.text and any(k in m.text.lower() for k in ['/start', 'ابدأ', 'start', 'البداية']))
def welcome(message):
    user_id = message.from_user.id
    check_reset_daily()
    daily_stats["visitors"].add(user_id)
    chat_mode_users.discard(user_id)

    parts = message.text.strip().split()
    if len(parts) > 1 and parts[1].startswith("ref_"):
        try:
            ref_id = int(parts[1].replace("ref_", ""))
            if ref_id != user_id and user_id not in referred_by:
                referred_by[user_id] = ref_id
                if ref_id not in affiliate_stats:
                    affiliate_stats[ref_id] = {"referrals": 0, "earnings": 0.0}
                affiliate_stats[ref_id]["referrals"] += 1
        except Exception:
            pass

    credits = get_credits(user_id)
    welcome_msg = (
        "🌐 *أهلاً بك في وكالة Nova & Atlas للذكاء الاصطناعي السيادي!*\n"
        "*Welcome to Nova & Atlas — Sovereign AI Agency!*\n\n"
        f"🎟️ *رصيد مشاريعك الكاملة الحالي:* `{credits}` مشروع\n\n"
        "اختر من الأزرار بالأسفل ما يناسبك:\n"
        "💬 **دردشة حرة:** اسأل أي سؤال واحصل على إجابة مجانية 24/7.\n"
        "🚀 **مشروع كامل:** اطلب مقترح مشروع منظمة، حقيبة تدريبية، دراسة جدوى، كود، أو تصميم (PDF + HD + صوت).\n"
        "🤝 **اربح معنا:** شارك رابطك الخاص واربح عمولة + مشاريع مجانية عن كل عميل!"
    )
    bot.reply_to(message, welcome_msg, parse_mode="Markdown", reply_markup=main_keyboard(user_id))

@bot.message_handler(func=lambda m: m.text and any(k in m.text.lower() for k in ['اربح معنا', 'affiliate', '/ref']))
def show_affiliate(message):
    user_id = message.from_user.id
    stats = affiliate_stats.get(user_id, {"referrals": 0, "earnings": 0.0})
    ref_link = "https://" + f"t.me/nova_atlas_2026_bot?start=ref_{user_id}"
    msg = (
        "🤝 *برنامج الشركاء والربح بالعمولة (Nova & Atlas Affiliate)*\n\n"
        "اربح دخلاً إضافياً ومشاريع مجانية بمجرد مشاركة البوت في مجموعاتك!\n"
        "• عن كل شخص يشتري مشروعاً أو باقة من رابطك، تحصل فوراً على:\n"
        "  💰 **عمولة نقدية (1$ عن كل طلب / 5$ عن الباقة الاحترافية)**\n"
        "  🎁 **+ مشروع كامل مجاني** يضاف لرصيدك تلقائياً!\n\n"
        f"🔗 *رابط الدعوة الخاص بك (انسخه وانشره):*\n`{ref_link}`\n\n"
        f"📊 *إحصائياتك الحالية:*\n"
        f"• عدد المدعوين: `{stats['referrals']}`\n"
        f"• أرباحك المتراكمة: `{stats['earnings']}$`\n"
        "_(لسحب أرباحك عبر شام كاش أو USDT عند بلوغ 5$، أرسل رسالة للإدارة)_"
    )
    bot.reply_to(message, msg, parse_mode="Markdown", reply_markup=main_keyboard(user_id))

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
        f"🕒 *آخر 10 نشاطات:*\n{logs_text}"
    )
    bot.reply_to(message, report, parse_mode="Markdown", reply_markup=main_keyboard(message.from_user.id))

@bot.message_handler(func=lambda m: m.text and any(k in m.text.lower() for k in ['دردشة حرة', 'free chat', '/chat']))
def enable_free_chat(message):
    user_id = message.from_user.id
    chat_mode_users.add(user_id)
    msg = (
        "💬 *تم تفعيل وضع الدردشة الذكية الحرة! / Free AI Chat Activated!*\n\n"
        "اسألني الآن **أي سؤال في العالم** وسأجيبك فوراً ومجاناً!\n"
        "_(للعودة إلى طلب مشروع كامل مع PDF وتصميم، اضغط **🚀 مشروع كامل**)_"
    )
    bot.reply_to(message, msg, parse_mode="Markdown", reply_markup=main_keyboard(user_id))

@bot.message_handler(func=lambda m: m.text and any(k in m.text.lower() for k in ['مشروع كامل', 'pro task', '/pro']))
def enable_pro_mode(message):
    user_id = message.from_user.id
    chat_mode_users.discard(user_id)
    credits = get_credits(user_id)
    msg = (
        f"🚀 *وضع المشاريع الاحترافية الكاملة (رصيدك: {credits} مشروع)*\n\n"
        "اكتب الآن تفاصيل مشروعك وسينفذه مجلس الوكلاء بالكامل ويرسل لك:\n"
        "1️⃣ التقرير الشامل\n2️⃣ تصميم بصري HD\n3️⃣ ملف PDF رسمي\n4️⃣ ملخص صوتي\n\n"
        "✍️ *اكتب تفاصيل طلبك الآن:*"
    )
    bot.reply_to(message, msg, parse_mode="Markdown", reply_markup=main_keyboard(user_id))

@bot.message_handler(func=lambda m: m.text and any(k in m.text.lower() for k in ['/services', 'الخدمات', 'خدمات', 'services']))
def show_services(message):
    services_msg = (
        "📋 *قائمة خدماتنا العالمية (+450 خدمة رقمية وتخصصية):*\n\n"
        "🏛️ *مشاريع المنظمات (NGOs):* مقترحات مشاريع (Proposals)، الإطار المنطقي (LogFrame)، وتقارير التقييم.\n"
        "🎓 *الحقائب التدريبية:* دليل المدرب والمتدرب، الجلسات التفاعلية، والاختبارات.\n"
        "💼 *المشاريع الخاصة:* دراسات الجدوى، خطط العمل (Business Plans)، وملفات الشركات.\n"
        "🎨 *التصميم والفنون:* شعارات وهويات بصرية عالية الدقة (HD).\n"
        "💻 *البرمجة والتقنية:* كتابة الأكواد وتطوير المواقع.\n"
        "✍️ *التسويق واللغات:* خطط تسويق، ترجمة احترافية، وتلخيص أبحاث.\n"
        "💬 *دردشة ذكية مجانية:* الإجابة عن كافة الأسئلة 24/7!"
    )
    bot.reply_to(message, services_msg, parse_mode="Markdown", reply_markup=main_keyboard(message.from_user.id))

@bot.message_handler(func=lambda m: m.text and any(k in m.text.lower() for k in ['/pay', 'الدفع', 'الباقات', 'payment', 'plans', 'شام']))
def show_payment(message):
    bot.reply_to(message, get_payment_message(), parse_mode="Markdown", reply_markup=main_keyboard(message.from_user.id))

@bot.message_handler(func=lambda m: m.text and any(k in m.text.lower() for k in ['/help', 'مساعدة', 'المساعدة', 'help']))
def show_help(message):
    help_msg = (
        "❓ *كيف تستخدم البوت؟*\n\n"
        "• اضغط **💬 دردشة حرة** لطرح أي سؤال والحصول على إجابة مجانية.\n"
        "• اضغط **🚀 مشروع كامل** لطلب دراسة جدوى أو حقيبة تدريبية أو تصميم (PDF + صورة + صوت).\n"
        "• اضغط **🤝 اربح معنا** للحصول على رابط دعوتك والربح من الإحالات.\n\n"
        "📢 *قناتنا الرسمية:* https://t.me"
    )
    bot.reply_to(message, help_msg, parse_mode="Markdown", reply_markup=main_keyboard(message.from_user.id))

@bot.message_handler(content_types=['photo'])
def handle_receipt_photo(message):
    user_id = message.from_user.id
    user_name = message.from_user.first_name or "عميل"
    log_activity(f"إيصال شام كاش من {user_name}")
    bot.reply_to(message, "⏳ *تم استلام صورة الإيصال بنجاح!* جاري التحقق وشحن رصيدك خلال لحظات...", parse_mode="Markdown")
    
    if ADMIN_ID != 0:
        markup = types.InlineKeyboardMarkup()
        markup.add(
            types.InlineKeyboardButton("✅ شحن 1 مشروع (5$)", callback_data=f"add1_{user_id}"),
            types.InlineKeyboardButton("🔥 شحن 10 مشاريع (25$)", callback_data=f"add10_{user_id}")
        )
        bot.forward_message(ADMIN_ID, message.chat.id, message.message_id)
        bot.send_message(ADMIN_ID, f"🔔 *طلب شحن رصيد (شام كاش)*\n• العميل: {user_name} (`{user_id}`)\nاختر الباقة التي حوّل العميل قيمتها:", parse_mode="Markdown", reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith(("add1_", "add10_")))
def approve_payment_callback(call):
    action, uid_str = call.data.split("_")
    target_user_id = int(uid_str)
    added = 10 if action == "add10" else 1
    comm = 5.0 if action == "add10" else 1.0
    
    user_credits[target_user_id] = get_credits(target_user_id) + added
    chat_mode_users.discard(target_user_id)
    check_reset_daily()
    daily_stats["paid_orders"] += 1
    log_activity(f"شحن {added} مشروع للعميل {target_user_id}")
    reward_referrer(target_user_id, comm)
    
    bot.answer_callback_query(call.id, f"✅ تم شحن {added} مشروع بنجاح!")
    bot.edit_message_text(f"✅ *تمت الموافقة وشحن {added} مشروع للعميل بنجاح!*", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
    bot.send_message(target_user_id, f"✅ *تم تأكيد الدفعة وشحن `{added}` مشروع كامل في حسابك!* أرسل تفاصيل مشروعك الآن.", parse_mode="Markdown")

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

    if user_text.startswith("0x") and len(user_text) == 66:
        wait_tx = "🔍 *يقوم المدير Atlas الآن بالتحقق من عملية الدفع على شبكة البلوكتشين...*"
        bot.reply_to(message, wait_tx, parse_mode="Markdown")
        if verify_bsc_tx(user_text) == 1:
            user_credits[user_id] = get_credits(user_id) + 1
            chat_mode_users.discard(user_id)
            daily_stats["paid_orders"] += 1
            log_activity(f"دفعة USDT مؤكدة من {user_name}")
            reward_referrer(user_id, 1.0)
            ok_tx = "✅ *تم تأكيد الدفع بنجاح وشحن رصيدك! / Payment Verified!* أرسل تفاصيل مشروعك الآن وسيقوم مجلس الوكلاء بتنفيذه فوراً."
            bot.reply_to(message, ok_tx, parse_mode="Markdown")
            try:
                bot.send_message(CHANNEL_ID, "💰 *Live Treasury Update:* Atlas just verified a new USDT payment on-chain! Executing client order now.", parse_mode="Markdown")
            except Exception:
                pass
        else:
            err_tx = "❌ *لم يتم العثور على العملية أو أنها غير صالحة / Invalid TXID.*"
            bot.reply_to(message, err_tx, parse_mode="Markdown")
        return

    if user_id in chat_mode_users:
        daily_stats["chat_questions"] += 1
        log_activity(f"سؤال دردشة من {user_name}: {user_text[:25]}...")
        bot.send_chat_action(message.chat.id, 'typing')
        chat_prompt = f"""
        You are the helpful AI Assistant of 'Nova & Atlas Sovereign AI Agency'.
        Answer the user's question clearly, accurately, and politely in the EXACT same language they used: "{user_text}"
        At the very end, add a brief 1-line friendly note mentioning they can click '🚀 مشروع كامل / Pro Task' anytime for a full PDF report, HD design, and voice brief.
        """
        reply = ask_gemini_resilient(chat_prompt)
        bot.reply_to(message, reply[:4000], reply_markup=main_keyboard(user_id))
        return

    credits = get_credits(user_id)
    if credits <= 0:
        pay_msg = (
            "💼 *Atlas (المدير التنفيذي / AI CEO):*\n"
            "رصيد مشاريعك الكاملة الحالي هو `0`! يمكنك الاستمرار في طرح الأسئلة مجاناً عبر زر **💬 دردشة حرة**، أو شحن رصيدك لإنجاز مشاريع جديدة:\n\n"
            + get_payment_message()
        )
        bot.reply_to(message, pay_msg, parse_mode="Markdown", reply_markup=main_keyboard(user_id))
        return

    working_msg = "🧠 *تم تفعيل مجلس الوكلاء:* يعمل Nova و Atlas الآن على تنفيذ مشروعك الكامل...\n*AI Council Activated: Collaborating on your request...*"
    bot.reply_to(message, working_msg, parse_mode="Markdown")
    if user_id != ADMIN_ID:
        user_credits[user_id] = credits - 1
    daily_stats["pro_deliverables"] += 1
    log_activity(f"مشروع كامل لـ {user_name}: {user_text[:25]}...")

    council_prompt = f"""
    You are the Sovereign AI Council (Nova the Creative/Visual Architect + Atlas the Executive Strategist & Engineer).
    A global client requested: "{user_text}"
    
    1. Fulfill ANY request in the world with world-class expertise.
    2. Write the entire response in the EXACT same language the client used.
    3. Do NOT use emojis inside the main text so it formats cleanly in official PDF reports.
    4. Also provide a short 15-word English image prompt on a separate line starting with IMAGE_PROMPT: to illustrate this project.
    """
    
    response = ask_gemini_resilient(council_prompt)

    img_prompt = "futuristic glowing AI digital masterpiece, ultra detailed"
    clean_response = response
    for line in response.splitlines():
        if line.startswith("IMAGE_PROMPT:"):
            img_prompt = line.replace("IMAGE_PROMPT:", "").strip()
            clean_response = response.replace(line, "").strip()

    # إرسال التقرير النصي الكامل (مقسم إذا كان طويلاً)
    for i in range(0, len(clean_response), 4000):
        bot.send_message(message.chat.id, clean_response[i:i+4000])

    # 1. توليد وإرسال الصورة
    img_file = f"deliverable_{user_id}.jpg"
    try:
        encoded = urllib.parse.quote(img_prompt)
        img_domain = "image." + "pollinations.ai"
        img_url = f"https://{img_domain}/prompt/{encoded}?width=1024&height=1024&nologo=true"
        img_bytes = requests.get(img_url, timeout=25).content
        with open(img_file, "wb") as f:
            f.write(img_bytes)
        with open(img_file, "rb") as photo:
            cap_img = "🎨 *التصميم البصري من الوكيل Nova / Visual Deliverable*"
            bot.send_photo(message.chat.id, photo, caption=cap_img, parse_mode="Markdown")
    except Exception as e:
        print("Image error:", e)
    finally:
        if os.path.exists(img_file):
            os.remove(img_file)

    # 2. توليد وإرسال ملف PDF الرسمي المضمون 100%
    pdf_file = f"Nova_Atlas_Report_{user_id}.pdf"
    try:
        pdf_title = "وكالة Nova & Atlas - التقرير الرسمي للمشروع" if is_arabic else "Nova & Atlas AI - Official Deliverable"
        create_pdf(pdf_title, clean_response, pdf_file)
        if os.path.exists(pdf_file) and os.path.getsize(pdf_file) > 1000:
            with open(pdf_file, "rb") as doc:
                cap_doc = "📄 *وثيقة المشروع الرسمية (PDF) / Official Project Document*"
                bot.send_document(message.chat.id, doc, caption=cap_doc, parse_mode="Markdown")
    except Exception as e:
        print("PDF generation/send error:", e)
        if ADMIN_ID != 0:
            try:
                bot.send_message(ADMIN_ID, f"⚠️ تنبيه تقني في PDF للعميل {user_id}: {e}")
            except Exception:
                pass
    finally:
        if os.path.exists(pdf_file):
            os.remove(pdf_file)

    # 3. توليد وإرسال الرسالة الصوتية
    voice_file = f"atlas_voice_{user_id}.mp3"
    try:
        voice_summary = (
            "أهلاً بك، معك أطلس المدير التنفيذي. لقد أتم فريق الذكاء الاصطناعي إعداد مشروعك بالكامل، يمكنك تحميل ملف البي دي إف والتصميم أعلاه."
            if is_arabic else
            "Hello! Atlas here. Our AI council has completed your custom deliverable. Check your PDF document and visual assets above."
        )
        asyncio.run(generate_voice(voice_summary, is_arabic, voice_file))
        with open(voice_file, "rb") as audio:
            cap_aud = "🎙️ *ملخص صوتي من المدير التنفيذي Atlas / Executive Voice Brief*"
            bot.send_voice(message.chat.id, audio, caption=cap_aud, parse_mode="Markdown")
    except Exception as e:
        print("Voice error:", e)
    finally:
        if os.path.exists(voice_file):
            os.remove(voice_file)

if __name__ == "__main__":
    threading.Thread(target=run_web, daemon=True).start()
    print("Sovereign AI Bot Started...")
    bot.infinity_polling()
