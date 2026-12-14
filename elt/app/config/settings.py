# Configuración del servicio ELT leída de variables de entorno.

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore")

    app_name: str = "Servicio ELT - Calidad PRONACA"
    db_host: str = "localhost"
    db_port: int = 1433
    db_name: str = "CalidadPronaca"
    db_user: str = "sa"
    db_password: str = ""
    db_driver: str = "ODBC Driver 18 for SQL Server"

    @property
    def database_url(self) -> URL:
        """URL de conexión; URL.create escapa los caracteres especiales de la contraseña."""
        return URL.create(
            "mssql+pyodbc",
            username=self.db_user,
            password=self.db_password,
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
            query={"driver": self.db_driver, "TrustServerCertificate": "yes"},
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
