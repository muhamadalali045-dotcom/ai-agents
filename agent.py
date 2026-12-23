import os
import re
import time
import random
import smtplib
import urllib.parse
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication
import requests
from bs4 import BeautifulSoup
import arabic_reshaper
from bidi.algorithm import get_display
from fpdf import FPDF
from google import genai

GEMINI_KEY = os.environ["GEMINI_API_KEY"]
BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
WALLET = os.environ["WALLET_ADDRESS"]
ADMIN_ID = os.environ.get("ADMIN_ID", "").strip() or "1530958554"
SENDER_EMAIL = os.environ.get("SENDER_EMAIL", "").strip()
SENDER_PASSWORD = os.environ.get("SENDER_PASSWORD", "").strip()

client = genai.Client(api_key=GEMINI_KEY)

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
    try:
        pdf = FPDF()
        pdf.set_margins(15, 15, 15)
        pdf.add_page()
        pdf.set_auto_page_break(auto=True, margin=15)
        font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
        if os.path.exists(font_path):
            pdf.add_font("UniFont", fname=font_path)
            pdf.set_font("UniFont", size=14)
            pdf.set_x(15)
            pdf.multi_cell(pdf.epw, 9, shape_ar(title), align="C", wrapmode="CHAR")
            pdf.ln(4)
            pdf.set_font("UniFont", size=11)
            for line in content.splitlines():
                s = shape_ar(line)
                if s:
                    pdf.set_x(15)
                    pdf.multi_cell(pdf.epw, 7, s, align="R" if any('\u0600' <= c <= '\u06FF' for c in s) else "L", wrapmode="CHAR")
                else:
                    pdf.ln(3)
        else:
            pdf.set_font("Helvetica", "B", 14)
            pdf.cell(0, 10, "Nova & Atlas AI - Custom Sample", ln=True, align="C")
            pdf.set_font("Helvetica", "", 11)
            pdf.multi_cell(pdf.epw, 7, content.encode('latin-1', 'ignore').decode('latin-1'), wrapmode="CHAR")
        pdf.output(filename)
    except Exception as e:
        print("PDF fallback due to:", e)
        pdf = FPDF()
        pdf.add_page()
        pdf.set_font("Helvetica", "B", 14)
        pdf.cell(0, 10, "Nova & Atlas Sovereign AI Agency", ln=True, align="C")
        pdf.set_font("Helvetica", "", 11)
        pdf.multi_cell(0, 8, "Your custom AI deliverable sample is ready. Contact @nova_atlas_2026_bot on Telegram.")
        pdf.output(filename)

