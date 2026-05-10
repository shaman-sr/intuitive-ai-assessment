"""
SQLAlchemy declarative base.

All ORM models inherit from this Base class. This gives SQLAlchemy
a single registry to track all models for table creation, etc.
"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""

    pass
