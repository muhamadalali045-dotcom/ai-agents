name: Run AI Agents

on:
  schedule:
    - cron: '0 * * * *'
  workflow_dispatch:

permissions:
  contents: write

jobs:
  run-agents:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout code
        uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - name: Install dependencies
        run: |
          pip install google-genai requests fpdf2 arabic-reshaper python-bidi python-pptx beautifulsoup4

      - name: Run Autonomous Radar & Web Agent
        env:
          GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}
          TELEGRAM_BOT_TOKEN: ${{ secrets.TELEGRAM_BOT_TOKEN }}
          TELEGRAM_CHAT_ID: ${{ secrets.TELEGRAM_CHAT_ID }}
          WALLET_ADDRESS: ${{ secrets.WALLET_ADDRESS }}
          ADMIN_ID: ${{ secrets.ADMIN_ID }}
          SENDER_EMAIL: ${{ secrets.SENDER_EMAIL }}
          SENDER_PASSWORD: ${{ secrets.SENDER_PASSWORD }}
        run: python agent.py

      - name: Publish Generated Website Updates
        run: |
          git config --local user.email "agent@nova-atlas.ai"
          git config --local user.name "Nova & Atlas Autonomous Agent"
          git add index.html
          git diff --quiet && git diff --staged --quiet || (git commit -m "Auto-update Sovereign AI Portal & SEO Articles" && git push)
