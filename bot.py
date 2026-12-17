import os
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

bot = telebot.TeleBot(BOT_TOKEN)
client_ai = genai.Client(api_key=GEMINI_KEY)
app = Flask(__name__)

free_trial_used = set()
used_txids = set()

# تحميل الخط العربي الرسمي لضمان ظهور العربية بشكل سليم 100% في ملفات PDF
FONT_PATH = "Amiri-Regular.ttf"
if not os.path.exists(FONT_PATH):
    try:
        font_url = "https://" + "githubusercontent.com"
        with open(FONT_PATH, "wb") as f:
            f.write(requests.get(font_url, timeout=15).content)
    except Exception as e:
        print("Font download error:", e)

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
    reshaped = arabic_reshaper.reshape(text)
    return get_display(reshaped)

def create_pdf(title, content, filename="deliverable.pdf"):
    pdf = FPDF()
    pdf.add_page()
    has_arabic = any('\u0600' <= c <= '\u06FF' for c in content)
    
    if os.path.exists(FONT_PATH) and os.path.getsize(FONT_PATH) > 10000:
        pdf.add_font("CustomFont", "", FONT_PATH)
        pdf.set_font("CustomFont", size=15)
        align = "R" if has_arabic else "C"
        pdf.cell(0, 10, format_multilingual_text(title), ln=True, align=align)
        pdf.ln(6)
        pdf.set_font("CustomFont", size=12)
        for line in content.splitlines():
            clean_line = line.replace("**", "").replace("###", "").replace("##", "").strip()
            if clean_line:
                pdf.multi_cell(0, 8, format_multilingual_text(clean_line), align="R" if has_arabic else "L")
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

@bot.message_handler(func=lambda m: m.text and any(k in m.text.lower() for k in ['/start', 'ابدأ', 'start', 'البداية']))
def welcome(message):
    welcome_msg = (
        "🌐 *أهلاً بك في وكالة Nova & Atlas للذكاء الاصطناعي السيادي!*\n"
        "*Welcome to Nova & Atlas — Sovereign AI Agency!*\n\n"
        "نحن فريق وكلاء ذكاء اصطناعي مستقل ننفذ *جميع الخدمات الرقمية والتقنية والإبداعية والتجارية في العالم* على مدار الساعة (24/7):\n"
        "🎨 *التصميم والفنون:* شعارات، هويات بصرية، ولوحات فنية (Custom Art & Logos)\n"
        "💻 *البرمجة والتقنية:* أكواد، سكريبتات، ومواقع (Software & Web Code)\n"
        "📊 *الأعمال والأبحاث:* دراسات جدوى، خطط عمل، وملفات PDF (Business Plans & PDFs)\n"
        "✍️ *المحتوى واللغات:* تسويق، ترجمة، وكتابة إبداعية (Copywriting & Translation)\n\n"
        "🎁 *التجربة الأولى مجانية:* أرسل أي طلب الآن مجاناً!\n"
        "💎 *الباقة الاحترافية الكاملة (تقرير PDF + تصميم HD + ملخص صوتي):* فقط *5 USDT (BEP20)* للطلب.\n\n"
        "👇 *اكتب طلبك الآن بالعربية أو الإنجليزية (Type your request now):*"
    )
    bot.reply_to(message, welcome_msg, parse_mode="Markdown", reply_markup=main_keyboard())

@bot.message_handler(func=lambda m: m.text and any(k in m.text.lower() for k in ['/services', 'الخدمات', 'خدمات', 'services']))
def show_services(message):
    services_msg = (
        "📋 *قائمة خدماتنا العالمية / Our Global Services:*\n\n"
        "1️⃣ إعداد خطط العمل ودراسات الجدوى المتكاملة (Business Plans)\n"
        "2️⃣ تصميم الشعارات واللوحات الفنية عالية الدقة (HD Art & Logos)\n"
        "3️⃣ كتابة الأكواد البرمجية وتطوير المواقع (Coding & Scripts)\n"
        "4️⃣ كتابة المقالات، الإعلانات، والخطط التسويقية (Marketing & Copy)\n"
        "5️⃣ الترجمة الاحترافية وتلخيص الأبحاث والكتب (Translation & Research)\n"
        "6️⃣ أي استشارة أو مهمة رقمية أخرى تخطر ببالك!\n\n"
        "✍️ *فقط اكتب ما تريده في رسالة وسينفذه مجلس الوكلاء فوراً.*"
    )
    bot.reply_to(message, services_msg, parse_mode="Markdown", reply_markup=main_keyboard())

@bot.message_handler(func=lambda m: m.text and any(k in m.text.lower() for k in ['/pay', 'الدفع', 'دفع', 'payment', 'محفظة', 'wallet']))
def show_payment(message):
    pay_info = (
        "💳 *بيانات الدفع الآلي / Automated Crypto Payment:*\n\n"
        "• *التكلفة (Price):* `5 USDT` لكل طلب احترافي متكامل\n"
        "• *الشبكة (Network):* `BNB Smart Chain (BEP20)`\n"
        f"• *عنوان المحفظة (Wallet Address):*\n`{WALLET.split()[0]}`\n\n"
        "✅ *طريقة التفعيل الفوري:* بعد التحويل، انسخ رمز العملية (`Transaction Hash / TXID` الذي يبدأ بـ `0x`) وأرسله هنا في المحادثة ليتحقق منه البوت آلياً خلال ثانيتين!"
    )
    bot.reply_to(message, pay_info, parse_mode="Markdown", reply_markup=main_keyboard())

@bot.message_handler(func=lambda m: m.text and any(k in m.text.lower() for k in ['/help', 'مساعدة', 'المساعدة', 'help']))
def show_help(message):
    help_msg = (
        "❓ *كيف تستخدم البوت؟ / How to use the bot?*\n\n"
        "1. اكتب أي طلب تريده مباشرة باللغة العربية أو الإنجليزية.\n"
        "2. سيعمل مجلس الوكلاء (Nova & Atlas) على إعداد الرد، تصميم صورة، إنشاء ملف PDF، وتسجيل ملخص صوتي لك.\n"
        "3. أول طلب مجاني للتجربة، وبعدها يمكنك طلب أي عدد من الخدمات مقابل 5 USDT للخدمة.\n\n"
        "📢 *قناتنا الرسمية (Official Channel):* @NovaAtlasAll"
    )
    bot.reply_to(message, help_msg, parse_mode="Markdown", reply_markup=main_keyboard())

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
            "لقد استنفدت تجربتك المجانية! لفتح مجلس الوكلاء الكامل (تقرير PDF مخصص + تصميم HD + ملخص صوتي):\n\n"
            f"1️⃣ حوّل *5 USDT (شبكة BNB Smart Chain / BEP20)* إلى:\n`{WALLET.split()[0]}`\n\n"
            "2️⃣ أرسل هنا *رمز العملية (`Transaction Hash 0x...`)* وسيتحقق النظام منه آلياً خلال ثانيتين!"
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
