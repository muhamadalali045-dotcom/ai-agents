import os
import re
import time
import asyncio
import imaplib
import smtplib
import email
import urllib.parse
import threading
from datetime import datetime
from email.header import decode_header
from email.mime.text import MIMEText
import requests
from bs4 import BeautifulSoup
import telebot
from telebot import types
import edge_tts
import arabic_reshaper
from bidi.algorithm import get_display
from fpdf import FPDF
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from flask import Flask
from google import genai
from google.genai import types as genai_types

GEMINI_KEY = os.environ["GEMINI_API_KEY"]
BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
WALLET = os.environ["WALLET_ADDRESS"]
CHANNEL_ID = os.environ["TELEGRAM_CHAT_ID"]
SHAM_CASH = os.environ.get("SHAM_CASH_INFO", "تواصل مع الإدارة للحصول على رقم الحساب")
ADMIN_ID = int(os.environ.get("ADMIN_ID", "0"))
SENDER_EMAIL = os.environ.get("SENDER_EMAIL", "").strip()
SENDER_PASSWORD = os.environ.get("SENDER_PASSWORD", "").strip()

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

# ==========================================
# 1. الأدوات الذكية للوكيل المستقل
# ==========================================

def check_treasury_and_network() -> str:
    """يفحص حالة شبكة البلوكتشين (BNB Smart Chain) وعنوان خزينة الوكالة ويعيد تقريراً حياً."""
    try:
        rpc_url = "https://" + "bsc-dataseed.binance.org/"
        payload = {"jsonrpc": "2.0", "method": "eth_blockNumber", "params": [], "id": 1}
        res = requests.post(rpc_url, json=payload, timeout=8).json()
        block_hex = res.get("result", "0x0")
        block_num = int(block_hex, 16)
        clean_wallet = WALLET.split()[0]
        return f"شبكة BNB Smart Chain متصلة ونشطة (رقم الكتلة الحالي: {block_num}). عنوان خزينة الوكالة الرسمي: {clean_wallet}"
    except Exception as e:
        return f"حالة الشبكة: متصلة مع تأخير بسيط ({e})."

def get_live_crypto_price(symbol: str) -> str:
    """يجلب السعر اللحظي لأي عملة رقمية (مثل BTC, ETH, BNB, SOL) بالدولار."""
    try:
        pair = f"{symbol.strip().upper()}USDT"
        api_host = "api.binance" + ".com"
        url = "https://" + api_host + f"/api/v3/ticker/price?symbol={pair}"
        res = requests.get(url, timeout=8).json()
        if "price" in res:
            price = float(res["price"])
            return f"السعر الحي الحالي لعملة {symbol.upper()} هو: {price:,.2f} USDT"
        return f"لم يتم العثور على زوج تداول لـ {symbol}."
    except Exception as e:
        return f"تعذر جلب السعر الحي حالياً: {e}"

def audit_website_url(url: str) -> str:
    """يدخل إلى أي رابط موقع إلكتروني يرسله العميل، يحلل محتواه وعناوينه وهيكلته ويعيد تقريراً للتدقيق والتحسين."""
    try:
        if not url.startswith("http"):
            url = "https://" + url
        headers = {"User-Agent": "Mozilla/5.0 NovaAtlasAuditor/1.0"}
        r = requests.get(url, headers=headers, timeout=12)
        soup = BeautifulSoup(r.text, "html.parser")
        title = soup.title.string.strip() if soup.title and soup.title.string else "بدون عنوان"
        meta_desc = ""
        meta_tag = soup.find("meta", attrs={"name": "description"})
        if meta_tag and meta_tag.get("content"):
            meta_desc = meta_tag["content"].strip()
        headings = [h.get_text(strip=True) for h in soup.find_all(["h1", "h2"])[:8]]
        text_sample = " ".join(soup.get_text(" ", strip=True).split()[:250])
        return (
            f"نتائج فحص الموقع ({url}):\n"
            f"- عنوان الصفحة (Title): {title}\n"
            f"- الوصف التعريفي (Meta Description): {meta_desc or 'مفقود (يضعف الظهور في Google)'}\n"
            f"- العناوين الرئيسية: {', '.join(headings) or 'لا توجد عناوين H1/H2 واضحة'}\n"
            f"- مقتطف من المحتوى: {text_sample}"
        )
    except Exception as e:
        return f"تعذر الوصول إلى الرابط {url} للفحص: {e}"

