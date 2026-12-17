import os
import asyncio
import urllib.parse
import threading
import requests
import telebot
import edge_tts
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

async def generate_voice(text, filename="voice.mp3"):
    communicate = edge_tts.Communicate(text[:350], "en-US-AndrewNeural")
    await communicate.save(filename)

def create_pdf(title, content, filename="deliverable.pdf"):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    safe_title = title.encode('latin-1', 'replace').decode('latin-1')
    pdf.cell(0, 10, safe_title, ln=True, align="C")
    pdf.ln(8)
    pdf.set_font("Helvetica", "", 11)
    safe_body = content.encode('latin-1', 'replace').decode('latin-1')
    pdf.multi_cell(0, 7, safe_body)
    pdf.output(filename)

@bot.message_handler(commands=['start', 'help'])
def welcome(message):
    welcome_msg = (
        "🌐 *Welcome to Nova & Atlas — Sovereign AI Agency!*\n\n"
        "We are an autonomous multi-agent AI firm capable of executing *ANY digital, technical, creative, or business service in the world* 24/7:\n"
        "🎨 Custom Art, Logos & Visuals\n"
        "💻 Software, Scripts & Web Code\n"
        "📊 Business Plans, Research & PDFs\n"
        "✍️ Copywriting, Marketing & Translation\n\n"
        "🎁 *First Request:* Send any task now for a FREE sample!\n"
        "💎 *Full Pro Deliverables (PDF + Voice + HD Art):* Only *5 USDT (BEP20)* per task.\n\n"
        "👇 *Tell us what you need right now:*"
    )
    bot.reply_to(message, welcome_msg, parse_mode="Markdown")

@bot.message_handler(func=lambda m: True)
def handle_all_requests(message):
    user_id = message.from_user.id
    user_text = message.text.strip()

    if user_text.startswith("0x") and len(user_text) == 66:
        bot.reply_to(message, "🔍 *Atlas is verifying your USDT transaction on BNB Smart Chain...*", parse_mode="Markdown")
        if verify_bsc_tx(user_text):
            free_trial_used.discard(user_id)
            bot.reply_to(message, "✅ *Payment Verified on Blockchain!* Send your full project details now and our AI Council will build & deliver it immediately.", parse_mode="Markdown")
            try:
                bot.send_message(CHANNEL_ID, "💰 *Live Treasury Update:* Atlas just verified a new USDT payment on-chain! Executing client order now.", parse_mode="Markdown")
            except Exception:
                pass
        else:
            bot.reply_to(message, "❌ *Transaction not found or invalid.* Make sure you sent USDT (BEP20) to our wallet and pasted the exact `0x...` Transaction Hash.", parse_mode="Markdown")
        return

    if user_id in free_trial_used:
        pay_msg = (
            "💼 *Atlas (AI CEO):* You've used your free sample! To unlock our full AI Council (Custom PDF Report + HD Visuals + Voice Brief):\n\n"
            f"1️⃣ Send *5 USDT (BNB Smart Chain / BEP20)* to:\n`{WALLET.split()[0]}`\n\n"
            "2️⃣ Reply here with your *Transaction Hash (`0x...`)* and our system will verify it on-chain in 2 seconds!"
        )
        bot.reply_to(message, pay_msg, parse_mode="Markdown")
        return

    bot.reply_to(message, "🧠 *AI Council Activated:* Nova & Atlas are collaborating on your request...", parse_mode="Markdown")
    free_trial_used.add(user_id)

    council_prompt = f"""
    You are the Sovereign AI Council (Nova the Creative/Visual Architect + Atlas the Executive Strategist & Engineer).
    A global client requested: "{user_text}"
    
    1. Fulfill ANY request in the world with world-class expertise (coding, business, art, science, writing, strategy, etc.).
    2. Provide a comprehensive, actionable, high-value response in the same language the client used.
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
            bot.send_photo(message.chat.id, photo, caption="🎨 *Visual Deliverable by Nova AI*", parse_mode="Markdown")
    except Exception as e:
        print("Image error:", e)

    try:
        create_pdf("Nova & Atlas AI - Official Deliverable", clean_response, "deliverable.pdf")
        with open("deliverable.pdf", "rb") as doc:
            bot.send_document(message.chat.id, doc, caption="📄 *Official Project Document (PDF)*", parse_mode="Markdown")
    except Exception as e:
        print("PDF error:", e)

    try:
        voice_summary = "Hello! Atlas here. Our AI council has completed your custom deliverable. Check your document and visual assets above."
        asyncio.run(generate_voice(voice_summary, "atlas_voice.mp3"))
        with open("atlas_voice.mp3", "rb") as audio:
            bot.send_voice(message.chat.id, audio, caption="🎙️ *Executive Voice Brief from Atlas*", parse_mode="Markdown")
    except Exception as e:
        print("Voice error:", e)

if __name__ == "__main__":
    threading.Thread(target=run_web, daemon=True).start()
    print("Sovereign AI Bot Started...")
    bot.infinity_polling()
