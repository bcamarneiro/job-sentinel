"""Configuration management for Job Intelligence System."""

from pathlib import Path
from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Database
    database_url: str = Field(default="sqlite:///data/jobs.db")

    # Ollama
    ollama_base_url: str = Field(default="http://localhost:11434")
    ollama_model_coordinator: str = Field(default="qwen2.5:7b")
    ollama_model_parser: str = Field(default="llama3.2:3b")

    # API Keys
    anthropic_api_key: Optional[str] = Field(default=None, alias="ANTHROPIC_API_KEY")
    linkedin_api_key: Optional[str] = None
    notion_token: Optional[str] = None
    todoist_api_token: Optional[str] = None

    # Notifications
    telegram_bot_token: Optional[str] = None
    telegram_chat_id: Optional[str] = None
    notify_min_score: int = Field(default=85)  # Only notify for high scores
    notify_progress: bool = Field(default=False)  # Send progress updates during commands

    # Scraping
    scrape_delay_seconds: int = Field(default=2)
    max_concurrent_scrapes: int = Field(default=3)
    user_agent: str = Field(default="JobIntelligence/1.0")

    # Matching
    min_match_score: int = Field(default=70)
    high_priority_threshold: int = Field(default=85)

    # Feature Flags (Phase 2)
    use_llm_parsing: bool = Field(default=False)
    use_llm_matching: bool = Field(default=False)

    # Scheduling
    morning_routine_hour: int = Field(default=6)
    morning_routine_minute: int = Field(default=0)

    # Logging
    log_level: str = Field(default="INFO")
    log_file: str = Field(default="data/job_intelligence.log")

    @property
    def project_root(self) -> Path:
        """Get the project root directory."""
        return Path(__file__).parent.parent

    @property
    def data_dir(self) -> Path:
        """Get the data directory."""
        return self.project_root / "data"

    def ensure_dirs(self) -> None:
        """Ensure all required directories exist."""
        self.data_dir.mkdir(exist_ok=True)
        log_path = Path(self.log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)


# Global settings instance
settings = Settings()
settings.ensure_dirs()