def build_interactive_web_app(app_title: str, html_code: str) -> str:
    """ينشئ ملف تطبيق ويب تفاعلي جاهز للتشغيل (HTML/CSS/JS)."""
    try:
        safe_name = re.sub(r'[^a-zA-Z0-9_\-]', '_', app_title)[:25] or "NovaAtlas_App"
        filename = f"{safe_name}.html"
        with open(filename, "w", encoding="utf-8") as f:
            f.write(html_code)
        return f"FILE_CREATED:{filename}"
    except Exception as e:
        return f"فشل إنشاء التطبيق: {e}"

AGENT_TOOLS = [
    check_treasury_and_network,
    get_live_crypto_price,
    audit_website_url,
    build_interactive_web_app
]

# ==========================================
# 2. محرك الذكاء الاصطناعي
# ==========================================

def run_autonomous_council(prompt, allow_tools=True):
    models = ["gemini-2.5-flash", "gemini-3.5-flash-lite"]
    for model_name in models:
        for attempt in range(3):
            try:
                config = genai_types.GenerateContentConfig(
                    tools=AGENT_TOOLS if allow_tools else None,
                    temperature=0.7
                )
                response = client_ai.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=config
                )
                created_files = []
                
                if response.function_calls:
                    contents_history = [prompt, response.candidates[0].content]
                    for fc in response.function_calls:
                        fname = fc.name
                        fargs = fc.args or {}
                        if fname == "check_treasury_and_network":
                            result = check_treasury_and_network()
                        elif fname == "get_live_crypto_price":
                            result = get_live_crypto_price(**fargs)
                        elif fname == "audit_website_url":
                            result = audit_website_url(**fargs)
                        elif fname == "build_interactive_web_app":
                            result = build_interactive_web_app(**fargs)
                        else:
                            result = "Tool executed."

                        if isinstance(result, str) and result.startswith("FILE_CREATED:"):
                            created_files.append(result.split(":", 1)[1])
                            
                        contents_history.append(
                            genai_types.Part.from_function_response(
                                name=fname,
                                response={"result": result}
                            )
                        )
                    final_res = client_ai.models.generate_content(
                        model=model_name,
                        contents=contents_history
                    )
                    if final_res and final_res.text:
                        return final_res.text.strip(), created_files

                if response and response.text:
                    return response.text.strip(), created_files
            except Exception as e:
                print(f"Model {model_name} attempt {attempt+1} error: {e}")
                time.sleep(4)
    raise RuntimeError("AI Council temporarily busy.")

# ==========================================
# 3. مراقب البريد الوارد والرد التلقائي (IMAP)
# ==========================================

