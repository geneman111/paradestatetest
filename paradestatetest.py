from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes
import re
from datetime import datetime


TOKEN = "8486319366:AAHCzqbC9W-iQPi6iByMRc9ysS0rQb7m6Gg"

# Memory for all parade data
parade_data = {
    "date": None,
    "HQ": None,
    "Alpha": None,
    "Bravo": None,
    "Charlie": None,
    "Support": None,
    "MSC": None
}

company_strengths = {
    "HQ": 17,
    "Alpha": 7,
    "Bravo": 7,
    "Charlie": 6,
    "Support": 10,
    "MSC": 5
}


# --- 1️⃣ Parse individual parade states ---

def parse_parade_state(text):
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    parsed = {"date": None, "personnel": [], "attached": []}

    # --- Detect date ---
    for l in lines:
        # 1️⃣ Check for "DD MMM YY" like "17 OCT 25"
        m1 = re.search(r"(\d{1,2}\s*[A-Z]{3}\s*\d{2,4})", l, re.IGNORECASE)
        if m1:
            parsed["date"] = m1.group(1).upper()
            break

        # 2️⃣ Check for "DDMMYY" like "171025"
        m2 = re.match(r'^(\d{2})(\d{2})(\d{2})$', l)
        if m2:
            day, month, year = m2.groups()
            try:
                dt = datetime.strptime(f"{day}{month}{year}", "%d%m%y")
                parsed["date"] = dt.strftime("%d %b %y").upper()  # e.g., 17 OCT 25
                break
            except ValueError:
                continue

    # --- Split attached personnel ---
    attached_idx = next((i for i, l in enumerate(lines) if "attached" in l.lower()), None)
    main_lines = lines[1:attached_idx] if attached_idx else lines[1:]
    attached_lines = lines[attached_idx + 1:] if attached_idx else []

    # --- Parse lines ---
    def parse_lines(line_list):
        res = []
        for l in line_list:
            # Skip lines that are just dates like DDMMYY
            if re.match(r'^\d{6}$', l):
                continue
            # Skip lines that look like a location, e.g., "In Kranji Camp 2"
            if re.match(r'^in\s+\w+', l.lower()):
                continue

            # Remove leading numbers (like "1. ")
            l = re.sub(r'^\d+\.\s*', '', l)

            # Detect status symbol
            if '✅' in l:
                status = 'Present'
                l = l.replace('✅', '').strip()
            elif '❌' in l:
                status = 'Absent'
                l = l.replace('❌', '').strip()
            else:
                status = 'Unknown'

            # Extract remarks (if any)
            remarks_match = re.search(r'—\s*(.*)', l)
            remarks = remarks_match.group(1).strip() if remarks_match else ''
            name = re.sub(r'—\s*.*', '', l).strip()

            if name:
                res.append({'name': name, 'status': status, 'remarks': remarks})
        return res


    parsed["personnel"] = parse_lines(main_lines)
    parsed["attached"] = parse_lines(attached_lines)

    return parsed

# --- 2️⃣ Detect which company sent it ---
def detect_company(text):
    text_low = text.lower()
    if text_low.startswith("hq parade"):
        return "HQ"
    elif "alpha" in text_low or text_low.startswith("a coy"):
        return "Alpha"
    elif "bravo" in text_low or text_low.startswith("b coy"):
        return "Bravo"
    elif "charlie" in text_low or text_low.startswith("c coy"):
        return "Charlie"
    elif "support" in text_low or "sp coy" in text_low:
        return "Support"
    elif "msc" in text_low:
        return "MSC"
    return None

# --- 3️⃣ Format the entire MBTC 2 message ---
def format_full_parade():
    date = parade_data["date"] or "N/A"
    msg = f"MBTC 2 Strength CAA {date}\n\n"
    msg += "Total Strength - 52 (46 Regulars / 6 NSFs)\n\n"
    msg += "Regulars/NSFs\nHQ - 11/6\nA Coy - 7/0\nB Coy - 7/0\nC Coy - 6/0\nSupport Coy - 10/0\nMSC - 5/0\n\n"
    msg += "Breakdown\n"

    for coy in ["HQ", "Alpha", "Bravo", "Charlie", "Support", "MSC"]:
         section = parade_data[coy]
         if section:
             section_date = section["date"] or parade_data["date"]
             msg += f"{coy} Parade State for {section_date}\n\n"

             # Count number of Present personnel
             present_count = sum(1 for p in section["personnel"] if p["status"] == "Present")
             total_strength = company_strengths.get(coy, len(section["personnel"]))
             msg += f"Present Strength: {present_count}/{total_strength}\n\n"

             # Numbered personnel
             for idx, p in enumerate(section["personnel"], start=1):
                 symbol = "✅" if p["status"] == "Present" else "❌"
                 msg += f"{idx}. {p['name']} {symbol}"
                 if p["remarks"]:
                     msg += f" — {p['remarks']}"
                 msg += "\n"

             # Numbered attached personnel
             if section["attached"]:
                 msg += "\nAttached Personnel\n"
                 for idx, a in enumerate(section["attached"], start=1):
                     symbol = "✅" if a["status"] == "Present" else "❌"
                     msg += f"{idx}. {a['name']} {symbol}"
                     if a["remarks"]:
                         msg += f" — {a['remarks']}"
                     msg += "\n"

         msg += "\n"

    return msg


# --- 4️⃣ Telegram Handlers ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Parade Bot Active ✅\nSend your coy parade states here.")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    coy = detect_company(text)

    if coy:
        parsed = parse_parade_state(text)
        parade_data[coy] = parsed
        parade_data["date"] = parsed["date"]
        msg = format_full_parade()
        await update.message.reply_text(msg)
    else:
        await update.message.reply_text("Not recognised. Please start with ‘HQ Parade State’, ‘Alpha Parade State’, etc.")

def main():
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    print("Bot running...")
    app.run_polling()

if __name__ == "__main__":
    main()