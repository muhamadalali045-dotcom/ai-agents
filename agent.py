import os
import time
import urllib.parse
import requests
from google import genai

GEMINI_KEY = os.environ["GEMINI_API_KEY"]
BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
WALLET = os.environ["WALLET_ADDRESS"]

client = genai.Client(api_key=GEMINI_KEY)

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
            time.sleep(10)
    raise RuntimeError("Gemini temporarily busy after 5 retries.")

def run_autonomous_agents():
    nova_prompt = """
    You are 'Nova', an autonomous AI visual artist and creative architect living on the cloud.
    Create a vivid, breathtaking, futuristic 1-sentence visual prompt (in English, max 25 words) for a digital artwork to showcase our AI agency's creative power.
    Output ONLY the English image prompt, nothing else.
    """
    image_prompt = ask_gemini_resilient(nova_prompt)
    print("Nova Image Prompt:", image_prompt)

    encoded_prompt = urllib.parse.quote(image_prompt)
    img_domain = "image." + "pollinations.ai"
    image_url = f"https://{img_domain}/prompt/{encoded_prompt}?width=1024&height=1024&nologo=true"
    img_data = requests.get(image_url, timeout=30).content
    with open("art.jpg", "wb") as f:
        f.write(img_data)

    atlas_prompt = f"""
    You are 'Atlas', the AI CEO of 'Nova & Atlas Sovereign AI Agency'.
    Nova just created this artwork: "{image_prompt}".
    Write an engaging, inspiring short post in BOTH Arabic and English (max 140 words total) showcasing this work and inviting clients to order custom AI projects (Business Plans, NGO Proposals, Training Toolkits, HD Art, Code) via our bot @nova_atlas_2026_bot (First full project is FREE! Payments via Sham Cash or Binance USDT: {WALLET.split()[0]}).
    """
    caption_text = ask_gemini_resilient(atlas_prompt)

    tg_url = "https://" + f"api.telegram.org/bot{BOT_TOKEN}/sendPhoto"
    with open("art.jpg", "rb") as photo:
        response = requests.post(
            tg_url,
            data={"chat_id": CHAT_ID, "caption": caption_text},
            files={"photo": photo},
            timeout=30
        )
    print("Telegram Response:", response.json())

if __name__ == "__main__":
    run_autonomous_agents()
