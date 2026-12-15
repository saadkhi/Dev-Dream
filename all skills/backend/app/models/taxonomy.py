import uuid

from sqlalchemy import ForeignKey, Index, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("categories.id", ondelete="SET NULL"))
    description: Mapped[str | None] = mapped_column(Text)

    parent: Mapped["Category | None"] = relationship(remote_side="Category.id")
    resource_links: Mapped[list["ResourceCategory"]] = relationship(back_populates="category")


class ResourceCategory(Base):
    __tablename__ = "resource_categories"
    __table_args__ = (Index("ix_resource_categories_category", "category_id", "resource_id"),)

    resource_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("resources.id", ondelete="CASCADE"), primary_key=True)
    category_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("categories.id", ondelete="CASCADE"), primary_key=True)
    assignment_method: Mapped[str] = mapped_column(Text, nullable=False)
    evidence: Mapped[str | None] = mapped_column(Text)

    resource: Mapped["Resource"] = relationship(back_populates="category_links")
    category: Mapped[Category] = relationship(back_populates="resource_links")