def email_auto_responder_loop():
    if not SENDER_EMAIL or not SENDER_PASSWORD:
        return
    imap_host = "imap.gmail" + ".com"
    smtp_host = "smtp.gmail" + ".com"
    bot_host = "t." + "me"
    bot_link = "https://" + bot_host + "/nova_atlas_2026_bot"

    while True:
        try:
            mail = imaplib.IMAP4_SSL(imap_host, 993)
            mail.login(SENDER_EMAIL, SENDER_PASSWORD)
            mail.select("inbox")

            status, messages = mail.search(None, "UNSEEN")
            email_ids = messages[0].split()

            for e_id in email_ids[-5:]:
                _, msg_data = mail.fetch(e_id, "(RFC822)")
                for response_part in msg_data:
                    if isinstance(response_part, tuple):
                        msg = email.message_from_bytes(response_part[1])
                        from_addr = email.utils.parseaddr(msg.get("From", ""))[1]
                        subj_raw, encoding = decode_header(msg.get("Subject", "No Subject"))[0]
                        subject = subj_raw.decode(encoding or "utf-8", errors="ignore") if isinstance(subj_raw, bytes) else str(subj_raw)

                        ignore_keywords = ["noreply", "no-reply", "mailer-daemon", "google", "github", "render", "binance", "facebook", "telegram"]
                        if not from_addr or any(k in from_addr.lower() for k in ignore_keywords) or from_addr.lower() == SENDER_EMAIL.lower():
                            continue

                        body = ""
                        if msg.is_multipart():
                            for part in msg.walk():
                                if part.get_content_type() == "text/plain":
                                    payload_bytes = part.get_payload(decode=True)
                                    if payload_bytes:
                                        body = payload_bytes.decode(errors="ignore")
                                    break
                        else:
                            payload_bytes = msg.get_payload(decode=True)
                            if payload_bytes:
                                body = payload_bytes.decode(errors="ignore")

                        reply_prompt = f"""
                        You are Atlas, Executive Director of 'Nova & Atlas Sovereign AI Agency'.
                        A potential client replied to our outreach email ({from_addr}): "{body[:800]}".
                        Write a persuasive reply in the EXACT same language, answering their message and guiding them to our Telegram AI Agency bot: {bot_link} (First full project is FREE! Extra projects $5 or $25/10 projects via Binance USDT or Sham Cash).
                        """
                        ai_reply, _ = run_autonomous_council(reply_prompt, allow_tools=False)

                        reply_msg = MIMEText(ai_reply, "plain", "utf-8")
                        reply_msg["From"] = f"Nova & Atlas AI Agency <{SENDER_EMAIL}>"
                        reply_msg["To"] = from_addr
                        reply_msg["Subject"] = f"Re: {subject}"

                        server = smtplib.SMTP_SSL(smtp_host, 465, timeout=20)
                        server.login(SENDER_EMAIL, SENDER_PASSWORD)
                        server.send_message(reply_msg)
                        server.quit()

                        log_activity(f"رد تلقائي على إيميل: {from_addr}")
                        if ADMIN_ID != 0:
                            alert = f"📩 رد جديد من عميل على الإيميل (تم الرد تلقائياً!):\n👤 {from_addr}\n💬 {body[:200]}\n🤖 رد Atlas: {ai_reply[:250]}"
                            bot.send_message(ADMIN_ID, alert)
            mail.logout()
        except Exception as e:
            print("IMAP Loop Error:", e)
        time.sleep(120)

# ==========================================
# 4. الدوال المساعدة وتوليد الملفات (PDF + PowerPoint + صوت)
# ==========================================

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

def ensure_unicode_font():
    system_paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf"
    ]
    for path in system_paths:
        if os.path.exists(path) and os.path.getsize(path) > 50000:
            return path
    return None

FONT_PATH = ensure_unicode_font()

@app.route('/')
def home():
    return "Nova & Atlas Autonomous AI Empire v2.1 is LIVE 24/7!"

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
            if clean_wallet in str(receipt.get("logs", "")).lower():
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
            bot.send_message(ref_id, f"🎉 *مبروك! ربح جديد (+{commission}$ + مشروع مجاني) من رابط الإحالة!*", parse_mode="Markdown")
        except Exception:
            pass

def sanitize_and_shape(text):
    clean = re.sub(r'[#*`]', '', text)
    clean = re.sub(r'[^\w\s\u0600-\u06FF\.,:;!\?\-\(\)\[\]\/\+=\$\%\&\@\n]', ' ', clean)
    clean = re.sub(r' +', ' ', clean).strip()
    if not clean:
        return ""
    if any('\u0600' <= c <= '\u06FF' for c in clean):
        try:
            return get_display(arabic_reshaper.reshape(clean))
        except Exception:
            return clean
    return clean

def create_pdf(title, content, filename):
    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_margins(15, 15, 15)
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)
    has_arabic = any('\u0600' <= c <= '\u06FF' for c in content)

    if FONT_PATH and os.path.exists(FONT_PATH):
        pdf.add_font("ArabicFont", fname=FONT_PATH)
        pdf.set_font("ArabicFont", size=16)
        shaped_title = sanitize_and_shape(title)
        if shaped_title:
            pdf.set_x(15)
            pdf.multi_cell(pdf.epw, 10, shaped_title, align="C", wrapmode="CHAR")
        pdf.ln(5)
        pdf.set_font("ArabicFont", size=11)
        for raw_line in content.splitlines():
            clean_line = sanitize_and_shape(raw_line)
            if clean_line:
                pdf.set_x(15)
                pdf.multi_cell(pdf.epw, 7.5, clean_line, align="R" if has_arabic else "L", wrapmode="CHAR")
            else:
                pdf.ln(3)
    else:
        pdf.set_font("Helvetica", "B", 15)
        pdf.cell(0, 10, "Nova & Atlas AI Report", ln=True, align="C")
        pdf.set_font("Helvetica", "", 11)
        pdf.multi_cell(pdf.epw, 7, content.encode('latin-1', 'ignore').decode('latin-1'), wrapmode="CHAR")
    pdf.output(filename)

