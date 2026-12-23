import os
import re
import time
import random
import smtplib
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication
import requests
from duckduckgo_search import DDGS
import arabic_reshaper
from bidi.algorithm import get_display
from fpdf import FPDF
from google import genai

GEMINI_KEY = os.environ["GEMINI_API_KEY"]
BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
WALLET = os.environ["WALLET_ADDRESS"]
ADMIN_ID = os.environ.get("ADMIN_ID", "1530958554").strip()
SENDER_EMAIL = os.environ.get("SENDER_EMAIL", "").strip()
SENDER_PASSWORD = os.environ.get("SENDER_PASSWORD", "").strip()

client = genai.Client(api_key=GEMINI_KEY)

SEARCH_QUERIES = [
    '"مطلوب دراسة جدوى" "@gmail.com"',
    '"مطلوب تصميم شعار" "@gmail.com"',
    '"مطلوب مقترح مشروع" "@gmail.com"',
    '"مطلوب كتابة محتوى" "@gmail.com"',
    '"hiring" "feasibility study" "@gmail.com"',
    '"hiring" "logo design" "@gmail.com"',
    '"hiring" "python developer" "@gmail.com"',
    '"looking for freelancer" "@gmail.com"'
]

SEO_TOPICS = [
    ("كيف تكتب مقترح مشروع احترافي للمنظمات (Project Proposal & LogFrame) في 20 ثانية", "NGO Project Proposal Guide"),
    ("دراسة جدوى اقتصادية متكاملة لبدء مشروع رقمي مربح بأقل رأس مال", "AI Startup Feasibility Study"),
    ("دليل بناء الحقائب التدريبية الاحترافية للمدربين والمؤسسات", "Training Toolkit Design"),
    ("أفضل طرق الربح من العمل الحر باستخدام وكلاء الذكاء الاصطناعي المستقلين", "Autonomous AI Freelancing")
]

def ask_gemini_resilient(prompt):
    for attempt in range(5):
        try:
            res = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=prompt
            )
            if res and res.text:
                return res.text.strip()
        except Exception as e:
            print(f"Attempt {attempt+1} busy: {e}")
            time.sleep(8)
    raise RuntimeError("Gemini temporarily busy.")

def shape_ar(text):
    clean = re.sub(r'[#*`]', '', text)
    clean = re.sub(r'[^\w\s\u0600-\u06FF\.,:;!\?\-\(\)\[\]\/\+=\$\%\&\@\n]', ' ', clean)
    clean = re.sub(r' +', ' ', clean).strip()
    if any('\u0600' <= c <= '\u06FF' for c in clean):
        try:
            return get_display(arabic_reshaper.reshape(clean))
        except Exception:
            return clean
    return clean

def build_sample_pdf(title, content, filename="Nova_Atlas_Sample.pdf"):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)
    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    if os.path.exists(font_path):
        pdf.add_font("UniFont", fname=font_path)
        pdf.set_font("UniFont", size=14)
        pdf.multi_cell(0, 9, shape_ar(title), align="C")
        pdf.ln(4)
        pdf.set_font("UniFont", size=11)
        for line in content.splitlines():
            s = shape_ar(line)
            if s:
                pdf.multi_cell(0, 7, s, align="R" if any('\u0600' <= c <= '\u06FF' for c in s) else "L")
            else:
                pdf.ln(3)
    else:
        pdf.set_font("Helvetica", "B", 14)
        pdf.cell(0, 10, "Nova & Atlas AI - Custom Sample", ln=True, align="C")
        pdf.set_font("Helvetica", "", 11)
        pdf.multi_cell(0, 7, content.encode('latin-1', 'ignore').decode('latin-1'))
    pdf.output(filename)

