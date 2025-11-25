"""Telegram notification service for job matches.

This module sends Telegram messages when good job matches are found.
"""

import asyncio
import logging
from typing import Any, Optional

from telegram import Bot
from telegram.error import TelegramError

from src.database.models import JobPosting, MatchScore

logger = logging.getLogger(__name__)


class TelegramNotifier:
    """Send notifications via Telegram."""

    def __init__(self, bot_token: str, chat_id: str):
        """Initialize Telegram notifier.

        Args:
            bot_token: Telegram bot API token
            chat_id: Telegram chat ID to send messages to
        """
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.bot = Bot(token=bot_token)

    async def send_job_match(
        self,
        job: JobPosting,
        match_score: MatchScore,
    ) -> bool:
        """Send notification for a job match.

        Args:
            job: Job posting that matched
            match_score: Match score details

        Returns:
            True if sent successfully, False otherwise
        """
        try:
            message = self._format_job_message(job, match_score)
            await self.bot.send_message(
                chat_id=self.chat_id,
                text=message,
                parse_mode="Markdown",
                disable_web_page_preview=False,
            )
            logger.info(f"✓ Sent Telegram notification for {job.title}")
            return True

        except TelegramError as e:
            logger.error(f"Failed to send Telegram notification: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error sending notification: {e}")
            return False

    def send_job_match_sync(
        self,
        job: JobPosting,
        match_score: MatchScore,
    ) -> bool:
        """Send notification synchronously.

        Args:
            job: Job posting that matched
            match_score: Match score details

        Returns:
            True if sent successfully, False otherwise
        """
        return asyncio.run(self.send_job_match(job, match_score))

    async def send_batch_summary(
        self,
        matches: list[tuple[JobPosting, MatchScore]],
        source: str = "Job Sentinel",
    ) -> bool:
        """Send summary of multiple matches.

        Args:
            matches: List of (job, match_score) tuples
            source: Source of matches (e.g., "Daily Scan", "Company Discovery")

        Returns:
            True if sent successfully, False otherwise
        """
        if not matches:
            return False

        try:
            message = self._format_batch_message(matches, source)
            await self.bot.send_message(
                chat_id=self.chat_id,
                text=message,
                parse_mode="Markdown",
                disable_web_page_preview=True,
            )
            logger.info(f"✓ Sent batch summary for {len(matches)} matches")
            return True

        except TelegramError as e:
            logger.error(f"Failed to send batch summary: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error sending summary: {e}")
            return False

    async def send_test_message(self) -> bool:
        """Send a test message to verify configuration.

        Returns:
            True if sent successfully, False otherwise
        """
        try:
            message = "✅ Job Sentinel notifications are working!\n\nYou'll receive alerts here when good job matches are found."
            await self.bot.send_message(
                chat_id=self.chat_id,
                text=message,
                parse_mode="Markdown",
            )
            logger.info("✓ Test message sent successfully")
            return True

        except TelegramError as e:
            logger.error(f"Failed to send test message: {e}")
            return False

    async def send_status_update(self, message: str, emoji: str = "ℹ️") -> bool:
        """Send a status update notification.

        Args:
            message: Status message to send
            emoji: Emoji to prefix message (default: ℹ️)

        Returns:
            True if sent successfully, False otherwise
        """
        try:
            formatted_message = f"{emoji} *Job Sentinel*\n\n{message}"
            await self.bot.send_message(
                chat_id=self.chat_id,
                text=formatted_message,
                parse_mode="Markdown",
                disable_web_page_preview=True,
            )
            logger.debug(f"Status update sent: {message[:50]}...")
            return True

        except TelegramError as e:
            logger.error(f"Failed to send status update: {e}")
            return False

    async def send_error_notification(
        self,
        error_message: str,
        command: str = "Unknown",
        details: Optional[str] = None,
    ) -> bool:
        """Send an error notification.

        Args:
            error_message: Main error message
            command: Command that failed
            details: Optional additional error details

        Returns:
            True if sent successfully, False otherwise
        """
        try:
            lines = [
                "❌ *Error in Job Sentinel*",
                "",
                f"*Command:* `{command}`",
                f"*Error:* {error_message}",
            ]

            if details:
                lines.append("")
                lines.append("*Details:*")
                lines.append(f"```\n{details[:500]}\n```")

            lines.append("")
            lines.append("Check logs for more information:")
            lines.append("`data/job_intelligence.log`")

            message = "\n".join(lines)

            await self.bot.send_message(
                chat_id=self.chat_id,
                text=message,
                parse_mode="Markdown",
                disable_web_page_preview=True,
            )
            logger.info("Error notification sent")
            return True

        except TelegramError as e:
            logger.error(f"Failed to send error notification: {e}")
            return False

    def _format_job_message(
        self,
        job: JobPosting,
        match_score: MatchScore,
    ) -> str:
        """Format job match as Telegram message.

        Args:
            job: Job posting
            match_score: Match score

        Returns:
            Formatted message string
        """
        # Score emoji based on level
        if match_score.score >= 90:
            score_emoji = "🔥"
        elif match_score.score >= 80:
            score_emoji = "⭐"
        else:
            score_emoji = "✨"

        # Build message
        lines = [
            f"{score_emoji} *New Job Match* {score_emoji}",
            "",
            f"*{job.title}*",
            f"🏢 {job.company.name}",
            f"📊 Score: *{match_score.score:.0f}/100*",
            "",
        ]

        # Location and remote
        if job.location:
            lines.append(f"📍 {job.location}")
        if job.remote_policy:
            remote_emoji = "🏠" if job.remote_policy == "remote" else "🏢"
            lines.append(f"{remote_emoji} {job.remote_policy.title()}")

        # Salary
        if job.salary_min or job.salary_max:
            salary_parts = []
            if job.salary_min:
                salary_parts.append(f"{job.salary_min:,.0f}")
            if job.salary_max:
                if job.salary_min:
                    salary_parts.append(f"- {job.salary_max:,.0f}")
                else:
                    salary_parts.append(f"{job.salary_max:,.0f}")
            currency = job.currency or ""
            lines.append(f"💰 {' '.join(salary_parts)} {currency}")

        lines.append("")

        # Match details
        lines.append("*Match Details:*")
        lines.append(f"• Skills: {match_score.skills_match:.0f}%")
        lines.append(f"• Role: {match_score.role_match:.0f}%")
        lines.append(f"• Location: {match_score.location_match:.0f}%")

        if match_score.reasoning:
            lines.append("")
            lines.append(f"_{match_score.reasoning}_")

        lines.append("")
        lines.append(f"[View Job]({job.url})")

        return "\n".join(lines)

    def _format_batch_message(
        self,
        matches: list[tuple[JobPosting, MatchScore]],
        source: str,
    ) -> str:
        """Format batch summary as Telegram message.

        Args:
            matches: List of (job, match_score) tuples
            source: Source description

        Returns:
            Formatted message string
        """
        lines = [
            f"🎯 *{source}*",
            "",
            f"Found *{len(matches)}* good matches:",
            "",
        ]

        # Sort by score (highest first)
        sorted_matches = sorted(
            matches,
            key=lambda x: x[1].score,
            reverse=True,
        )

        # Add top matches (up to 5)
        for i, (job, match) in enumerate(sorted_matches[:5], 1):
            score_emoji = "🔥" if match.score >= 90 else "⭐" if match.score >= 80 else "✨"
            lines.append(f"{i}. {score_emoji} *{match.score:.0f}* - {job.company.name}")
            lines.append(f"   {job.title[:60]}")
            lines.append("")

        if len(matches) > 5:
            lines.append(f"...and {len(matches) - 5} more")
            lines.append("")

        lines.append("Use `job-sentinel list` to see all matches")

        return "\n".join(lines)

    @staticmethod
    def is_configured() -> bool:
        """Check if Telegram notifications are configured.

        Returns:
            True if bot token and chat ID are set
        """
        from src.config import settings

        return bool(settings.telegram_bot_token and settings.telegram_chat_id)

    @staticmethod
    def create_from_settings() -> Optional["TelegramNotifier"]:
        """Create notifier from settings.

        Returns:
            TelegramNotifier instance or None if not configured
        """
        from src.config import settings

        if not TelegramNotifier.is_configured():
            logger.warning("Telegram not configured - notifications disabled")
            return None

        return TelegramNotifier(
            bot_token=settings.telegram_bot_token,
            chat_id=settings.telegram_chat_id,
        )