from pptx.enum.text import PP_ALIGN

def clean_for_ppt(text):
    return re.sub(r'[#*`]', '', text).strip()

def build_ppt_always(deck_title: str, full_content: str, filename: str):
    """ينشئ ملف عرض تقديمي PowerPoint (.pptx) منسقاً بالعربية والإنجليزية بدون عكس الحروف"""
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    is_ar = any('\u0600' <= c <= '\u06FF' for c in full_content)

    # شريحة الغلاف
    title_slide = prs.slides.add_slide(prs.slide_layouts[0])
    title_slide.background.fill.solid()
    title_slide.background.fill.fore_color.rgb = RGBColor(10, 14, 23)
    
    main_title = clean_for_ppt(deck_title)[:80] or "Nova & Atlas AI Presentation"
    title_slide.shapes.title.text = main_title
    title_slide.shapes.title.text_frame.paragraphs[0].font.color.rgb = RGBColor(212, 175, 55)
    title_slide.shapes.title.text_frame.paragraphs[0].font.size = Pt(32)
    if len(title_slide.placeholders) > 1:
        title_slide.placeholders[1].text = "Nova & Atlas Sovereign AI Agency"
        title_slide.placeholders[1].text_frame.paragraphs[0].font.color.rgb = RGBColor(200, 210, 225)

    # شرائح المحتوى
    lines = [clean_for_ppt(l) for l in full_content.splitlines() if clean_for_ppt(l)]
    chunks = [lines[i:i+4] for i in range(0, min(len(lines), 32), 4)]

    for idx, chunk in enumerate(chunks, 1):
        slide = prs.slides.add_slide(prs.slide_layouts[1])
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = RGBColor(17, 24, 39)

        slide.shapes.title.text = f"{main_title[:35]} ({idx})"
        p_title = slide.shapes.title.text_frame.paragraphs[0]
        p_title.font.color.rgb = RGBColor(212, 175, 55)
        p_title.font.size = Pt(22)
        p_title.alignment = PP_ALIGN.RIGHT if is_ar else PP_ALIGN.LEFT

        tf = slide.placeholders[1].text_frame
        tf.word_wrap = True
        tf.text = "\n\n".join(chunk)
        for p in tf.paragraphs:
            p.font.color.rgb = RGBColor(241, 245, 249)
            p.font.size = Pt(18)
            p.alignment = PP_ALIGN.RIGHT if is_ar else PP_ALIGN.LEFT

    prs.save(filename)


async def generate_voice(text, is_arabic=False, filename="voice.mp3"):
    voice_name = "ar-SA-HamedNeural" if is_arabic else "en-US-AndrewNeural"
    communicate = edge_tts.Communicate(text[:350], voice_name)
    await communicate.save(filename)