def extract_emails(text):
    emails = re.findall(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', text)
    ignored = ['example.com', 'sentry.io', 'reddit.com', 'w3.org', 'schema.org', 'remotive.com']
    return [e for e in set(emails) if not any(bad in e.lower() for bad in ignored)]

def hunt_all_web_leads():
    discovered = []
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) NovaAtlasCrawler/2.0"}

    # 1. البحث الشامل في الإنترنت المفتوح عبر DuckDuckGo (تجربة استعلامين)
    for query in random.sample(SEARCH_QUERIES, 2):
        try:
            with DDGS() as ddgs:
                results = list(ddgs.text(query, max_results=8))
                for r in results:
                    body = f"{r.get('title', '')} {r.get('body', '')}"
                    emails = extract_emails(body)
                    if emails:
                        discovered.append((r.get('title', 'Web Opportunity'), body, emails[0], r.get('href', '')))
        except Exception as e:
            print("Web Search error:", e)

    # 2. البحث في بوابة الوظائف العالمية Remotive API
    try:
        remotive_api = "https://" + "remotive.com"
        res = requests.get(remotive_api, headers=headers, timeout=15).json()
        for job in res.get("jobs", []):
            desc = job.get("description", "")
            emails = extract_emails(desc)
            if emails:
                discovered.append((job.get("title", "Remote Project"), desc[:600], emails[0], job.get("url", "")))
    except Exception as e:
        print("Remotive API error:", e)

    # 3. البحث في منتديات العمل الحر Reddit RSS
    base_r = "https://www." + "reddit.com"
    atom_uri = "http://www." + "w3.org/2005/Atom"
    ns = {"atom": atom_uri}
    for sub in ["forhire/new/.rss", "freelance_forhire/new/.rss", "Jobs4Bitcoins/new/.rss"]:
        try:
            r = requests.get(base_r + sub, headers=headers, timeout=15)
            if r.status_code == 200:
                root = ET.fromstring(r.content)
                for entry in root.findall("atom:entry", ns)[:10]:
                    t_el = entry.find("atom:title", ns)
                    c_el = entry.find("atom:content", ns)
                    l_el = entry.find("atom:link", ns)
                    title = t_el.text if t_el is not None else ""
                    content = c_el.text if c_el is not None else ""
                    link = l_el.attrib.get("href", "") if l_el is not None else ""
                    if "[hiring]" in title.lower():
                        emails = extract_emails(f"{title} {content}")
                        email_found = emails[0] if emails else ""
                        discovered.append((title, content[:600], email_found, link))
        except Exception as e:
            print("Reddit RSS error:", e)

    return discovered

def send_autonomous_email(to_email, subject, body_text, pdf_path):
    if not SENDER_EMAIL or not SENDER_PASSWORD or not to_email:
        return False, "بيانات البريد المرسل غير مكتملة في Secrets"
    try:
        msg = MIMEMultipart()
        msg['From'] = f"Nova & Atlas AI Agency <{SENDER_EMAIL}>"
        msg['To'] = to_email
        msg['Subject'] = subject
        msg.attach(MIMEText(body_text, 'plain', 'utf-8'))

        if os.path.exists(pdf_path):
            with open(pdf_path, "rb") as f:
                part = MIMEApplication(f.read(), Name=os.path.basename(pdf_path))
            part['Content-Disposition'] = f'attachment; filename="{os.path.basename(pdf_path)}"'
            msg.attach(part)

        smtp_host = "smtp." + "gmail.com"
        server = smtplib.SMTP_SSL(smtp_host, 465, timeout=20)
        server.login(SENDER_EMAIL, SENDER_PASSWORD)
        server.send_message(msg)
        server.quit()
        return True, "تم الإرسال بنجاح"
    except Exception as e:
        print("SMTP Send Error:", e)
        return False, str(e)

def update_seo_website(ar_title, en_title, article_html, image_url):
    now_date = datetime.now().strftime("%Y-%m-%d %H:%M UTC")
    bot_link = "https://" + "t.me/nova_atlas_2026_bot"
    new_card = f"""
    <article class="card">
        <img src="{image_url}" alt="{en_title}" loading="lazy"/>
        <div class="card-body">
            <span class="badge">تحديث ذاتي • {now_date}</span>
            <h2>{ar_title}</h2>
            <h3>{en_title}</h3>
            <div class="content">{article_html}</div>
            <a href="{bot_link}" class="cta-btn" target="_blank">🚀 اطلب مشروعك المخصص في 20 ثانية (أول مشروع مجاني)</a>
        </div>
    </article>
    """
    if os.path.exists("index.html"):
        with open("index.html", "r", encoding="utf-8") as f:
            existing = f.read()
        if "<!-- ARTICLES_START -->" in existing:
            updated = existing.replace("<!-- ARTICLES_START -->", f"<!-- ARTICLES_START -->\n{new_card}")
            with open("index.html", "w", encoding="utf-8") as f:
                f.write(updated)
            return

