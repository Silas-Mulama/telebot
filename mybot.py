import os
import json
import random
import logging
from datetime import datetime
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes
from apscheduler.schedulers.background import BackgroundScheduler

# ----------------- Configuration -----------------

load_dotenv()
TELEGRAM_TOKEN = os.getenv("TOKEN")

# Safely retrieve USER_ID environment variable to prevent TypeError if missing
raw_user_id = os.getenv("TELEGRAM_USER_ID")
# Set to None if the variable is missing, otherwise convert to int.
# NOTE: Ensure this environment variable is set to your actual Telegram user ID (an integer)
USER_ID = int(raw_user_id) if raw_user_id else None

CHALLENGE_FILE = "user_challenges.json"

# Logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", 
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ----------------- Challenge Generation -----------------

string_challenges = [
    {"title": "Reverse a string", "solution": "def reverse_string(s):\n    return s[::-1]"},
    {"title": "Count vowels", "solution": "def count_vowels(s):\n    return sum(1 for c in s.lower() if c in 'aeiou')"},
    {"title": "Check palindrome", "solution": "def is_palindrome(s):\n    return s == s[::-1]"}
]
number_challenges = [
    {"title": "Factorial of a number", "solution": "def factorial(n):\n    return 1 if n<=1 else n*factorial(n-1)"},
    {"title": "Check prime", "solution": "def is_prime(n):\n    # Optimized check for primes\n    if n <= 1: return False\n    if n <= 3: return True\n    if n % 2 == 0 or n % 3 == 0: return False\n    i = 5\n    while i * i <= n:\n        if n % i == 0 or n % (i + 2) == 0:\n            return False\n        i += 6\n    return True"},
    {"title": "Sum of digits", "solution": "def sum_digits(n):\n    return sum(int(d) for d in str(n))"}
]
list_challenges = [
    {"title": "Max in a list", "solution": "def max_in_list(lst):\n    return max(lst)"},
    {"title": "Remove duplicates", "solution": "def remove_duplicates(lst):\n    # preserves order if converted back to list\n    return list(dict.fromkeys(lst))"},
    {"title": "Sort a list", "solution": "def sort_list(lst):\n    return sorted(lst)"}
]

def generate_challenge():
    """Selects a challenge randomly from all categories."""
    category = random.choice([string_challenges, number_challenges, list_challenges])
    return random.choice(category)

# ----------------- User Challenge Storage -----------------