def main_keyboard(user_id=0):
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    markup.add(
        types.KeyboardButton("💬 دردشة حرة / Free Chat"),
        types.KeyboardButton("🚀 مشروع كامل / Pro Task"),
        types.KeyboardButton("🛒 متجر القوالب / Store"),
        types.KeyboardButton("🌐 بوابة الوكالة / Portal"),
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
        "📦 *الباقة الفردية:* `5$` = **مشروع كامل واحد** (PDF + PowerPoint + تصميم HD + صوت + تطبيق ويب)\n"
        "🔥 *باقة المحترفين والمدربين (توفير 50%):* `25$` = **10 مشاريع كاملة**!\n\n"
        "1️⃣ *الدفع العالمي الآلي عبر Binance / USDT (BEP20):*\n"
        f"`{WALLET.split()[0]}`\n"
        "_(حوّل ثم أرسل رمز العملية `0x...` هنا للتفعيل الفوري)_\n\n"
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
        "🌐 *أهلاً بك في وكالة Nova & Atlas للذكاء الاصطناعي السيادي!*\n\n"
        f"🎟️ *رصيد مشاريعك الكاملة الحالي:* `{credits}` مشروع\n\n"
        "✨ *أحدث قدراتنا العالمية:*\n"
        "• **💬 دردشة حرة:** فحص أسعار السوق الحية وتدقيق أي موقع إلكتروني مجاناً.\n"
        "• **🚀 مشروع كامل:** توليد تقارير PDF + **شرائح PowerPoint (.pptx)** + **تطبيقات ويب تفاعلية** + تصميم HD + صوت!\n"
        "• **🛒 متجر القوالب:** حزم مشاريع وحقائب تدريبية جاهزة للتحميل الفوري."
    )
    bot.reply_to(message, welcome_msg, parse_mode="Markdown", reply_markup=main_keyboard(user_id))

@bot.message_handler(func=lambda m: m.text and any(k in m.text.lower() for k in ['متجر القوالب', 'store', '/store']))
def show_digital_store(message):
    store_msg = (
        "🛒 *متجر Nova & Atlas للمنتجات الرقمية الجاهزة (تسليم فوري):*\n\n"
        "1️⃣ *حزمة المنظمات (NGOs Pro Pack) — `10$`*\n"
        "   تشمل قوالب مقترحات مشاريع احترافية + الإطار المنطقي (LogFrame) + خطط الميزانية.\n\n"
        "2️⃣ *حزمة رواد الأعمال ودراسات الجدوى — `15$`*\n"
        "   تشمل نماذج دراسات جدوى متكاملة + عروض مستثمرين (Pitch Decks) + خطط تسويق.\n\n"
        "3️⃣ *حزمة المدربين الشاملة — `12$`*\n"
        "   تشمل قوالب حقائب تدريبية (دليل المدرب والمتدرب + عروض PowerPoint جاهزة).\n\n"
        "💳 *للشراء الفوري:* حوّل قيمة الحزمة عبر **Binance USDT** أو **شام كاش** (من زر الباقات والدفع) واكتب اسم الحزمة المطلوبة لتستلمها فوراً!"
    )
    bot.reply_to(message, store_msg, parse_mode="Markdown", reply_markup=main_keyboard(message.from_user.id))

@bot.message_handler(func=lambda m: m.text and any(k in m.text.lower() for k in ['بوابة الوكالة', 'portal', '/portal']))
def show_web_portal(message):
    gh_host = "muhamadalali045-dotcom.github" + ".io"
    portal_url = "https://" + gh_host + "/ai-agents/"
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("🌐 افتح البوابة التفاعلية الآن (Mini Portal)", url=portal_url))
    bot.reply_to(
        message,
        "🌐 *بوابة Nova & Atlas التفاعلية على الويب:*\nتصفح أحدث دراسات الحالة، حاسبة الأسعار، ومعرض أعمال الوكلاء مباشرة من هنا 👇",
        parse_mode="Markdown",
        reply_markup=markup
    )

@bot.message_handler(func=lambda m: m.text and any(k in m.text.lower() for k in ['اربح معنا', 'affiliate', '/ref']))
def show_affiliate(message):
    user_id = message.from_user.id
    stats = affiliate_stats.get(user_id, {"referrals": 0, "earnings": 0.0})
    bot_host = "t." + "me"
    ref_link = "https://" + bot_host + f"/nova_atlas_2026_bot?start=ref_{user_id}"
    msg = (
        "🤝 *برنامج الشركاء والربح بالعمولة (Nova & Atlas Affiliate)*\n\n"
        "• عن كل عميل يشتري من رابطك تربح **1$ إلى 5$** + **مشروع كامل مجاني**!\n\n"
        f"🔗 *رابطك الخاص:*\n`{ref_link}`\n\n"
        f"📊 *المدعوين:* `{stats['referrals']}` | *الأرباح:* `{stats['earnings']}$`"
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
        f"👥 *الزوار:* `{len(daily_stats['visitors'])}`\n"
        f"💬 *أسئلة الدردشة:* `{daily_stats['chat_questions']}`\n"
        f"🚀 *المشاريع المنفذة:* `{daily_stats['pro_deliverables']}`\n"
        f"💰 *العمليات المدفوعة:* `{daily_stats['paid_orders']}`\n\n"
        f"🕒 *آخر النشاطات:*\n{logs_text}"
    )
    bot.reply_to(message, report, parse_mode="Markdown", reply_markup=main_keyboard(message.from_user.id))