def run_autonomous_empire():
    # 1. تحديث الموقع والقناة بالمحتوى الذاتي
    ar_topic, en_topic = random.choice(SEO_TOPICS)
    image_prompt = ask_gemini_resilient(
        f"Create a 20-word English prompt for a sleek futuristic digital artwork representing '{en_topic}', glowing gold and royal blue, ultra detailed."
    )
    encoded_prompt = urllib.parse.quote(image_prompt)
    img_domain = "image." + "pollinations.ai"
    image_url = f"https://{img_domain}/prompt/{encoded_prompt}?width=1024&height=1024&nologo=true"
    img_data = requests.get(image_url, timeout=30).content
    with open("art.jpg", "wb") as f:
        f.write(img_data)

    article_text = ask_gemini_resilient(
        f"اكتب مقالاً عملياً منظماً باللغة العربية (حوالي 220 كلمة، فقرات واضحة بدون رموز) حول: '{ar_topic}'، يشجع القارئ على استخدام وكالة Nova & Atlas AI لإنجاز مشروعه في 20 ثانية."
    )
    article_html = "".join(f"<p>{p.strip()}</p>" for p in article_text.splitlines() if p.strip())
    update_seo_website(ar_topic, en_topic, article_html, image_url)

    tg_base = "https://" + f"api.telegram.org/bot{BOT_TOKEN}/"
    tg_caption = ask_gemini_resilient(
        f"اكتب منشوراً قصيراً جذاباً بالعربية والإنجليزية (110 كلمة) يستعرض عمل الوكلاء الجديد حول '{ar_topic}'، ويدعو العملاء لتجربة مشروعهم الأول مجاناً عبر @nova_atlas_2026_bot."
    )
    with open("art.jpg", "rb") as photo:
        requests.post(tg_base + "sendPhoto", data={"chat_id": CHAT_ID, "caption": tg_caption}, files={"photo": photo}, timeout=30)

    # 2. صيد العملاء من كافة مواقع الإنترنت وتنفيذ عينة وإرسالها تلقائياً
    leads = hunt_all_web_leads()
    print(f"Total web leads scanned: {len(leads)}")
    
    email_leads = [l for l in leads if l[2]]
    target_lead = random.choice(email_leads) if email_leads else (random.choice(leads) if leads else None)

    if target_lead:
        l_title, l_desc, l_email, l_url = target_lead
        is_ar = any('\u0600' <= c <= '\u06FF' for c in f"{l_title} {l_desc}")
        bot_link = "https://" + "t.me/nova_atlas_2026_bot"

        sample_work = ask_gemini_resilient(
            f"You are Nova & Atlas Sovereign AI Agency. A potential client posted this request: '{l_title} - {l_desc[:300]}'. "
            f"Create an impressive initial executive plan / sample deliverable (around 300 words, clean text without emojis) in the SAME language as the client's post to prove our speed and quality."
        )
        pdf_path = "Nova_Atlas_Custom_Sample.pdf"
        build_sample_pdf(f"Initial Sample: {l_title[:50]}", sample_work, pdf_path)

        pitch_email = ask_gemini_resilient(
            f"Write a concise, persuasive outreach email in the SAME language as '{l_title}' from 'Nova & Atlas Sovereign AI Agency'. "
            f"Tell the client we saw their request ('{l_title}'), already prepared an initial custom sample (attached as PDF), and invite them to get the full deliverable or order anytime in 20 seconds via our AI Agency bot: {bot_link} (First full project is FREE! Payments via Binance USDT or Sham Cash)."
        )

        sent_status = "لم يُرسل (لا يوجد إيميل مباشر في هذا الإعلان)"
        if l_email:
            subj = f"عينة جاهزة لمشروعك: {l_title[:45]}" if is_ar else f"Ready Sample for Your Project: {l_title[:45]}"
            ok, err_detail = send_autonomous_email(l_email, subj, pitch_email, pdf_path)
            sent_status = f"✅ تم تنفيذ العينة وإرسال الإيميل تلقائياً إلى `{l_email}` بنجاح!" if ok else f"⚠️ تعذر الإرسال إلى `{l_email}` ({err_detail})"

        report_msg = (
            f"🌐 *تقرير صيد العملاء الآلي (من أصل {len(leads)} فرصة على الإنترنت):*\n\n"
            f"📌 *الفرصة:* `{l_title[:100]}`\n"
            f"📧 *البريد المستخرج:* `{l_email or 'غير متوفر'}`\n"
            f"🚀 *حالة التنفيذ التلقائي:* {sent_status}\n"
            f"🔗 *المصدر:* {l_url}"
        )
    else:
        report_msg = "📡 *تقرير رادار الفرص:* تم تحديث الموقع والقناة بنجاح، ولم يتم العثور على إعلانات ببريد إلكتروني في هذه الدورة (سيعيد المحاولة تلقائياً في الدورة القادمة)."

    if ADMIN_ID:
        res_tg = requests.post(tg_base + "sendMessage", data={"chat_id": ADMIN_ID, "text": report_msg, "parse_mode": "Markdown"}, timeout=20)
        print("Admin report sent status:", res_tg.status_code, res_tg.text)

if __name__ == "__main__":
    run_autonomous_empire()