def load_user_data():
    """Loads challenge data from the JSON file."""
    if not os.path.exists(CHALLENGE_FILE):
        return {}
    try:
        with open(CHALLENGE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError:
        logger.error(f"Error decoding JSON from {CHALLENGE_FILE}. Returning empty data.")
        return {}

def save_user_data(data):
    """Saves challenge data to the JSON file."""
    with open(CHALLENGE_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)

def add_challenge_for_user(user_id, challenge):
    """Adds a new challenge to the user's list if it's not already present."""
    data = load_user_data()
    user_str = str(user_id)
    if user_str not in data:
        data[user_str] = []
        
    # Avoid duplicate challenges by checking the title
    if not any(c['title'] == challenge['title'] for c in data[user_str]):
        challenge['solved'] = False
        data[user_str].append(challenge)
        save_user_data(data)

def get_unsolved_challenges(user_id):
    """Returns a list of challenges the user hasn't solved yet."""
    data = load_user_data()
    user_str = str(user_id)
    if user_str not in data:
        return []
    return [c for c in data[user_str] if not c['solved']]

def mark_challenge_solved(user_id, title):
    """Marks a challenge as solved based on its title."""
    data = load_user_data()
    user_str = str(user_id)
    if user_str in data:
        for c in data[user_str]:
            if c['title'].lower() == title.lower():
                c['solved'] = True
                save_user_data(data)
                return True
    return False

def get_challenge_solution(user_id, title):
    """Retrieves the solution code for a specific challenge."""
    data = load_user_data()
    user_str = str(user_id)
    if user_str in data:
        for c in data[user_str]:
            if c['title'].lower() == title.lower():
                return c['solution']
    return None

# ----------------- Telegram Bot Commands -----------------

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Sends a message with available commands."""
    await update.message.reply_text(
        "👋 Welcome! You'll receive a daily coding challenge.\n"
        "Commands:\n"
        "/challenge - Get a random challenge now\n"
        "/done <challenge title> - Mark a challenge as solved\n"
        "/solution <challenge title> - Get solution/hint"
    )

async def challenge(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Generates and sends a new coding challenge."""
    user_id = update.message.from_user.id
    ch = generate_challenge()
    add_challenge_for_user(user_id, ch)
    # Displays the first 30 characters of the solution as a hint
    await update.message.reply_text(
        f"💡 Coding Challenge:\n*{ch['title']}*\nHint: `{ch['solution'][:30]}`... (use /solution to see full solution)", 
        parse_mode="Markdown"
    )

async def done(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Marks a specified challenge as solved."""
    user_id = update.message.from_user.id
    args = context.args
    if not args:
        await update.message.reply_text("Please provide the challenge title: /done <title>")
        return
    
    title = " ".join(args)
    if mark_challenge_solved(user_id, title):
        await update.message.reply_text(f"✅ Marked '{title}' as solved!")
    else:
        await update.message.reply_text(f"Challenge '{title}' not found or already solved.")

async def solution(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Provides the full solution for a specified challenge."""
    user_id = update.message.from_user.id
    args = context.args
    if not args:
        await update.message.reply_text("Please provide the challenge title: /solution <title>")
        return
        
    title = " ".join(args)
    sol = get_challenge_solution(user_id, title)
    
    if sol:
        # Corrected Markdown to properly display a code block
        await update.message.reply_text(
            f"💡 Solution for '{title}':\n```python\n{sol}\n```", 
            parse_mode="Markdown"
        )
    else:
        await update.message.reply_text(f"Challenge '{title}' not found.")

# ----------------- Scheduled Daily Challenge -----------------

async def send_daily_challenge(bot):
    """Generates and sends a daily challenge to the configured user ID."""
    try:
        ch = generate_challenge()
        add_challenge_for_user(USER_ID, ch)
        await bot.send_message(
            chat_id=USER_ID, 
            text=f"📅 Daily Coding Challenge:\n*{ch['title']}*\nUse /solution <challenge title> for hint", 
            parse_mode="Markdown"
        )
        logger.info(f"Daily challenge sent to user {USER_ID}: {ch['title']}")
    except Exception as e:
        logger.error(f"Failed to send daily challenge to {USER_ID}: {e}")

# ----------------- Main -----------------

def main():
    """Start the bot and scheduler."""
    if not TELEGRAM_TOKEN:
        logger.error("TELEGRAM_TOKEN is not set. Please check your .env file.")
        return
        
    # The check for USER_ID presence and validity is now more robust
    try:
        # Check if USER_ID is None (meaning environment variable was missing)
        if USER_ID is None:
            logger.error("TELEGRAM_USER_ID is not set. Please check your .env file.")
            return
        # Check if USER_ID is a non-positive number, which is likely an error
        if USER_ID <= 0:
            logger.error("TELEGRAM_USER_ID must be a positive integer.")
            return
    except TypeError:
        # This handles cases where raw_user_id was present but couldn't be converted to int (e.g., "abc")
        logger.error("TELEGRAM_USER_ID must be a valid integer.")
        return

    # Build the Application
    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()

    # Add command handlers
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("challenge", challenge))
    app.add_handler(CommandHandler("done", done))
    app.add_handler(CommandHandler("solution", solution))

    # Scheduler: Runs daily at 8:00 AM local time
    scheduler = BackgroundScheduler()
    # app.create_task is used to schedule an async function in the telegram application's event loop
    scheduler.add_job(
        lambda: app.create_task(send_daily_challenge(app.bot)), 
        "cron", 
        hour=8, 
        minute=0
    )
    scheduler.start()

    logger.info("🤖 Daily Coding Challenge Bot running...")
    app.run_polling()

if __name__ == "__main__":
    main()