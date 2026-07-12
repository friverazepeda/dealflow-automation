import os
import subprocess
import sys
import json
import logging
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

logging.basicConfig(level=logging.INFO)

ALLOWED_IDS = set(
    x.strip()
    for x in os.environ.get("ALLOWED_TELEGRAM_IDS", "").split(",")
    if x.strip()
)


def _allowed(update: Update) -> bool:
    if not ALLOWED_IDS:
        return True
    return str(update.effective_user.id) in ALLOWED_IDS


def _run(flag: str, extra_flags: list[str] | None = None) -> str:
    cmd = [sys.executable, "run_pipeline.py", flag] + (extra_flags or [])
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        output = proc.stdout.strip() or proc.stderr.strip()
        return output or "(no output)"
    except subprocess.TimeoutExpired:
        return "⏱ Pipeline timed out after 10 minutes."
    except Exception as e:
        return f"❌ Error: {e}"


async def cmd_sync(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _allowed(update):
        return
    await update.message.reply_text("⏳ Running classify + import...")
    await update.message.reply_text(_run("--sync"))


async def cmd_classify(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _allowed(update):
        return
    await update.message.reply_text("⏳ Running classification...")
    await update.message.reply_text(_run("--classify"))


async def cmd_import(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _allowed(update):
        return
    await update.message.reply_text("⏳ Running import...")
    await update.message.reply_text(_run("--import"))


async def cmd_dry_run(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _allowed(update):
        return
    await update.message.reply_text("⏳ Dry run (no writes)...")
    await update.message.reply_text(_run("--sync", ["--dry-run"]))


async def cmd_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _allowed(update):
        return
    await update.message.reply_text(_run("--status"))


def main():
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    app = ApplicationBuilder().token(token).build()
    app.add_handler(CommandHandler("sync", cmd_sync))
    app.add_handler(CommandHandler("classify", cmd_classify))
    app.add_handler(CommandHandler("import", cmd_import))
    app.add_handler(CommandHandler("dry_run", cmd_dry_run))
    app.add_handler(CommandHandler("status", cmd_status))
    app.run_polling()


if __name__ == "__main__":
    main()
