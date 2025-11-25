# Telegram Notifications Setup

Job Sentinel can send you instant notifications via Telegram when high-scoring job matches are found. This guide will walk you through setting up Telegram notifications.

## Overview

When enabled, Job Sentinel will send Telegram notifications for:
- Jobs discovered via the `discover` command with score ≥ 85 (configurable)
- Jobs matched via the `match` command with score ≥ 85 (configurable)

Notifications include:
- 🔥 Job title and company
- 📊 Match score breakdown (skills, role, location)
- 💰 Salary information (if available)
- 📍 Location and remote policy
- 🔗 Direct link to job posting
- 💭 AI reasoning for the match

## Setup Steps

### 1. Create a Telegram Bot

1. Open Telegram and search for [@BotFather](https://t.me/BotFather)
2. Start a chat with BotFather
3. Send the command: `/newbot`
4. Follow the prompts:
   - Choose a name for your bot (e.g., "My Job Sentinel")
   - Choose a username (must end in "bot", e.g., "my_job_sentinel_bot")
5. BotFather will give you a bot token that looks like:
   ```
   123456789:ABCdefGHIjklMNOpqrsTUVwxyz
   ```
6. **Save this token** - you'll need it for configuration

### 2. Get Your Chat ID

1. Search for [@userinfobot](https://t.me/userinfobot) in Telegram
2. Start a chat with the bot
3. It will immediately send you your user information
4. Copy your **Id** (a numeric value like `123456789`)
5. This is your chat ID

### 3. Configure Job Sentinel

Add your bot token and chat ID to your `.env` file:

```bash
# Telegram Notifications
TELEGRAM_BOT_TOKEN=123456789:ABCdefGHIjklMNOpqrsTUVwxyz
TELEGRAM_CHAT_ID=123456789

# Optional: Set minimum score for notifications (default: 85)
NOTIFY_MIN_SCORE=85
```

### 4. Test Your Setup

Run the test command to verify everything is working:

```bash
job-sentinel notify
```

This will:
1. ✅ Check if bot token and chat ID are configured
2. 📤 Send a test message to your Telegram
3. 📧 Send a sample notification using your top match (if available)

If successful, you should see:
```
✅ Telegram notifications are working!
```

## Configuration Options

### Notification Threshold

By default, only jobs with a match score ≥ 85 will trigger notifications. You can adjust this threshold:

```bash
# Only notify for exceptional matches (90+)
NOTIFY_MIN_SCORE=90

# Get more notifications (75+)
NOTIFY_MIN_SCORE=75
```

**Note**: This is separate from `MIN_MATCH_SCORE` which controls which jobs are saved to the database. `NOTIFY_MIN_SCORE` only affects notifications.

### Score Emojis

Notifications use different emojis based on score:
- 🔥 Score ≥ 90 (exceptional match)
- ⭐ Score ≥ 80 (strong match)
- ✨ Score < 80 (good match)

## Usage

Once configured, notifications are sent automatically:

### During Company Discovery

```bash
job-sentinel discover "Check out these companies: Stripe, Vercel, Railway"
```

If any discovered jobs score ≥ 85, you'll receive Telegram notifications.

### During Job Matching

```bash
job-sentinel match
```

After matching unmatched jobs, high-scoring matches will trigger notifications.

### Manual Testing

```bash
job-sentinel notify
```

Test your Telegram configuration and see a sample notification.

## Troubleshooting

### No test message received

**Problem**: `notify` command reports success but no Telegram message arrives.

**Solutions**:
1. Verify your chat ID is correct (check @userinfobot again)
2. Make sure you've started a chat with your bot (send `/start` to your bot)
3. Check bot token is valid (try creating a new token with @BotFather)
4. Ensure `.env` file is in the project root directory

### "Telegram not configured" error

**Problem**: Command says Telegram is not configured.

**Solutions**:
1. Check `.env` file exists and has correct variable names:
   - `TELEGRAM_BOT_TOKEN=...`
   - `TELEGRAM_CHAT_ID=...`
2. Restart your shell/terminal after editing `.env`
3. Verify no extra spaces around the `=` sign

### Bot token looks wrong

**Problem**: Bot token format is incorrect.

**Solution**: Bot tokens have this format: `[numeric_id]:[alphanumeric_string]`
- Example: `123456789:ABCdefGHIjklMNOpqrsTUVwxyz`
- Should contain a colon (`:`) in the middle
- If missing, get a new token from @BotFather

### Chat ID is negative or has unexpected format

**Problem**: Chat ID seems wrong.

**Solution**:
- For personal chats: Chat ID is a positive number (e.g., `123456789`)
- For group chats: Chat ID is negative (e.g., `-987654321`)
- Both are valid, use whatever @userinfobot provides

### No notifications for matches

**Problem**: Jobs are matched but no notifications sent.

**Solutions**:
1. Check if matches exceed `NOTIFY_MIN_SCORE` (default 85):
   ```bash
   job-sentinel list --min-score 85
   ```
2. Verify Telegram is configured:
   ```bash
   job-sentinel notify
   ```
3. Look for "Sending notifications..." message in command output

## Privacy and Security

- **Bot token**: Keep your bot token secret - it allows full control of your bot
- **Chat ID**: Your chat ID is just an identifier, less sensitive than the token
- **Message content**: Job information is sent through Telegram's servers (encrypted in transit)
- **Local only**: Job Sentinel runs locally, no data is sent to external servers except Telegram

## Advanced Usage

### Batch Notifications

The `TelegramNotifier` class also supports batch summaries:

```python
from src.notifications import TelegramNotifier
import asyncio

notifier = TelegramNotifier.create_from_settings()
matches = [(job1, score1), (job2, score2), ...]

asyncio.run(notifier.send_batch_summary(matches, source="Daily Scan"))
```

This sends a single message summarizing multiple matches (useful for scheduled scans).

### Custom Notification Logic

You can customize when notifications are sent by modifying:
- [src/cli/commands.py:305-321](../src/cli/commands.py#L305-L321) - discover command
- [src/cli/commands.py:376-445](../src/cli/commands.py#L376-L445) - match command

### Disabling Notifications Temporarily

To temporarily disable notifications without removing configuration:

```bash
# Comment out in .env
# TELEGRAM_BOT_TOKEN=...
# TELEGRAM_CHAT_ID=...
```

Or set an impossibly high threshold:

```bash
NOTIFY_MIN_SCORE=999
```

## Example Notification

Here's what a notification looks like:

```
🔥 New Job Match 🔥

Senior Frontend Engineer
🏢 Stripe
📊 Score: 92/100

📍 Remote (Europe)
🏠 Remote
💰 80,000 - 120,000 EUR

Match Details:
• Skills: 95%
• Role: 90%
• Location: 90%

Strong technical alignment with React, TypeScript, and modern frontend stack. Remote-first culture matches preferences.

[View Job](https://stripe.com/jobs/123)
```

## Questions?

If you run into issues not covered here:

1. Check [src/notifications/telegram_notifier.py](../src/notifications/telegram_notifier.py) for implementation details
2. Run `job-sentinel notify` for diagnostic information
3. Check application logs for error messages
4. Open an issue on GitHub with the error output
