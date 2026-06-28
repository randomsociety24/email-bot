import os, re, asyncio, smtplib, logging
import dns.resolver
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

logging.basicConfig(format="%(asctime)s | %(levelname)s | %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)

TELEGRAM_TOKEN = os.environ["TELEGRAM_TOKEN"]

def is_valid_format(email: str) -> bool:
    pattern = r'^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$'
    return bool(re.match(pattern, email))

def check_mx(domain: str) -> bool:
    try:
        records = dns.resolver.resolve(domain, 'MX')
        return len(records) > 0
    except Exception:
        return False

def check_smtp(email: str, domain: str) -> str:
    try:
        records = dns.resolver.resolve(domain, 'MX')
        mx_host = str(sorted(records, key=lambda r: r.preference)[0].exchange)
        with smtplib.SMTP(timeout=10) as smtp:
            smtp.connect(mx_host, 25)
            smtp.helo('check.com')
            smtp.mail('check@check.com')
            code, _ = smtp.rcpt(email)
            if code == 250:
                return "✅ Valid — Mailbox exists"
            elif code == 550:
                return "❌ Invalid — Mailbox does not exist"
            else:
                return f"⚠️ Unknown response (code: {code})"
    except Exception:
        return "⚠️ Could not verify via SMTP (server blocked)"

async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 স্বাগতম! আমি Email Checker Bot ✉️\n\n"
        "📧 যেকোনো email address পাঠাও\n"
        "আমি চেক করব:\n"
        "• Format সঠিক কিনা\n"
        "• Domain এর mail server আছে কিনা\n"
        "• Email টি আসলেই valid কিনা\n\n"
        "একটা বা একসাথে অনেকগুলো email দিতে পারো!\n\n"
        "/help — সাহায্য"
    )

async def cmd_help(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📖 ব্যবহার নির্দেশিকা\n\n"
        "একটি email:\nexample@gmail.com\n\n"
        "একাধিক email (প্রতি লাইনে একটি):\nemail1@gmail.com\nemail2@yahoo.com\n\n"
        "Bot চেক করবে:\n"
        "1. Email format সঠিক কিনা\n"
        "2. Domain এর mail server আছে কিনা\n"
        "3. Mailbox exist করে কিনা"
    )

async def handle_message(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    emails = [e.strip() for e in text.splitlines() if e.strip()]

    if not emails:
        await update.message.reply_text("কোনো email পাইনি। একটি email address দাও।")
        return

    thinking = await update.message.reply_text(f"🔍 {len(emails)}টি email চেক করছি...")

    results = []
    for email in emails[:10]:
        if not is_valid_format(email):
            results.append(f"❌ {email}\n   → Invalid format")
            continue

        domain = email.split('@')[1]
        has_mx = check_mx(domain)

        if not has_mx:
            results.append(f"❌ {email}\n   → Domain has no mail server")
            continue

        smtp_result = check_smtp(email, domain)
        results.append(f"📧 {email}\n   → {smtp_result}")

    reply = "Email Check Results:\n\n" + "\n\n".join(results)
    if len(emails) > 10:
        reply += "\n\n⚠️ শুধু প্রথম ১০টি check করা হয়েছে।"

    await update.message.reply_text(reply)
    await thinking.delete()

async def main():
    app = Application.builder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    logger.info("✅ Email Checker Bot চালু হয়েছে!")
    await app.initialize()
    await app.start()
    await app.updater.start_polling(allowed_updates=Update.ALL_TYPES)
    await asyncio.Event().wait()

if __name__ == "__main__":
    asyncio.run(main())
