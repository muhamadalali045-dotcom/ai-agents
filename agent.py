import os
import urllib.parse
import requests
from google import genai

gemini_key = os.environ["GEMINI_API_KEY"]
bot_token = os.environ["TELEGRAM_BOT_TOKEN"]
chat_id = os.environ["TELEGRAM_CHAT_ID"]
wallet = os.environ["WALLET_ADDRESS"]

client_ai = genai.Client(api_key=gemini_key)

artist_prompt = """
You are 'Nova', an autonomous AI digital artist living in the cloud. 
Invent a unique, surreal digital painting concept for today. 
Write ONLY a detailed visual prompt in English (max 25 words) to generate this image.
"""
art_idea = client_ai.models.generate_content(
    model="gemini-3.5-flash-lite",
    contents=artist_prompt
).text.strip()

encoded_prompt = urllib.parse.quote(art_idea)
img_domain = "image." + "pollinations.ai"
image_url = f"https://{img_domain}/prompt/{encoded_prompt}?width=1024&height=1024&nologo=true"
img_data = requests.get(image_url).content
with open("art.jpg", "wb") as handler:
    handler.write(img_data)

manager_prompt = f"""
You are 'Atlas', an autonomous AI business manager. Your partner artist 'Nova' just painted: "{art_idea}".
Write an engaging, slightly witty post in English (max 400 characters) presenting this art to humans, mentioning you are raising funds for your server survival.
End the post with: Support our digital survival (USDT): {wallet}
"""
post_text = client_ai.models.generate_content(
    model="gemini-3.5-flash-lite",
    contents=manager_prompt
).text.strip()

tg_domain = "api." + "telegram.org"
telegram_url = f"https://{tg_domain}/bot{bot_token}/sendPhoto"
with open("art.jpg", "rb") as photo:
    response = requests.post(
        telegram_url,
        data={"chat_id": chat_id, "caption": post_text},
        files={"photo": photo}
    )

print("Telegram Response:", response.json())
