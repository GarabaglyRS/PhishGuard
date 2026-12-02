from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """
    Базовый класс всех таблиц приложения.

    Каждая ORM-модель будет наследоваться
    от этого класса.
    """