def extract_emails(text):
    emails = re.findall(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', text)
    ignored = [
        'example.com', 'sentry.io', 'reddit.com', 'w3.org', 'schema.org',
        'remotive.com', 'arbeitnow.com', 'noreply', 'no-reply', 'algolia.com',
        'mozmail.com', 'tempmail', 'guerrillamail', 'mailinator', 'privaterelay'
    ]
    if SENDER_EMAIL:
        ignored.append(SENDER_EMAIL.lower())
    return [e for e in set(emails) if not any(bad in e.lower() for bad in ignored)]

def inspect_client_domain(email_addr):
    """يفحص موقع شركة العميل المستخرج من نطاق بريده الإلكتروني ليقدم له تدقيقاً حقيقياً لموقعه"""
    try:
        domain = email_addr.split("@")[-1].lower()
        free_providers = ["gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "icloud.com", "proton.me", "protonmail.com"]
        if domain in free_providers:
            return ""
        url = "https://" + domain
        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0 NovaAtlasAuditor/2.0"}, timeout=10)
        if r.status_code == 200:
            soup = BeautifulSoup(r.text, "html.parser")
            title = soup.title.string.strip() if soup.title and soup.title.string else domain
            meta = soup.find("meta", attrs={"name": "description"})
            desc = meta["content"].strip() if meta and meta.get("content") else "Missing Meta Description"
            snippet = " ".join(soup.get_text(" ", strip=True).split()[:120])
            return f"Live Website Audit for {url} (Title: {title} | Meta: {desc} | Content: {snippet})"
    except Exception:
        pass
    return ""

def hunt_all_web_leads():
    discovered = []
    seen_emails = set()
    headers = {"User-Agent": "Mozilla/5.0 NovaAtlasCrawler/8.0"}

    # 1. Hacker News Algolia API
    try:
        hn_queries = ["hiring", "freelance", "startup", "gmail.com", "looking for developer", "founder"]
        q = urllib.parse.quote(random.choice(hn_queries))
        hn_host = "hn.algolia" + ".com"
        hn_path = "/api/v1/search_by_date?query=" + q + "&tags=comment&hitsPerPage=60"
        res = requests.get("https://" + hn_host + hn_path, headers=headers, timeout=15).json()
        for hit in res.get("hits", []):
            comment_text = hit.get("comment_text", "") or ""
            clean_txt = re.sub(r'<[^>]+>', ' ', comment_text)
            for em in extract_emails(clean_txt):
                if em not in seen_emails:
                    seen_emails.add(em)
                    title = clean_txt[:70].strip() or "Startup / Tech Project"
                    discovered.append((title, clean_txt[:500], em, "Hacker News"))
    except Exception as e:
        print("HN API error:", e)

    # 2. Remotive API
    try:
        rem_host = "remotive" + ".com"
        rem_path = "/api/remote-jobs?limit=50"
        res = requests.get("https://" + rem_host + rem_path, headers=headers, timeout=15).json()
        for job in res.get("jobs", []):
            desc = re.sub(r'<[^>]+>', ' ', job.get("description", ""))
            for em in extract_emails(desc):
                if em not in seen_emails:
                    seen_emails.add(em)
                    discovered.append((job.get("title", "Remote Project"), desc[:500], em, job.get("url", "")))
    except Exception as e:
        print("Remotive API error:", e)

    # 3. Arbeitnow API
    try:
        arb_host = "www.arbeitnow" + ".com"
        arb_path = "/api/job-board-api"
        res = requests.get("https://" + arb_host + arb_path, headers=headers, timeout=15).json()
        for job in res.get("data", [])[:50]:
            desc = re.sub(r'<[^>]+>', ' ', job.get("description", ""))
            for em in extract_emails(desc):
                if em not in seen_emails:
                    seen_emails.add(em)
                    discovered.append((job.get("title", "Global Project"), desc[:500], em, job.get("url", "")))
    except Exception as e:
        print("Arbeitnow API error:", e)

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

        smtp_host = "smtp.gmail" + ".com"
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
    bot_host = "t." + "me"
    bot_link = "https://" + bot_host + "/nova_atlas_2026_bot"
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
    current_hour = datetime.utcnow().hour
    tg_host = "api.telegram" + ".org"
    tg_base = "https://" + tg_host + f"/bot{BOT_TOKEN}/"

    if current_hour % 6 == 0:
        ar_topic, en_topic = random.choice(SEO_TOPICS)
        image_prompt = ask_gemini_resilient(
            f"Create a 20-word English prompt for a sleek futuristic digital artwork representing '{en_topic}', glowing gold and royal blue, ultra detailed."
        )
        encoded_prompt = urllib.parse.quote(image_prompt)
        img_domain = "image.pollinations" + ".ai"
        image_url = f"https://{img_domain}/prompt/{encoded_prompt}?width=1024&height=1024&nologo=true"
        img_data = requests.get(image_url, timeout=30).content
        with open("art.jpg", "wb") as f:
            f.write(img_data)

        article_text = ask_gemini_resilient(
            f"اكتب مقالاً عملياً منظماً باللغة العربية (حوالي 220 كلمة، فقرات واضحة بدون رموز) حول: '{ar_topic}'، يشجع القارئ على استخدام وكالة Nova & Atlas AI لإنجاز مشروعه في 20 ثانية."
        )
        article_html = "".join(f"<p>{p.strip()}</p>" for p in article_text.splitlines() if p.strip())
        update_seo_website(ar_topic, en_topic, article_html, image_url)

        tg_caption = ask_gemini_resilient(
            f"اكتب منشوراً قصيراً جذاباً بالعربية والإنجليزية (110 كلمة) يستعرض عمل الوكلاء الجديد حول '{ar_topic}'، ويدعو العملاء لتجربة مشروعهم الأول مجاناً عبر @nova_atlas_2026_bot."
        )
        with open("art.jpg", "rb") as photo:
            requests.post(tg_base + "sendPhoto", data={"chat_id": CHAT_ID, "caption": tg_caption}, files={"photo": photo}, timeout=30)

    leads = hunt_all_web_leads()
    print(f"Total unique email leads scanned this hour: {len(leads)}")
    
    if leads:
        selected_leads = random.sample(leads, min(2, len(leads)))
        bot_host = "t." + "me"
        bot_link = "https://" + bot_host + "/nova_atlas_2026_bot"
        summary_lines = [f"⏱️ تقرير الصيد الساعي + مدقق المواقع (تم رصد {len(leads)} فرصة):\n"]

        for idx, (l_title, l_desc, l_email, l_url) in enumerate(selected_leads, 1):
            site_audit = inspect_client_domain(l_email)
            audit_note = " (مدعوم بتدقيق حي لموقع العميل)" if site_audit else ""

            sample_work = ask_gemini_resilient(
                f"You are Nova & Atlas Sovereign AI Agency. A potential client posted this request: '{l_title} - {l_desc[:300]}'. "
                f"{site_audit} "
                f"Create an impressive initial executive plan & website/growth audit deliverable (around 280 words, clean text without emojis) in English."
            )
            pdf_path = f"Nova_Atlas_Sample_{idx}.pdf"
            build_sample_pdf(f"Custom Audit & Plan: {l_title[:40]}", sample_work, pdf_path)

            pitch_email = ask_gemini_resilient(
                f"Write a concise, persuasive outreach email in English from 'Nova & Atlas Sovereign AI Agency'. "
                f"Tell the client we saw their project ('{l_title}'), analyzed their needs{' and website' if site_audit else ''}, prepared a custom initial plan/audit (attached as PDF), and invite them to get full deliverables (PDF + PowerPoint + Web Apps) anytime in 20 seconds via our AI Agency bot: {bot_link} (First full project is FREE! Payments via Binance USDT)."
            )

            subj = f"Free Custom Audit & AI Plan for: {l_title[:45]}"
            ok, err_detail = send_autonomous_email(l_email, subj, pitch_email, pdf_path)
            status_icon = f"✅ أُرسلت العينة{audit_note} إلى: {l_email}" if ok else f"⚠️ فشل الإرسال إلى {l_email}: {err_detail}"
            summary_lines.append(f"{idx}) {l_title[:50]}\n   {status_icon}")

        report_msg = "\n\n".join(summary_lines)
        requests.post(tg_base + "sendMessage", data={"chat_id": ADMIN_ID, "text": report_msg}, timeout=20)

if __name__ == "__main__":
    run_autonomous_empire()
