import asyncio
import html
import os
import time
from pathlib import Path

import aiohttp
from aiohttp import web
from pymongo import MongoClient

from verify import verify_init_data

BASE_DIR = Path(__file__).resolve().parent
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
WEBAPP_URL = os.getenv("WEBAPP_URL", "").strip().rstrip("/")
MONGO_URI = os.getenv("MONGO_URI", "").strip()
OWNER_RAW = os.getenv("OWNER_ID", "").strip()
OWNER_ID = int(OWNER_RAW) if OWNER_RAW.isdigit() else 0
PORT = int(os.getenv("PORT", "8080"))

if not BOT_TOKEN or not WEBAPP_URL:
    raise RuntimeError("Set BOT_TOKEN and WEBAPP_URL in environment variables.")

API_BASE = f"https://api.telegram.org/bot{BOT_TOKEN}"


def save_user_sync(col, mem_set, user):
    uid = int(user["id"])
    if col is not None:
        col.update_one(
            {"user_id": uid},
            {
                "$set": {
                    "user_id": uid,
                    "first_name": user.get("first_name", ""),
                    "username": user.get("username", ""),
                    "verified_at": int(time.time()),
                }
            },
            upsert=True,
        )
    else:
        mem_set.add(uid)


def count_users_sync(col, mem_set):
    if col is not None:
        return col.count_documents({})
    return len(mem_set)


async def send_message(session, chat_id, text, reply_markup=None):
    payload = {"chat_id": chat_id, "text": text, "parse_mode": "HTML"}
    if reply_markup:
        payload["reply_markup"] = reply_markup
    try:
        async with session.post(f"{API_BASE}/sendMessage", json=payload) as resp:
            if resp.status != 200:
                body = await resp.text()
                print(f"sendMessage failed ({resp.status}): {body[:200]}")
    except Exception as e:
        print(f"sendMessage error: {e}")


async def handle_update(app, update):
    msg = update.get("message")
    if not msg:
        return
    chat_id = msg.get("chat", {}).get("id")
    from_user = msg.get("from", {})
    uid = from_user.get("id")
    text = (msg.get("text") or "").strip()
    if not chat_id or not text:
        return

    cmd = text.split()[0].split("@")[0].lower()
    if cmd == "/start":
        name = html.escape(from_user.get("first_name") or "User")
        markup = {
            "inline_keyboard": [
                [{"text": "I'M NOT A ROBOT", "web_app": {"url": WEBAPP_URL}}]
            ]
        }
        await send_message(
            app["http"],
            chat_id,
            f"Hello <b>{name}</b>\n\nAccess lene ke liye button par tap karke verify karein.",
            reply_markup=markup,
        )
    elif cmd == "/stats" and OWNER_ID and uid == OWNER_ID:
        total = await asyncio.to_thread(
            count_users_sync, app["col"], app["verified_mem"]
        )
        await send_message(app["http"], chat_id, f"Total verified users: <b>{total}</b>")


async def poll_updates(app):
    session = app["http"]
    try:
        async with session.get(f"{API_BASE}/deleteWebhook"):
            pass
    except Exception as e:
        print(f"deleteWebhook warning: {e}")

    offset = 0
    timeout = aiohttp.ClientTimeout(total=35)
    while True:
        try:
            async with session.get(
                f"{API_BASE}/getUpdates",
                params={"offset": offset, "timeout": 25},
                timeout=timeout,
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    for upd in data.get("result", []):
                        offset = upd["update_id"] + 1
                        await handle_update(app, upd)
                else:
                    await asyncio.sleep(3)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            print(f"poll error: {e}")
            await asyncio.sleep(3)


async def handle_index(request):
    return web.FileResponse(BASE_DIR / "index.html")


async def handle_health(request):
    return web.json_response({"ok": True})


async def handle_verify(request):
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"ok": False, "error": "Invalid JSON"}, status=400)

    user = verify_init_data(body.get("initData", ""), BOT_TOKEN)
    if not user:
        return web.json_response(
            {"ok": False, "error": "Verification failed"}, status=401
        )

    try:
        await asyncio.to_thread(
            save_user_sync, request.app["col"], request.app["verified_mem"], user
        )
    except Exception as e:
        print(f"DB save error: {e}")
        return web.json_response({"ok": False, "error": "Database error"}, status=500)

    name = html.escape(user.get("first_name") or "User")
    await send_message(
        request.app["http"],
        user["id"],
        f"Verification complete, <b>{name}</b>.\nAb aap bot use kar sakte hain.",
    )
    return web.json_response({"ok": True, "user_id": user["id"]})


async def on_startup(app):
    app["http"] = aiohttp.ClientSession()
    app["verified_mem"] = set()
    app["mongo_client"] = None
    app["col"] = None

    if MONGO_URI:
        try:
            client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
            col = client["verify_miniapp"]["users"]
            await asyncio.to_thread(col.create_index, "user_id", unique=True)
            app["mongo_client"] = client
            app["col"] = col
            print("MongoDB connected.")
        except Exception as e:
            print(f"MongoDB init failed, using memory: {e}")

    app["poll_task"] = asyncio.create_task(poll_updates(app))


async def on_cleanup(app):
    task = app.get("poll_task")
    if task:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
    if app.get("http"):
        await app["http"].close()
    if app.get("mongo_client"):
        app["mongo_client"].close()


def create_app():
    app = web.Application()
    app.router.add_get("/", handle_index)
    app.router.add_get("/health", handle_health)
    app.router.add_post("/api/verify", handle_verify)
    app.on_startup.append(on_startup)
    app.on_cleanup.append(on_cleanup)
    return app


if __name__ == "__main__":
    web.run_app(create_app(), host="0.0.0.0", port=PORT)