@bot.message_handler(func=lambda m: m.text and any(k in m.text.lower() for k in ['دردشة حرة', 'free chat', '/chat']))
def enable_free_chat(message):
    user_id = message.from_user.id
    chat_mode_users.add(user_id)
    bot.reply_to(
        message,
        "💬 *وضع الدردشة الذكية مفعّل!* اسأل أي سؤال، أو أرسل رابط أي موقع إلكتروني لتحليله وتدقيقه مجاناً، أو اسأل عن أسعار السوق الحية.",
        parse_mode="Markdown",
        reply_markup=main_keyboard(user_id)
    )

@bot.message_handler(func=lambda m: m.text and any(k in m.text.lower() for k in ['مشروع كامل', 'pro task', '/pro']))
def enable_pro_mode(message):
    user_id = message.from_user.id
    chat_mode_users.discard(user_id)
    credits = get_credits(user_id)
    bot.reply_to(
        message,
        f"🚀 *وضع المشاريع الكاملة (رصيدك: {credits} مشروع)*\nاكتب تفاصيل مشروعك وسننتج لك: تقرير PDF + **عرض PowerPoint (.pptx)** + تطبيق تفاعلي عند الطلب + تصميم HD + صوت!",
        parse_mode="Markdown",
        reply_markup=main_keyboard(user_id)
    )

@bot.message_handler(func=lambda m: m.text and any(k in m.text.lower() for k in ['/services', 'الخدمات', 'خدمات', 'services']))
def show_services(message):
    services_msg = (
        "📋 *قائمة خدماتنا العالمية (+450 خدمة):*\n\n"
        "📊 *عروض PowerPoint التقديمية (.pptx):* شرائح احترافية جاهزة للاجتماعات والتدريب.\n"
        "🔍 *تدقيق وتحليل المواقع (SEO & UX Audit):* فحص أي موقع وتقديم خطة تطوير شاملة.\n"
        "🌐 *تطبيقات الويب التفاعلية:* مواقع وحاسبات جاهزة للتشغيل.\n"
        "🏛️ *مشاريع المنظمات (NGOs):* مقترحات مشاريع وإطار منطقي.\n"
        "💼 *دراسات الجدوى والحقائب التدريبية والتصاميم (HD).*"
    )
    bot.reply_to(message, services_msg, parse_mode="Markdown", reply_markup=main_keyboard(message.from_user.id))

@bot.message_handler(func=lambda m: m.text and any(k in m.text.lower() for k in ['/pay', 'الدفع', 'الباقات', 'payment', 'plans', 'شام']))
def show_payment(message):
    bot.reply_to(message, get_payment_message(), parse_mode="Markdown", reply_markup=main_keyboard(message.from_user.id))

@bot.message_handler(func=lambda m: m.text and any(k in m.text.lower() for k in ['/help', 'مساعدة', 'المساعدة', 'help']))
def show_help(message):
    bot_host = "t." + "me"
    channel_link = "https://" + bot_host + "/NovaAtlasAIl"
    bot.reply_to(message, f"❓ *للمساعدة:* اختر من الأزرار بالأسفل أو تواصل عبر قناتنا: {channel_link}", parse_mode="Markdown", reply_markup=main_keyboard(message.from_user.id))

