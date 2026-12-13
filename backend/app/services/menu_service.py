import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import bad_request, conflict, not_found
from app.models import Category, Product


def get_category(db: Session, rid: uuid.UUID, cid: uuid.UUID) -> Category:
    c = db.scalar(select(Category).where(Category.id == cid, Category.restaurant_id == rid))
    if not c:
        raise not_found("Category")
    return c


def get_product(db: Session, rid: uuid.UUID, pid: uuid.UUID) -> Product:
    p = db.scalar(select(Product).where(Product.id == pid, Product.restaurant_id == rid))
    if not p:
        raise not_found("Product")
    return p


def validate_category_for_product(db: Session, rid, cid) -> Category:
    c = get_category(db, rid, cid)  # tenant-scoped: other restaurants' categories are "not found"
    if not c.is_active:
        raise bad_request("Category is inactive")
    return c


def delete_category(db: Session, rid, cid) -> str:
    c = get_category(db, rid, cid)
    has_products = db.scalar(select(func.count()).select_from(Product).where(Product.category_id == c.id, Product.is_active.is_(True)))
    if has_products:
        raise conflict("Move or delete this category's products first, or deactivate the category instead", "category_has_products")
    c.is_active = False  # soft delete: history keeps its reference
    return "deactivated"
