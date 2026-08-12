from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "orcamento-portal-api"
    app_env: str = "development"
    app_debug: bool = True

    db_type: str = "mssql"
    db_driver: str = "ODBC Driver 18 for SQL Server"
    db_host: str = ""
    db_port: int = 1433
    db_name: str = ""
    db_user: str = ""
    db_password: str = ""
    db_schema: str = "dbo"
    db_encrypt: str = "yes"
    db_trust_server_certificate: str = "yes"
    db_use_windows_auth: bool = False

    app_base_dir: Path = Path(r"C:\OrcamentoPortal")
    upload_dir: Path = Path(r"C:\OrcamentoPortal\uploads")
    log_dir: Path = Path(r"C:\OrcamentoPortal\logs")
    export_dir: Path = Path(r"C:\OrcamentoPortal\exports")
    bases_dir: Path = Path(r"C:\OrcamentoPortal\bases")
    reconciliation_dir: Path = Path(r"C:\OrcamentoPortal\reports\reconciliation")

    cors_origins: str = "http://localhost:3000"
    calculation_cutoff_month: int = 4
    reconciliation_abs_tolerance: float = 0.01
    reconciliation_relative_tolerance: float = 0.0001
    reconciliation_percent_tolerance: float = 0.0001

    model_config = SettingsConfigDict(
        env_file=(".env", "../../.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @property
    def is_sql_server(self) -> bool:
        return self.db_type.lower() in {"mssql", "sqlserver", "sql_server"}

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
