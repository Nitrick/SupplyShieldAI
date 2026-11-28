from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):

    # Application
    app_name: str = "SupplyShield AI"
    app_version: str = "1.0.0"
    debug: bool = True

    # Operational data
    operational_data_path: Path = (
        PROJECT_ROOT
        / "data"
        / "interim"
        / "operational-sample.json"
    )
    operational_stale_after_days: int = 7

    recovery_policy_path: Path = (
        PROJECT_ROOT
        / "data"
        / "reference"
        / "recovery-policy.json"
    )

    # Ollama configuration
    ollama_base_url: str = "http://localhost:11434"
    embedding_model: str = "nomic-embed-text"

    # ChromaDB configuration
    chroma_persist_directory: Path = (
        PROJECT_ROOT
        / "data"
        / "rag"
        / "vector_store"
    )

    chroma_collection_name: str = "supplyshield_documents"

    # GDELT intelligence
    gdelt_input_path: Path = (
        PROJECT_ROOT
        / "data"
        / "external"
        / "gdelt"
        / "extracted"
        / "20261114.export.CSV"
    )

    gdelt_database_path: Path = (
        PROJECT_ROOT
        / "data"
        / "external"
        / "gdelt"
        / "gdelt_intelligence.db"
    )

    # Authentication
    auth_database_path: Path = (
        PROJECT_ROOT
        / "data"
        / "application"
        / "authentication.db"
    )

    # Set through the AUTH_JWT_SECRET environment variable.
    # Never commit a JWT signing secret to source control.
    auth_jwt_secret: SecretStr | None = None
    auth_jwt_algorithm: str = "HS256"
    auth_access_token_expire_minutes: int = 15
    # Keep this enabled by default. Test suites may explicitly disable it on
    # their isolated application process so legacy service tests stay focused.
    auth_enforcement_enabled: bool = True

    # Resolve the local settings file from the repository root regardless of
    # the shell's current working directory. A shell environment variable
    # still takes precedence, as expected for deployment configuration.
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
