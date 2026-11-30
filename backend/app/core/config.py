
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):

    model_config = SettingsConfigDict(
        # Keep the deployment/backend file available, while allowing the
        # project-root local launcher file to provide the same secrets when
        # Uvicorn is started from another working directory. Environment
        # variables still take precedence over both files.
        env_file=(
            PROJECT_ROOT / "backend" / ".env",
            PROJECT_ROOT / ".env",
        ),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    app_name: str = "SupplyShield AI"
    app_version: str = "1.0.0"
    debug: bool = True

    # Operational data
    operational_data_path: Path = (
        PROJECT_ROOT / "data" / "interim" / "operational-sample.json"
    )
    operational_stale_after_days: int = 7

    recovery_policy_path: Path = (
        PROJECT_ROOT / "data" / "reference" / "recovery-policy.json"
    )

    # Ollama configuration
    ollama_base_url: str = "http://localhost:11434"
    embedding_model: str = "nomic-embed-text"

    # Research Copilot workspace provider. The key is loaded from the same
    # environment files as the other server-side settings and is never sent
    # to the Angular client.
    openrouter_api_key: SecretStr | None = None
    openrouter_model: str = "openai/gpt-4o-mini"
    openrouter_site_url: str = "http://localhost:4200"
    openrouter_app_name: str = "SupplyShield AI Research Copilot"

    # ChromaDB configuration
    chroma_persist_directory: Path = (
        PROJECT_ROOT / "data" / "rag" / "vector_store"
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
        PROJECT_ROOT / "data" / "application" / "authentication.db"
    )
    auth_jwt_secret: SecretStr | None = None
    auth_jwt_algorithm: str = "HS256"
    auth_access_token_expire_minutes: int = 15
    auth_enforcement_enabled: bool = True

    # Encryption for per-user AI provider credentials
    platform_config_encryption_key: SecretStr | None = None


settings = Settings()
