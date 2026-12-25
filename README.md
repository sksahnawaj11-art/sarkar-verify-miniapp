# sarkar-verify-miniapp

Telegram Mini App `initData` (`HMAC-SHA256`) verification bot built with Python (`aiohttp`) and MongoDB.

## Deploy to Heroku

[![Deploy](https://www.herokucdn.com/deploy/button.svg)](https://heroku.com/deploy?template=https://github.com/sksahnawaj11-art/sarkar-verify-miniapp)

> Note: One-click Deploy button ke liye repo **Public** hona chahiye aur root folder mein `app.json` maujood hona chahiye.

## Config Vars (Environment Variables)

| Variable | Required | Description |
| --- | --- | --- |
| `BOT_TOKEN` | Yes | `@BotFather` se mila bot token |
| `WEBAPP_URL` | Yes | Mini App ka HTTPS URL (Heroku domain ya `https://sksahnawaj11-art.github.io/sarkar-verify-web/`) |
| `MONGO_URI` | No | MongoDB Atlas URI (khaali chhodne par in-memory mode chalega) |
| `OWNER_ID` | No | Numeric Telegram user ID (`/stats` command ke liye) |
| `FRONTEND_ORIGIN` | No | `https://sksahnawaj11-art.github.io` (sirf alag GitHub Pages repo + CORS middleware use karne par) |

## Deploy ke baad setup

1. Heroku **Resources** tab mein `web` dyno **ON** rakhein.
2. Same Heroku domain wala `index.html` use kar rahe ho to **Settings -> Domains** ka HTTPS URL `WEBAPP_URL` mein daal dein.
3. Alag GitHub Pages repo (`sarkar-verify-web`) se connect kar rahe ho to uske `index.html` mein `API_URL` update karein aur `app.py` mein CORS middleware add karein.
4. UptimeRobot ke liye health check URL: `https://<your-app>.herokuapp.com/health`

## Commands

- `/start` — Verification Mini App button bhejta hai.
- `/stats` — Total verified users dikhata hai (`OWNER_ID` only).
