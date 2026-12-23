import os, re, time, random, smtplib, urllib.parse, requests, arabic_reshaper
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication
from bs4 import BeautifulSoup
from bidi.algorithm import get_display
from fpdf import FPDF
from google import genai

GEMINI_KEY = os.environ["GEMINI_API_KEY"]
BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
ADMIN_ID = os.environ.get("ADMIN_ID", "").strip() or "1530958554"
SENDER_EMAIL = os.environ.get("SENDER_EMAIL", "").strip()
SENDER_PASSWORD = os.environ.get("SENDER_PASSWORD", "").strip()
client = genai.Client(api_key=GEMINI_KEY)

TOPICS = [
    ("مقترح مشروع احترافي للمنظمات في 20 ثانية", "NGO Proposal Guide"),
    ("دراسة جدوى اقتصادية متكاملة بأقل رأس مال", "Startup Feasibility Study"),
    ("بناء الحقائب التدريبية الاحترافية للمدربين", "Training Toolkit Design")
]

def ask_ai(prompt):
    for i in range(5):
        try:
            r = client.models.generate_content(model="gemini-3.5-flash-lite", contents=prompt)
            if r and r.text:
                return r.text.strip()
        except Exception:
            time.sleep(7)
    raise RuntimeError("AI busy")

def shape_txt(t):
    c = re.sub(r'[^\w\s\u0600-\u06FF\.,:;!\?\-\(\)\[\]\/\+=\$\%\&\@\n]', ' ', re.sub(r'[#*`]', '', t)).strip()
    if any('\u0600' <= ch <= '\u06FF' for ch in c):
        try:
            return get_display(arabic_reshaper.reshape(c))
        except Exception:
            return c
    return c

def make_pdf(title, body, fname):
    try:
        pdf = FPDF()
        pdf.set_margins(15, 15, 15)
        pdf.add_page()
        pdf.set_auto_page_break(auto=True, margin=15)
        fp = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
        if os.path.exists(fp):
            pdf.add_font("UFont", fname=fp)
            pdf.set_font("UFont", size=14)
            pdf.set_x(15)
            pdf.multi_cell(pdf.epw, 9, shape_txt(title), align="C", wrapmode="CHAR")
            pdf.ln(4)
            pdf.set_font("UFont", size=11)
            for ln in body.splitlines():
                s = shape_txt(ln)
                if s:
                    pdf.set_x(15)
                    pdf.multi_cell(pdf.epw, 7, s, align="R" if any('\u0600' <= ch <= '\u06FF' for ch in s) else "L", wrapmode="CHAR")
        else:
            pdf.set_font("Helvetica", "", 11)
            pdf.multi_cell(pdf.epw, 7, body.encode('latin-1', 'ignore').decode('latin-1'), wrapmode="CHAR")
        pdf.output(fname)
    except Exception:
        pdf = FPDF()
        pdf.add_page()
        pdf.set_font("Helvetica", "B", 14)
        pdf.cell(0, 10, "Nova & Atlas Sovereign AI Agency", ln=True, align="C")
        pdf.output(fname)

