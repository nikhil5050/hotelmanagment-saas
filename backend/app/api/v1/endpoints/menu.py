import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.v1.endpoints.restaurant import check_image_url
from app.core.database import get_db
from app.dependencies.auth import Tenant, get_tenant
from app.models import Category, Product
from app.schemas.common import Message, Page
from app.schemas.menu import AvailabilityIn, CategoryIn, CategoryOut, ProductIn, ProductOut
from app.services import audit, menu_service

router = APIRouter(tags=["menu"])


# ---------------------------------------------------------------- categories
@router.get("/categories", response_model=list[CategoryOut])
def list_categories(include_inactive: bool = False, t: Tenant = Depends(get_tenant), db: Session = Depends(get_db)):
    q = select(Category).where(Category.restaurant_id == t.id)
    if not include_inactive:
        q = q.where(Category.is_active.is_(True))
    return db.scalars(q.order_by(Category.display_order, Category.name)).all()


@router.post("/categories", response_model=CategoryOut, status_code=201)
def create_category(data: CategoryIn, t: Tenant = Depends(get_tenant), db: Session = Depends(get_db)):
    check_image_url(data.image_url)
    c = Category(restaurant_id=t.id, **data.model_dump())
    db.add(c)
    db.commit()
    return c


@router.put("/categories/{category_id}", response_model=CategoryOut)
def update_category(category_id: uuid.UUID, data: CategoryIn, t: Tenant = Depends(get_tenant), db: Session = Depends(get_db)):
    c = menu_service.get_category(db, t.id, category_id)
    check_image_url(data.image_url)
    for k, v in data.model_dump().items():
        setattr(c, k, v)
    db.commit()
    return c


@router.delete("/categories/{category_id}", response_model=Message)
def delete_category(category_id: uuid.UUID, t: Tenant = Depends(get_tenant), db: Session = Depends(get_db)):
    result = menu_service.delete_category(db, t.id, category_id)
    db.commit()
    return Message(message=f"Category {result}")


# ---------------------------------------------------------------- products
@router.get("/products", response_model=Page[ProductOut])
def list_products(
    q: str | None = None, category_id: uuid.UUID | None = None, available_only: bool = False,
    page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200),
    t: Tenant = Depends(get_tenant), db: Session = Depends(get_db),
):
    cond = [Product.restaurant_id == t.id, Product.is_active.is_(True)]
    if q:
        cond.append(Product.name.ilike(f"%{q.strip()}%"))
    if category_id:
        cond.append(Product.category_id == category_id)
    if available_only:
        cond.append(Product.is_available.is_(True))
    total = db.scalar(select(func.count()).select_from(Product).where(*cond)) or 0
    items = db.scalars(select(Product).where(*cond).order_by(Product.name).offset((page - 1) * page_size).limit(page_size)).all()
    return Page(items=items, total=total, page=page, page_size=page_size)


@router.post("/products", response_model=ProductOut, status_code=201)
def create_product(data: ProductIn, t: Tenant = Depends(get_tenant), db: Session = Depends(get_db)):
    menu_service.validate_category_for_product(db, t.id, data.category_id)
    check_image_url(data.image_url)
    p = Product(restaurant_id=t.id, **data.model_dump())
    db.add(p)
    db.commit()
    return p


@router.get("/products/{product_id}", response_model=ProductOut)
def get_product(product_id: uuid.UUID, t: Tenant = Depends(get_tenant), db: Session = Depends(get_db)):
    return menu_service.get_product(db, t.id, product_id)


@router.put("/products/{product_id}", response_model=ProductOut)
def update_product(product_id: uuid.UUID, data: ProductIn, t: Tenant = Depends(get_tenant), db: Session = Depends(get_db)):
    p = menu_service.get_product(db, t.id, product_id)
    menu_service.validate_category_for_product(db, t.id, data.category_id)
    check_image_url(data.image_url)
    old_price = p.price
    for k, v in data.model_dump().items():
        setattr(p, k, v)
    if old_price != p.price:  # existing orders/bills keep their snapshot; only new orders use the new price
        audit.log_action(db, "product.price_changed", actor_id=t.user.id, restaurant_id=t.id, entity_type="product", entity_id=p.id, details={"from": str(old_price), "to": str(p.price)})
    db.commit()
    return p


@router.delete("/products/{product_id}", response_model=Message)
def delete_product(product_id: uuid.UUID, t: Tenant = Depends(get_tenant), db: Session = Depends(get_db)):
    p = menu_service.get_product(db, t.id, product_id)
    p.is_active = False  # soft delete: old orders/bills reference snapshots anyway
    p.is_available = False
    db.commit()
    return Message(message="Product removed from menu")


@router.patch("/products/{product_id}/availability", response_model=ProductOut)
def set_availability(product_id: uuid.UUID, data: AvailabilityIn, t: Tenant = Depends(get_tenant), db: Session = Depends(get_db)):
    p = menu_service.get_product(db, t.id, product_id)
    p.is_available = data.is_available
    db.commit()
    return p
