import json, os, re, time
from datetime import datetime
from twilio.rest import Client
from firecrawl import FirecrawlApp

FIRECRAWL_KEY = os.environ["FIRECRAWL_API_KEY"]
TWILIO_SID    = os.environ["TWILIO_ACCOUNT_SID"]
TWILIO_TOKEN  = os.environ["TWILIO_AUTH_TOKEN"]
TWILIO_FROM   = os.environ["TWILIO_FROM_NUMBER"]
TWILIO_TO     = os.environ["TWILIO_TO_NUMBER"]
HISTORY_FILE  = "price_history.json"

app = FirecrawlApp(api_key=FIRECRAWL_KEY)

def load_history():
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE) as f:
            return json.load(f)
    return {}

def save_history(h):
    with open(HISTORY_FILE, "w") as f:
        json.dump(h, f, indent=2)

def scrape_price(url: str):
    try:
        result = app.scrape_url(url, params={
            "formats": ["extract"],
            "extract": {
                "schema": {
                    "price": "number",
                    "title": "string",
                    "in_stock": "boolean"
                }
            }
        })
        price = result.get("extract", {}).get("price")
        return float(price) if price else None
    except Exception as e:
        print(f"  Firecrawl error: {e}")
        return None

def send_sms(msg: str):
    client = Client(TWILIO_SID, TWILIO_TOKEN)
    client.messages.create(body=msg, from_=TWILIO_FROM, to=TWILIO_TO)
    print(f"  SMS sent: {msg}")

def already_alerted_today(history: dict, asin: str) -> bool:
    last = history.get(asin, {}).get("last_alerted")
    if not last:
        return False
    return last[:10] == datetime.utcnow().strftime("%Y-%m-%d")

def main():
    with open("products.json") as f:
        products = json.load(f)

    history = load_history()

    for p in products:
        asin   = p["asin"]
        name   = p["name"]
        target = p["target_price"]
        url    = p["url"]
        print(f"\nChecking: {name}")

        price = scrape_price(url)
        if price is None:
            print("  Could not retrieve price — skipping")
            continue

        print(f"  Current: ${price:.2f}  |  Target: ${target:.2f}")

        if asin not in history:
            history[asin] = {"prices": [], "last_alerted": None}
        history[asin]["prices"].append({
            "ts": datetime.utcnow().isoformat(),
            "price": price
        })

        if price <= target:
            if not already_alerted_today(history, asin):
                msg = (
                    f"Amazon.ca price alert!\n"
                    f"{name}\n"
                    f"Now: ${price:.2f} (target ${target:.2f})\n"
                    f"{url}"
                )
                send_sms(msg)
                history[asin]["last_alerted"] = datetime.utcnow().isoformat()
            else:
                print("  Target reached but already alerted today")

        time.sleep(3)

    save_history(history)
    print("\nDone.")

if __name__ == "__main__":
    main()
