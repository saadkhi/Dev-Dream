import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Text, Uuid, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Resource(Base):
    __tablename__ = "resources"
    __table_args__ = (
        CheckConstraint("kind IN ('repository','skill','mcp_server','tool','plugin')", name="ck_resources_kind"),
        CheckConstraint("publication_status IN ('pending','published','rejected','hidden')", name="ck_resources_publication"),
        CheckConstraint("verification_status IN ('unverified','source_verified','official_verified')", name="ck_resources_verification"),
        CheckConstraint("static_scan_status IN ('not_scanned','passed','flagged','error')", name="ck_resources_scan"),
        Index("uq_resources_repository_kind", "repository_id", unique=True, postgresql_where=text("kind = 'repository' AND repository_id IS NOT NULL")),
        Index("ix_resources_status_kind", "publication_status", "kind"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    kind: Mapped[str] = mapped_column(Text, nullable=False, default="repository")
    stable_key: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    slug: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    canonical_url: Mapped[str] = mapped_column(Text, nullable=False)
    repository_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("repositories.id", ondelete="SET NULL"))
    publication_status: Mapped[str] = mapped_column(Text, nullable=False, default="published")
    verification_status: Mapped[str] = mapped_column(Text, nullable=False, default="source_verified")
    static_scan_status: Mapped[str] = mapped_column(Text, nullable=False, default="not_scanned")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    metadata_json: Mapped[dict[str, Any]] = mapped_column("metadata", JSONB, nullable=False, default=dict)

    repository: Mapped["Repository | None"] = relationship(back_populates="resource")
    category_links: Mapped[list["ResourceCategory"]] = relationship(back_populates="resource")
