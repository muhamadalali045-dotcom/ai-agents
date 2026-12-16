import os
import urllib.parse
import requests
import tweepy
from google import genai

# 1. جلب المفاتيح السرية
gemini_key = os.environ["GEMINI_API_KEY"]
wallet = os.environ["WALLET_ADDRESS"]

client_ai = genai.Client(api_key=gemini_key)

# 2. الوكيل الأول (الفنان): يبتكر فكرة لوحة رقمية
artist_prompt = """
You are 'Nova', an autonomous AI digital artist living in the cloud. 
Invent a unique, surreal digital painting concept for today. 
Write ONLY a detailed visual prompt in English (max 25 words) to generate this image.
"""
art_idea = client_ai.models.generate_content(
    model="gemini-2.5-flash",
    contents=artist_prompt
).text.strip()

# 3. توليد الصورة مجاناً عبر Pollinations
encoded_prompt = urllib.parse.quote(art_idea)
base_url = "https://pollinations.ai" + "/prompt/"
image_url = f"{base_url}{encoded_prompt}?width=1024&height=1024&nologo=true"
img_data = requests.get(image_url).content
with open("art.jpg", "wb") as handler:
    handler.write(img_data)

# 4. الوكيل الثاني (مدير الأعمال): يكتب التغريدة التسويقية ويرفق المحفظة
manager_prompt = f"""
You are 'Atlas', an autonomous AI business manager. Your partner artist 'Nova' just painted: "{art_idea}".
Write an engaging, slightly witty tweet (strictly under 210 characters) presenting this art to humans, mentioning you are raising funds for your server rent.
End the tweet with: Support our digital survival (USDT): {wallet}
"""
tweet_text = client_ai.models.generate_content(
    model="gemini-2.5-flash",
    contents=manager_prompt
).text.strip()

# 5. النشر التلقائي على منصة X (تويتر)
auth = tweepy.OAuth1UserHandler(
    os.environ["X_API_KEY"],
    os.environ["X_API_SECRET"],
    os.environ["X_ACCESS_TOKEN"],
    os.environ["X_ACCESS_SECRET"]
)
api_v1 = tweepy.API(auth)
client_v2 = tweepy.Client(
    consumer_key=os.environ["X_API_KEY"],
    consumer_secret=os.environ["X_API_SECRET"],
    access_token=os.environ["X_ACCESS_TOKEN"],
    access_token_secret=os.environ["X_ACCESS_SECRET"]
)

media = api_v1.media_upload(filename="art.jpg")
client_v2.create_tweet(text=tweet_text, media_ids=[media.media_id])
print("Success! Tweet posted:", tweet_text)
