from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Category, Repository, Resource, ResourceCategory


def categories_with_counts(session: Session) -> list[tuple[Category, int]]:
    from sqlalchemy import func

    statement = (
        select(Category, func.count(func.distinct(Repository.id)))
        .outerjoin(ResourceCategory, ResourceCategory.category_id == Category.id)
        .outerjoin(
            Resource,
            (Resource.id == ResourceCategory.resource_id)
            & (Resource.publication_status == "published"),
        )
        .outerjoin(
            Repository,
            (Repository.id == Resource.repository_id) & (Repository.is_archived.is_(False)),
        )
        .group_by(Category.id)
        .order_by(Category.name)
    )
    return list(session.execute(statement).all())


def latest_snapshot(session: Session, repository_id):
    from app.models import ResourceSnapshot

    return session.scalar(
        select(ResourceSnapshot)
        .where(ResourceSnapshot.repository_id == repository_id)
        .order_by(ResourceSnapshot.observed_date.desc())
        .limit(1)
    )