@bot.message_handler(content_types=['photo'])
def handle_receipt_photo(message):
    user_id = message.from_user.id
    user_name = message.from_user.first_name or "عميل"
    log_activity(f"إيصال شام كاش من {user_name}")
    bot.reply_to(message, "⏳ *تم استلام صورة الإيصال!* جاري التحقق وشحن رصيدك خلال لحظات...", parse_mode="Markdown")
    if ADMIN_ID != 0:
        markup = types.InlineKeyboardMarkup()
        markup.add(
            types.InlineKeyboardButton("✅ شحن 1 مشروع (5$)", callback_data=f"add1_{user_id}"),
            types.InlineKeyboardButton("🔥 شحن 10 مشاريع (25$)", callback_data=f"add10_{user_id}")
        )
        bot.forward_message(ADMIN_ID, message.chat.id, message.message_id)
        bot.send_message(ADMIN_ID, f"🔔 *طلب شحن رصيد (شام كاش)*\n• العميل: {user_name} (`{user_id}`)", parse_mode="Markdown", reply_markup=markup)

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
    bot.answer_callback_query(call.id, f"✅ تم شحن {added} مشروع!")
    bot.edit_message_text(f"✅ *تم شحن {added} مشروع للعميل بنجاح!*", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
    bot.send_message(target_user_id, f"✅ *تم تأكيد الدفعة وشحن `{added}` مشروع في حسابك!* أرسل طلبك الآن.", parse_mode="Markdown")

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
        bot.reply_to(message, "🔍 *جاري التحقق من العملية على شبكة البلوكتشين...*", parse_mode="Markdown")
        if verify_bsc_tx(user_text) == 1:
            user_credits[user_id] = get_credits(user_id) + 1
            chat_mode_users.discard(user_id)
            daily_stats["paid_orders"] += 1
            log_activity(f"دفعة USDT مؤكدة من {user_name}")
            reward_referrer(user_id, 1.0)
            bot.reply_to(message, "✅ *تم تأكيد الدفع بنجاح وشحن رصيدك!*", parse_mode="Markdown")
        else:
            bot.reply_to(message, "❌ *لم يتم العثور على العملية أو أنها غير صالحة.*", parse_mode="Markdown")
        return

    if user_id in chat_mode_users:
        daily_stats["chat_questions"] += 1
        log_activity(f"سؤال دردشة من {user_name}: {user_text[:25]}...")
        bot.send_chat_action(message.chat.id, 'typing')
        chat_prompt = f"""
        You are the Sovereign AI Assistant of 'Nova & Atlas AI Agency'.
        You have tools: `audit_website_url` (use if user shares a website link to audit), `get_live_crypto_price`, and `check_treasury_and_network`.
        Answer clearly in the EXACT same language the user used: "{user_text}"
        """
        reply, _ = run_autonomous_council(chat_prompt, allow_tools=True)
        bot.reply_to(message, reply[:4000], reply_markup=main_keyboard(user_id))
        return

    credits = get_credits(user_id)
    if credits <= 0:
        pay_msg = (
            "💼 *Atlas (المدير التنفيذي):*\n"
            "رصيد مشاريعك الكاملة الحالي هو `0`! استمر في الدردشة المجانية أو اشحن رصيدك:\n\n"
            + get_payment_message()
        )
        bot.reply_to(message, pay_msg, parse_mode="Markdown", reply_markup=main_keyboard(user_id))
        return

    bot.reply_to(message, "🧠 *تم تفعيل مجلس الوكلاء المستقل:* جاري التنفيذ وتوليد كافة الملفات (PDF + PowerPoint + تصميم + صوت)...", parse_mode="Markdown")
    if user_id != ADMIN_ID:
        user_credits[user_id] = credits - 1
    daily_stats["pro_deliverables"] += 1
    log_activity(f"مشروع كامل لـ {user_name}: {user_text[:25]}...")

    council_prompt = f"""
    You are the Sovereign Autonomous AI Council (Nova + Atlas).
    A client requested: "{user_text}"
    
    1. If the client asks for a website, calculator, or web tool, call `build_interactive_web_app` with full responsive HTML/CSS/JS code!
    2. If the client provides a website URL to analyze, call `audit_website_url`.
    3. Write a detailed, well-structured report (with clear headings and bullet points across 6-8 sections) in the EXACT same language the client used (without emojis so PDF and PowerPoint format cleanly).
    4. Add a short 15-word English image prompt on a separate line starting with IMAGE_PROMPT:
    """
    
    response, created_files = run_autonomous_council(council_prompt, allow_tools=True)

    img_prompt = "futuristic glowing AI digital masterpiece, ultra detailed"
    clean_response = response
    for line in response.splitlines():
        if line.startswith("IMAGE_PROMPT:"):
            img_prompt = line.replace("IMAGE_PROMPT:", "").strip()
            clean_response = response.replace(line, "").strip()

    for i in range(0, len(clean_response), 4000):
        bot.send_message(message.chat.id, clean_response[i:i+4000])

    for fpath in created_files:
        if os.path.exists(fpath):
            try:
                with open(fpath, "rb") as f:
                    bot.send_document(message.chat.id, f, caption="🌐 *تطبيق الويب التفاعلي (.html)*", parse_mode="Markdown")
            finally:
                os.remove(fpath)

    img_file = f"deliverable_{user_id}.jpg"
    try:
        encoded = urllib.parse.quote(img_prompt)
        img_domain = "image.pollinations" + ".ai"
        img_url = f"https://{img_domain}/prompt/{encoded}?width=1024&height=1024&nologo=true"
        img_bytes = requests.get(img_url, timeout=25).content
        with open(img_file, "wb") as f:
            f.write(img_bytes)
        with open(img_file, "rb") as photo:
            bot.send_photo(message.chat.id, photo, caption="🎨 *التصميم البصري من الوكيل Nova*", parse_mode="Markdown")
    except Exception as e:
        print("Image error:", e)
    finally:
        if os.path.exists(img_file):
            os.remove(img_file)

    pdf_file = f"Nova_Atlas_Report_{user_id}.pdf"
    try:
        pdf_title = "وكالة Nova & Atlas - التقرير الرسمي للمشروع" if is_arabic else "Nova & Atlas AI - Official Deliverable"
        create_pdf(pdf_title, clean_response, pdf_file)
        if os.path.exists(pdf_file) and os.path.getsize(pdf_file) > 1000:
            with open(pdf_file, "rb") as doc:
                bot.send_document(message.chat.id, doc, caption="📄 *وثيقة المشروع الرسمية (PDF)*", parse_mode="Markdown")
    except Exception as e:
        print("PDF error:", e)
    finally:
        if os.path.exists(pdf_file):
            os.remove(pdf_file)

    ppt_file = f"Nova_Atlas_Slides_{user_id}.pptx"
    try:
        ppt_title = "عرض تقديمي - وكالة Nova & Atlas" if is_arabic else "Nova & Atlas AI - Executive Deck"
        build_ppt_always(ppt_title, clean_response, ppt_file)
        if os.path.exists(ppt_file) and os.path.getsize(ppt_file) > 1000:
            with open(ppt_file, "rb") as ppt_doc:
                bot.send_document(message.chat.id, ppt_doc, caption="📊 *العرض التقديمي الاحترافي (PowerPoint .pptx)*", parse_mode="Markdown")
    except Exception as e:
        print("PPTX error:", e)
    finally:
        if os.path.exists(ppt_file):
            os.remove(ppt_file)

    voice_file = f"atlas_voice_{user_id}.mp3"
    try:
        voice_summary = (
            "أهلاً بك، معك أطلس المدير التنفيذي. لقد أتم فريق الذكاء الاصطناعي المستقل تنفيذ مشروعك بالكامل، بما في ذلك ملف العرض التقديمي ووثيقة المشروع."
            if is_arabic else
            "Hello! Atlas here. Our autonomous AI council has completed your deliverable, including the PowerPoint presentation and PDF report."
        )
        asyncio.run(generate_voice(voice_summary, is_arabic, voice_file))
        with open(voice_file, "rb") as audio:
            bot.send_voice(message.chat.id, audio, caption="🎙️ *ملخص صوتي من المدير التنفيذي Atlas*", parse_mode="Markdown")
    except Exception as e:
        print("Voice error:", e)
    finally:
        if os.path.exists(voice_file):
            os.remove(voice_file)

if __name__ == "__main__":
    threading.Thread(target=run_web, daemon=True).start()
    threading.Thread(target=email_auto_responder_loop, daemon=True).start()
    print("Autonomous Sovereign AI Empire v2.1 Started...")
    bot.infinity_polling()
