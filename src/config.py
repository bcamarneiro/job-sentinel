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
    brave_search_api_key: Optional[str] = Field(default=None, alias="BRAVE_SEARCH_API_KEY")
    linkedin_api_key: Optional[str] = None

    # Scraping
    scrape_delay_seconds: int = Field(default=2)
    max_concurrent_scrapes: int = Field(default=3)
    user_agent: str = Field(default="JobIntelligence/1.0")
    http_timeout_seconds: int = Field(default=10)
    playwright_timeout_ms: int = Field(default=30000)
    playwright_button_timeout_ms: int = Field(default=1000)

    # Caching
    board_cache_ttl_hours: int = Field(default=24)

    # Matching
    min_match_score: int = Field(default=70)
    high_priority_threshold: int = Field(default=85)
    matching_batch_size: int = Field(default=5)
    matching_timeout_seconds: float = Field(default=300.0)  # 5 minutes

    # Scheduling
    morning_routine_hour: int = Field(default=6)
    morning_routine_minute: int = Field(default=0)

    # Logging
    log_level: str = Field(default="INFO")
    log_file: str = Field(default="data/job_intelligence.log")
    log_max_bytes: int = Field(default=10 * 1024 * 1024)  # 10MB
    log_backup_count: int = Field(default=5)
    log_to_console: bool = Field(default=True)
    log_to_file: bool = Field(default=True)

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
