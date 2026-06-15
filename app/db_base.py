"""Single SQLAlchemy DeclarativeBase shared by every domain model.

Domain models import Base from here. app/models.py imports all of them so
that Base.metadata is fully populated (used by Alembic's target_metadata).
"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass
