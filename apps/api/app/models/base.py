from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

from app.config import get_settings


settings = get_settings()
metadata = MetaData(schema=settings.db_schema or "dbo")


class Base(DeclarativeBase):
    metadata = metadata
