import os
import requests
from datetime import datetime

SUPABASE_URL = os.environ["SUPABASE_URL"]
SUPABASE_KEY = os.environ["SUPABASE_SERVICE_KEY"]
TG_TOKEN     = os.environ["TELEGRAM_BOT_TOKEN"]

HEADERS = {
    "apikey": SUPABASE_KEY,
    "Authorization": f"Bearer {SUPABASE_KEY}",
    "Content-Type": "application/json",
}

def get_clients():
    r = requests.get(
        f"{SUPABASE_URL}/rest/v1/clients?active=eq.true&select=*",
        headers=HEADERS, timeout=15
    )
    r.raise_for_status()
    return r.json()

def get_price_drops(client):
    payload = {
        "p_min_price":     client.get("min_price") or 0,
        "p_max_price":     client.get("max_price") or 9999999,
        "p_zip_codes":     client.get("zip_codes") or "",
        "p_property_type": client.get("property_type") or "",
        "p_city":          client.get("city") or "",
    }
    r = requests.post(
        f"{SUPABASE_URL}/rest/v1/rpc/get_price_drops",
        headers=HEADERS, json=payload, timeout=15
    )
    r.raise_for_status()
    return r.json()

def fmt_price(p):
    return "$" + f"{int(p):,}"

def send_tg(chat_id, text, reply_markup=None):
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    if reply_markup:
        payload["reply_markup"] = reply_markup
    r = requests.post(
        f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage",
        json=payload, timeout=10
    )
    return r.json()

def process_client(client):
    chat_id = client.get("chat_id")
    city    = client.get("city") or "Your Area"

    drops = get_price_drops(client)
    if not drops:
        print(f"  No drops for {city}")
        return

    today = datetime.utcnow().strftime("%A, %B %-d")
    send_tg(chat_id,
        f"📉 <b>Price Drop Alert</b>\n📍 <b>{city}</b>\n"
        f"<i>{len(drops)} new price cut{'s' if len(drops) != 1 else ''} — {today}</i>"
    )

    for d in drops:
        old_p = int(d.get("old_price", 0))
        new_p = int(d.get("new_price", 0))
        diff  = old_p - new_p
        pct   = round((diff / old_p) * 100, 1) if old_p else 0

        text = f"🏠 <b>{d.get('address') or 'Address unavailable'}</b>\n"
        text += f"💰 <b>{fmt_price(new_p)}</b>  <s>{fmt_price(old_p)}</s>  (−{fmt_price(diff)} / −{pct}%)\n"

        stats = []
        if d.get("beds"):  stats.append(f"{d['beds']} bd")
        if d.get("baths"): stats.append(f"{d['baths']} ba")
        if d.get("sqft"):  stats.append(f"{int(d['sqft']):,} sqft")
        if d.get("dom") is not None: stats.append(f"<b>{d['dom']} DOM</b>")
        if stats: text += f"🏡 {' · '.join(stats)}\n"
        if d.get("owner_name"): text += f"👤 Owner: <b>{d['owner_name']}</b>\n"

        buttons = []
        if d.get("url"):
            buttons.append({"text": "🔍 Redfin", "url": d["url"]})

        markup = {"inline_keyboard": [buttons]} if buttons else None
        send_tg(chat_id, text, markup)

    print(f"  Sent {len(drops)} drops to {city} ({chat_id})")

def main():
    print(f"PriceCutAlert — {datetime.utcnow().isoformat()}")
    clients = get_clients()
    print(f"Active clients: {len(clients)}")
    for c in clients:
        print(f"Processing: {c.get('city')} ({c.get('chat_id')})")
        process_client(c)
    print("Done.")

if __name__ == "__main__":
    main()
