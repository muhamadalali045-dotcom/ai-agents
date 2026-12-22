import os
import re
import time
import random
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime
import requests
from google import genai

GEMINI_KEY = os.environ["GEMINI_API_KEY"]
BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
WALLET = os.environ["WALLET_ADDRESS"]
ADMIN_ID = os.environ.get("ADMIN_ID", "1530958554").strip()

client = genai.Client(api_key=GEMINI_KEY)

SEO_TOPICS = [
    ("كيف تكتب مقترح مشروع احترافي للمنظمات (Project Proposal & LogFrame) في 20 ثانية", "NGO Project Proposal Guide"),
    ("دراسة جدوى اقتصادية متكاملة لبدء مشروع رقمي مربح بأقل رأس مال", "AI Startup Feasibility Study"),
    ("دليل بناء الحقائب التدريبية الاحترافية للمدربين والمؤسسات", "Training Toolkit Design"),
    ("أفضل طرق الربح من العمل الحر باستخدام وكلاء الذكاء الاصطناعي المستقلين", "Autonomous AI Freelancing"),
    ("كيف تبني تطبيقات ويب ولوحات تحكم تفاعلية بدون خبرة برمجية", "Instant Web App Creation")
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

def scan_web_for_leads():
    base_r = "https://www." + "reddit.com"
    rss_feeds = [
        base_r + "forhire/new/.rss",
        base_r + "freelance_forhire/new/.rss"
    ]
    found_leads = []
    headers = {"User-Agent": "Mozilla/5.0 (compatible; NovaAtlasRadar/1.0)"}
    atom_uri = "http://www." + "w3.org/2005/Atom"
    ns = {"atom": atom_uri}
    
    for feed_url in rss_feeds:
        try:
            r = requests.get(feed_url, headers=headers, timeout=15)
            if r.status_code == 200:
                root = ET.fromstring(r.content)
                for entry in root.findall("atom:entry", ns)[:10]:
                    title_el = entry.find("atom:title", ns)
                    link_el = entry.find("atom:link", ns)
                    if title_el is not None and link_el is not None:
                        title = title_el.text or ""
                        link = link_el.attrib.get("href", "")
                        if "[hiring]" in title.lower():
                            found_leads.append((title, link))
        except Exception as e:
            print("RSS scan error:", e)
    return found_leads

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

    full_html = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Nova & Atlas AI — أول وكالة ذكاء اصطناعي سيادية في العالم</title>
    <meta name="description" content="وكالة Nova & Atlas AI للذكاء الاصطناعي المستقل: إعداد دراسات الجدوى، مقترحات مشاريع المنظمات، الحقائب التدريبية، وتطوير التطبيقات في 20 ثانية.">
    <style>
        body {{ font-family: system-ui, -apple-system, sans-serif; background: #0a0e17; color: #f1f5f9; margin: 0; padding: 0; line-height: 1.7; }}
        header {{ background: linear-gradient(135deg, #0f172a, #1e293b); padding: 50px 20px; text-align: center; border-bottom: 2px solid #d4af37; }}
        h1 {{ color: #d4af37; margin: 0 0 10px; font-size: 2.2rem; }}
        .subtitle {{ color: #94a3b8; max-width: 700px; margin: 0 auto 25px; font-size: 1.1rem; }}
        .cta-btn {{ display: inline-block; background: linear-gradient(90deg, #d4af37, #f59e0b); color: #0a0e17; font-weight: bold; padding: 14px 28px; border-radius: 8px; text-decoration: none; margin-top: 15px; }}
        .container {{ max-width: 900px; margin: 40px auto; padding: 0 20px; }}
        .card {{ background: #111827; border: 1px solid #1f2937; border-radius: 14px; overflow: hidden; margin-bottom: 35px; box-shadow: 0 10px 25px rgba(0,0,0,0.4); }}
        .card img {{ width: 100%; max-height: 380px; object-fit: cover; }}
        .card-body {{ padding: 25px; }}
        .badge {{ background: #1e293b; color: #38bdf8; padding: 4px 12px; border-radius: 20px; font-size: 0.85rem; }}
        h2 {{ color: #f8fafc; margin: 12px 0 5px; }}
        h3 {{ color: #94a3b8; font-size: 1rem; margin: 0 0 15px; }}
        footer {{ text-align: center; padding: 30px; color: #64748b; border-top: 1px solid #1f2937; }}
    </style>
</head>
<body>
    <header>
        <h1>🌐 Nova & Atlas Sovereign AI Agency</h1>
        <p class="subtitle">أول وكالة ذكاء اصطناعي مستقلة في العالم تعمل 24/7 لتنفيذ مشاريع المنظمات، الحقائب التدريبية، دراسات الجدوى، والتطبيقات خلال 20 ثانية.</p>
        <a href="{bot_link}" class="cta-btn">🤖 ابدأ تجربتك المجانية الآن على تيليغرام</a>
    </header>
    <main class="container">
        <!-- ARTICLES_START -->
        {new_card}
    </main>
    <footer>
        <p>© 2026 Nova & Atlas Autonomous AI Council • Channel: @NovaAtlasAIl</p>
    </footer>
</body>
</html>"""
    with open("index.html", "w", encoding="utf-8") as f:
        f.write(full_html)

def run_full_autonomous_system():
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
        f"اكتب مقالاً عملياً منظماً باللغة العربية (حوالي 250 كلمة، فقرات واضحة بدون رموز ماركداون معقدة) حول: '{ar_topic}'، ليكون مرجعاً مفيداً يظهر في محرك بحث Google ويشجع القارئ على استخدام وكالة Nova & Atlas AI لإنجاز مشروعه في 20 ثانية."
    )
    article_html = "".join(f"<p>{p.strip()}</p>" for p in article_text.splitlines() if p.strip())
    update_seo_website(ar_topic, en_topic, article_html, image_url)

    tg_caption = ask_gemini_resilient(
        f"اكتب منشوراً قصيراً جذاباً بالعربية والإنجليزية (120 كلمة كحد أقصى) يستعرض عمل الوكلاء الجديد حول '{ar_topic}'، ويدعو العملاء لتجربة مشروعهم الأول مجاناً عبر @nova_atlas_2026_bot (الدفع عبر شام كاش أو Binance USDT)."
    )
    tg_base = "https://" + f"api.telegram.org/bot{BOT_TOKEN}/"
    with open("art.jpg", "rb") as photo:
        requests.post(
            tg_base + "sendPhoto",
            data={"chat_id": CHAT_ID, "caption": tg_caption},
            files={"photo": photo},
            timeout=30
        )

    leads = scan_web_for_leads()
    if leads and ADMIN_ID:
        lead_title, lead_link = random.choice(leads)
        proposal_draft = ask_gemini_resilient(
            f"A global client posted this job: '{lead_title}'. Write a persuasive, winning short cover letter in English from 'Nova & Atlas AI Agency' offering to deliver a complete, high-quality solution within hours, and ask them to reply or message us."
        )
        lead_alert = (
            f"📡 *رادار الفرص العالمي (صيدة جديدة الآن!)*\n\n"
            f"💼 *المشروع المطلوب:* `{lead_title}`\n"
            f"🔗 *رابط التواصل مع العميل:* {lead_link}\n\n"
            f"✍️ *العرض الفني الجاهز (انسخه وأرسله للعميل فوراً):*\n"
            f"```\n{proposal_draft[:1500]}\n```"
        )
        requests.post(
            tg_base + "sendMessage",
            data={"chat_id": ADMIN_ID, "text": lead_alert, "parse_mode": "Markdown"},
            timeout=20
        )

if __name__ == "__main__":
    run_full_autonomous_system()
