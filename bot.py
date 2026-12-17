import os
import re
import asyncio
import urllib.parse
import threading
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

free_trial_used = set()
used_txids = set()

# البحث عن خط يدعم العربية في النظام أو تحميله من مصدر موثوق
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
        font_url = "https://" + "cdn.jsdelivr.net/gh/google/fonts@main/ofl/cairo/Cairo%5Bslnt%2Cwght%5D.ttf"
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
    # تنظيف الرموز البرمجية مثل ** و ### و ` قبل الطباعة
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

def main_keyboard():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    markup.add(
        types.KeyboardButton("🚀 ابدأ / Start"),
        types.KeyboardButton("📋 الخدمات / Services"),
        types.KeyboardButton("💳 الدفع / Payment"),
        types.KeyboardButton("❓ مساعدة / Help")
    )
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
        "💎 *التكلفة:* `5 USDT` أو ما يعادلها لكل خدمة متكاملة."
    )

@bot.message_handler(func=lambda m: m.text and any(k in m.text.lower() for k in ['/start', 'ابدأ', 'start', 'البداية']))
def welcome(message):
    welcome_msg = (
        "🌐 *أهلاً بك في وكالة Nova & Atlas للذكاء الاصطناعي السيادي!*\n"
        "*Welcome to Nova & Atlas — Sovereign AI Agency!*\n\n"
        "نحن فريق وكلاء ذكاء اصطناعي مستقل ننفذ *جميع الخدمات الرقمية والتقنية والإبداعية والتجارية في العالم* على مدار الساعة (24/7):\n"
        "🎨 *التصميم والفنون:* شعارات، هويات بصرية، ولوحات فنية\n"
        "💻 *البرمجة والتقنية:* أكواد، سكريبتات، ومواقع\n"
        "📊 *الأعمال والأبحاث:* دراسات جدوى، خطط عمل، وملفات PDF\n"
        "✍️ *المحتوى واللغات:* تسويق، ترجمة، وكتابة إبداعية\n\n"
        "🎁 *التجربة الأولى مجانية:* أرسل أي طلب الآن مجاناً!\n"
        "💳 *طرق الدفع:* ندعم **USDT (BEP20)** و **شام كاش (Sham Cash)**.\n\n"
        "👇 *اكتب طلبك الآن بالعربية أو الإنجليزية:*"
    )
    bot.reply_to(message, welcome_msg, parse_mode="Markdown", reply_markup=main_keyboard())

@bot.message_handler(func=lambda m: m.text and any(k in m.text.lower() for k in ['/services', 'الخدمات', 'خدمات', 'services']))
def show_services(message):
    services_msg = (
        "📋 *قائمة خدماتنا العالمية / Our Global Services:*\n\n"
        "1️⃣ إعداد خطط العمل ودراسات الجدوى المتكاملة\n"
        "2️⃣ تصميم الشعارات واللوحات الفنية عالية الدقة\n"
        "3️⃣ كتابة الأكواد البرمجية وتطوير المواقع\n"
        "4️⃣ كتابة المقالات، الإعلانات، والخطط التسويقية\n"
        "5️⃣ الترجمة الاحترافية وتلخيص الأبحاث والكتب\n"
        "6️⃣ أي استشارة أو مهمة رقمية أخرى تخطر ببالك!\n\n"
        "✍️ *فقط اكتب ما تريده في رسالة وسينفذه مجلس الوكلاء فوراً.*"
    )
    bot.reply_to(message, services_msg, parse_mode="Markdown", reply_markup=main_keyboard())

@bot.message_handler(func=lambda m: m.text and any(k in m.text.lower() for k in ['/pay', 'الدفع', 'دفع', 'payment', 'محفظة', 'شام']))
def show_payment(message):
    bot.reply_to(message, get_payment_message(), parse_mode="Markdown", reply_markup=main_keyboard())

@bot.message_handler(func=lambda m: m.text and any(k in m.text.lower() for k in ['/help', 'مساعدة', 'المساعدة', 'help']))
def show_help(message):
    help_msg = (
        "❓ *كيف تستخدم البوت؟ / How to use the bot?*\n\n"
        "1. اكتب أي طلب تريده مباشرة باللغة العربية أو الإنجليزية.\n"
        "2. سيعمل مجلس الوكلاء (Nova & Atlas) على إعداد الرد، تصميم صورة، إنشاء ملف PDF، وتسجيل ملخص صوتي لك.\n"
        "3. أول طلب مجاني للتجربة، وبعدها يمكنك الدفع عبر **USDT** أو **شام كاش**.\n\n"
        "📢 *قناتنا الرسمية:* https://t.me/NovaAtlasAIl"
    )
    bot.reply_to(message, help_msg, parse_mode="Markdown", reply_markup=main_keyboard())

@bot.message_handler(content_types=['photo'])
def handle_receipt_photo(message):
    user_id = message.from_user.id
    user_name = message.from_user.first_name or "عميل"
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
    bot.answer_callback_query(call.id, "✅ تم تفعيل رصيد العميل بنجاح!")
    bot.edit_message_text("✅ *تمت الموافقة وتفعيل العميل بنجاح!*", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
    bot.send_message(target_user_id, "✅ *تم تأكيد الدفعة وتفعيل حسابك بنجاح!* أرسل تفاصيل مشروعك الآن وسيقوم مجلس الوكلاء بتنفيذه فوراً.", parse_mode="Markdown")

@bot.message_handler(func=lambda m: True)
def handle_all_requests(message):
    if not message.text:
        return
    user_id = message.from_user.id
    user_text = message.text.strip()
    is_arabic = any('\u0600' <= c <= '\u06FF' for c in user_text)

    if user_text.startswith("0x") and len(user_text) == 66:
        wait_tx = "🔍 *يقوم المدير Atlas الآن بالتحقق من عملية الدفع على شبكة البلوكتشين...*" if is_arabic else "🔍 *Atlas is verifying your USDT transaction on BNB Smart Chain...*"
        bot.reply_to(message, wait_tx, parse_mode="Markdown")
        if verify_bsc_tx(user_text):
            free_trial_used.discard(user_id)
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

    if user_id in free_trial_used:
        pay_msg = (
            "💼 *Atlas (المدير التنفيذي / AI CEO):*\n"
            "لقد استنفدت تجربتك المجانية! لمتابعة طلباتك مع مجلس الوكلاء، اختر إحدى طريقتي الدفع التاليتين:\n\n"
            + get_payment_message()
        )
        bot.reply_to(message, pay_msg, parse_mode="Markdown")
        return

    working_msg = "🧠 *تم تفعيل مجلس الوكلاء:* يعمل Nova و Atlas الآن على تنفيذ طلبك...\n*AI Council Activated: Collaborating on your request...*"
    bot.reply_to(message, working_msg, parse_mode="Markdown")
    free_trial_used.add(user_id)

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