def get_emails(txt):
    ems = re.findall(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', txt)
    bad = ['example.com', 'sentry.io', 'reddit.com', 'w3.org', 'remotive.com', 'arbeitnow.com', 'noreply', 'no-reply', 'algolia.com', 'mozmail.com', 'duckduckgo.com']
    if SENDER_EMAIL:
        bad.append(SENDER_EMAIL.lower())
    return [e for e in set(ems) if not any(b in e.lower() for b in bad)]

def audit_site(em):
    try:
        dom = em.split("@")[-1].lower()
        if dom in ["gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "icloud.com"]:
            return ""
        r = requests.get("https://" + dom, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
        if r.status_code == 200:
            soup = BeautifulSoup(r.text, "html.parser")
            t = soup.title.string.strip() if soup.title and soup.title.string else dom
            return f"Website Audit ({dom}): Title='{t}', Snippet='{' '.join(soup.get_text(' ', strip=True).split()[:90])}'"
    except Exception:
        pass
    return ""

def hunt_all_web_leads():
    found, seen, hdrs = [], set(), {"User-Agent": "Mozilla/5.0 NovaAtlas/10.0"}
    # 1. الأسواق العربية والخليجية
    ar_q = urllib.parse.quote(random.choice(["شركة تدريب السعودية تواصل", "متجر الكتروني الخليج ايميل", "مكتب استشارات مشاريع تواصل", "اكاديمية تدريب دبي تواصل"]))
    try:
        r = requests.get("https://html.duckduckgo" + ".com/html/?q=" + ar_q, headers=hdrs, timeout=15)
        for em in get_emails(r.text):
            if em not in seen:
                seen.add(em)
                found.append(("فرصة مشروع عربي / خليجي", "خدمات استشارية وتدريبية ورقمية", em, True))
    except Exception:
        pass
    # 2. المصادر العالمية
    apis = [
        ("https://hn.algolia" + ".com/api/v1/search_by_date?query=hiring&tags=comment&hitsPerPage=40", "hits", "comment_text"),
        ("https://remotive" + ".com/api/remote-jobs?limit=40", "jobs", "description"),
        ("https://www.arbeitnow" + ".com/api/job-board-api", "data", "description")
    ]
    for url, key, fld in apis:
        try:
            for it in requests.get(url, headers=hdrs, timeout=15).json().get(key, [])[:35]:
                txt = re.sub(r'<[^>]+>', ' ', it.get(fld, "") or "")
                for em in get_emails(txt):
                    if em not in seen:
                        seen.add(em)
                        found.append((it.get("title") or txt[:60], txt[:400], em, False))
        except Exception:
            pass
    return found

def send_mail(to_em, subj, body, pdf_p):
    if not SENDER_EMAIL or not SENDER_PASSWORD:
        return False, "Missing Secrets"
    try:
        msg = MIMEMultipart()
        msg['From'] = f"Nova & Atlas AI Agency <{SENDER_EMAIL}>"
        msg['To'] = to_em
        msg['Subject'] = subj
        msg.attach(MIMEText(body, 'plain', 'utf-8'))
        if os.path.exists(pdf_p):
            with open(pdf_p, "rb") as f:
                p = MIMEApplication(f.read(), Name=os.path.basename(pdf_p))
            p['Content-Disposition'] = f'attachment; filename="{os.path.basename(pdf_p)}"'
            msg.attach(p)
        srv = smtplib.SMTP_SSL("smtp.gmail" + ".com", 465, timeout=20)
        srv.login(SENDER_EMAIL, SENDER_PASSWORD)
        srv.send_message(msg)
        srv.quit()
        return True, "OK"
    except Exception as e:
        return False, str(e)

def update_site(ar_t, en_t, html_b, img_u):
    if not os.path.exists("index.html"):
        return
    bot_u = "https://t." + "me/nova_atlas_2026_bot"
    card = f'<article class="card"><img src="{img_u}" alt="{en_t}"/><div class="card-body"><span class="badge">{datetime.now().strftime("%Y-%m-%d")}</span><h2>{ar_t}</h2><div class="content">{html_b}</div><a href="{bot_u}" class="cta-btn">🚀 اطلب مشروعك مجاناً في 20 ثانية</a></div></article>'
    with open("index.html", "r", encoding="utf-8") as f:
        txt = f.read()
    if "<!-- ARTICLES_START -->" in txt:
        with open("index.html", "w", encoding="utf-8") as f:
            f.write(txt.replace("<!-- ARTICLES_START -->", f"<!-- ARTICLES_START -->\n{card}"))

def run_empire():
    tg_u = "https://api.telegram" + f".org/bot{BOT_TOKEN}/"
    bot_u = "https://t." + "me/nova_atlas_2026_bot"
    if datetime.utcnow().hour % 6 == 0:
        ar_t, en_t = random.choice(TOPICS)
        ip = ask_ai(f"20-word English prompt for futuristic AI art about '{en_t}', gold and blue.")
        img_u = "https://image.pollinations" + f".ai/prompt/{urllib.parse.quote(ip)}?width=1024&height=1024&nologo=true"
        with open("art.jpg", "wb") as f:
            f.write(requests.get(img_u, timeout=30).content)
        art = ask_ai(f"اكتب مقالاً عربياً عملياً (200 كلمة بدون رموز) حول '{ar_t}' يشجع على تجربة بوت Nova & Atlas AI.")
        update_site(ar_t, en_t, "".join(f"<p>{p}</p>" for p in art.splitlines() if p.strip()), img_u)
        cap = ask_ai(f"منشور تسويقي قصير بالعربية والإنجليزية (100 كلمة) عن '{ar_t}' مع دعوة لتجربة @nova_atlas_2026_bot مجاناً.")
        with open("art.jpg", "rb") as ph:
            requests.post(tg_u + "sendPhoto", data={"chat_id": CHAT_ID, "caption": cap}, files={"photo": ph}, timeout=30)

    leads = hunt_all_web_leads()
    if leads:
        picks = random.sample(leads, min(2, len(leads)))
        rep = [f"⏱️ تقرير الصيد الساعي (عربي + عالمي | {len(leads)} فرصة):\n"]
        for i, (lt, ld, lem, is_ar) in enumerate(picks, 1):
            aud = audit_site(lem)
            lang_instruction = "in Arabic" if is_ar else "in English"
            work = ask_ai(f"You are Nova & Atlas AI Agency. Client info: '{lt} - {ld}'. {aud} Write a 250-word executive plan & audit sample {lang_instruction} without emojis.")
            pdf_f = f"Sample_{i}.pdf"
            make_pdf("عينة خطة عمل وتدقيق - Nova & Atlas" if is_ar else f"AI Audit & Plan: {lt[:40]}", work, pdf_f)
            pitch = ask_ai(f"Write a short persuasive outreach email {lang_instruction} from 'Nova & Atlas AI Agency' attaching our custom PDF sample, inviting them to get full projects (PDF + PowerPoint) in 20s at {bot_u} (First project FREE! Payments via Sham Cash & Binance USDT).")
            subj = f"هدية: خطة عمل وتدقيق مخصصة لمشروعكم - Nova & Atlas" if is_ar else f"Free Custom AI Plan & Audit for: {lt[:40]}"
            ok, err = send_mail(lem, subj, pitch, pdf_f)
            rep.append(f"{i}) {'[عربي/خليجي]' if is_ar else '[عالمي]'} {lt[:40]}\n   {'✅ أُرسل إلى: ' + lem if ok else '⚠️ فشل: ' + err}")
        requests.post(tg_u + "sendMessage", data={"chat_id": ADMIN_ID, "text": "\n\n".join(rep)}, timeout=20)

if __name__ == "__main__":
    run_empire()
