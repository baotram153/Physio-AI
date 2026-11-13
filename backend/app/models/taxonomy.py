import uuid

from sqlalchemy import Enum, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.base import TimestampMixin, UuidPrimaryKeyMixin
from app.models.enums import TaxonomyStatus


class Pathway(Base, UuidPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "pathways"

    name: Mapped[str] = mapped_column(String(200), unique=True, nullable=False)
    body_region: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[TaxonomyStatus] = mapped_column(
        Enum(TaxonomyStatus, native_enum=False),
        nullable=False,
        default=TaxonomyStatus.PUBLISHED,
    )


class Stage(Base, UuidPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "stages"
    __table_args__ = (UniqueConstraint("pathway_id", "order"),)

    pathway_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("pathways.id", ondelete="CASCADE"), nullable=False, index=True
    )
    order: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    milestone_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[TaxonomyStatus] = mapped_column(
        Enum(TaxonomyStatus, native_enum=False),
        nullable=False,
        default=TaxonomyStatus.PUBLISHED,
    )
