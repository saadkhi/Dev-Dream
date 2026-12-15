from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models import Category, Repository, Resource, ResourceCategory


def list_repositories(
    session: Session,
    *,
    q: str | None,
    category: str | None,
    language: str | None,
    min_stars: int,
    include_archived: bool,
    sort: str,
    page: int,
    page_size: int,
):
    statement = (
        select(Resource, Repository)
        .join(Repository, Resource.repository_id == Repository.id)
        .options(selectinload(Resource.category_links).selectinload(ResourceCategory.category))
        .where(
            Resource.kind == "repository",
            Resource.publication_status == "published",
        )
    )
    count_statement = (
        select(func.count(func.distinct(Repository.id)))
        .join(Resource, Resource.repository_id == Repository.id)
        .where(Resource.kind == "repository", Resource.publication_status == "published")
    )
    if not include_archived:
        statement = statement.where(Repository.is_archived.is_(False))
        count_statement = count_statement.where(Repository.is_archived.is_(False))
    if q:
        tsquery = func.websearch_to_tsquery("english", q)
        predicate = Repository.search_document.op("@@")(tsquery)
        statement = statement.where(predicate)
        count_statement = count_statement.where(predicate)
    if language:
        statement = statement.where(Repository.language == language)
        count_statement = count_statement.where(Repository.language == language)
    if min_stars:
        statement = statement.where(Repository.stars >= min_stars)
        count_statement = count_statement.where(Repository.stars >= min_stars)
    if category:
        statement = (
            statement.join(ResourceCategory, ResourceCategory.resource_id == Resource.id)
            .join(Category, Category.id == ResourceCategory.category_id)
            .where(Category.slug == category)
        )
        count_statement = (
            count_statement.join(ResourceCategory, ResourceCategory.resource_id == Resource.id)
            .join(Category, Category.id == ResourceCategory.category_id)
            .where(Category.slug == category)
        )

    total = session.scalar(count_statement) or 0
    if sort == "stars":
        statement = statement.order_by(Repository.stars.desc(), Repository.id.asc())
    elif sort == "recent":
        statement = statement.order_by(Repository.first_seen_at.desc(), Repository.id.asc())
    else:
        statement = statement.order_by(Repository.github_pushed_at.desc().nullslast(), Repository.id.asc())
    rows = session.execute(statement.offset((page - 1) * page_size).limit(page_size)).all()
    return rows, total


def get_repository(session: Session, slug: str):
    statement = (
        select(Resource, Repository)
        .join(Repository, Resource.repository_id == Repository.id)
        .options(selectinload(Resource.category_links).selectinload(ResourceCategory.category))
        .where(
            Resource.slug == slug,
            Resource.kind == "repository",
            Resource.publication_status == "published",
        )
    )
    return session.execute(statement).first()
