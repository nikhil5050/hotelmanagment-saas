"""Guest (no login) endpoints behind the table QR code.

Security model: the QR carries an unguessable per-table token. The token resolves to exactly one
table of one restaurant; nothing the client sends is trusted for tenancy. Guests can read the menu,
place/add an order for THEIR table and ask for the bill - they can never edit/remove/cancel items,
apply discounts or see other tables. Rate-limited per IP and per table.
"""
from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import AppError, bad_request, not_found, subscription_required
from app.dependencies.auth import Tenant, client_ip
from app.models import Category, Order, Product, Restaurant, RestaurantSettings, RestaurantTable
from app.schemas.public import GuestOrderIn, PublicCategory, PublicMenu, PublicOrder
from app.services import order_service, subscription_service
from app.utils.ratelimit import limiter

router = APIRouter(prefix="/public/t", tags=["public"])


def _resolve(db: Session, token: str) -> tuple[RestaurantTable, Tenant]:
    table = db.scalar(select(RestaurantTable).where(RestaurantTable.qr_token == token))
    if not table or not table.is_active:
        raise not_found("Table")  # same answer for unknown, regenerated and deactivated QR codes
    restaurant = db.get(Restaurant, table.restaurant_id)
    st = db.scalar(select(RestaurantSettings).where(RestaurantSettings.restaurant_id == restaurant.id))
    sub = subscription_service.get_subscription(db, restaurant.id)
    return table, Tenant(user=None, restaurant=restaurant, settings=st, subscription=sub)


def _can_order(t: Tenant) -> bool:
    return t.restaurant.is_active and subscription_service.effective_status(t.subscription) in subscription_service.WRITE_STATUSES


def _require_can_order(t: Tenant) -> None:
    if not _can_order(t):
        raise subscription_required("Online ordering is unavailable right now. Please ask our staff.")


def _public_order(order: Order | None) -> PublicOrder | None:
    if order is None:
        return None
    return PublicOrder(
        order_number=order.order_number, status=order.status, kitchen_stage=order.kitchen_stage, subtotal=order.subtotal,
        items=[i for i in order.items if not i.is_cancelled and i.product_id is not None],
    )


@router.get("/{token}", response_model=PublicMenu)
def view_menu(token: str, request: Request, db: Session = Depends(get_db)):
    limiter.check(f"pub-menu:{client_ip(request)}", 120, 60)
    table, t = _resolve(db, token)
    cats = db.scalars(select(Category).where(Category.restaurant_id == t.id, Category.is_active.is_(True)).order_by(Category.display_order, Category.name)).all()
    prods = db.scalars(select(Product).where(Product.restaurant_id == t.id, Product.is_active.is_(True)).order_by(Product.name)).all()
    out = []
    for c in cats:
        items = [p for p in prods if p.category_id == c.id]
        if items:
            out.append(PublicCategory(id=c.id, name=c.name, description=c.description, products=items))
    order = order_service.active_order_for_table(db, t.id, table.id)
    return PublicMenu(
        restaurant_name=t.restaurant.name, logo_url=t.restaurant.logo_url, currency=t.settings.currency,
        table_number=table.table_number, kitchen_enabled=t.settings.kitchen_enabled, can_order=_can_order(t), categories=out, order=_public_order(order),
    )


@router.post("/{token}/orders", response_model=PublicOrder, status_code=201)
def place_order(token: str, data: GuestOrderIn, request: Request, db: Session = Depends(get_db)):
    ip = client_ip(request)
    limiter.check(f"pub-order:{ip}", 20, 600)
    limiter.check(f"pub-order-table:{token}", 40, 600)
    table, t = _resolve(db, token)
    _require_can_order(t)
    for _ in range(2):  # a staff member may open the table's order at the same moment; fall back to adding to it
        existing = order_service.active_order_for_table(db, t.id, table.id)
        try:
            if existing:
                order = order_service.add_items(db, t, existing.id, data.items)
            else:
                order = order_service.create_order(db, t, table.id, data.items, "dine_in", data.customer_name, None, source="qr")
            db.commit()
            return _public_order(order_service.get_order(db, t.id, order.id))
        except AppError as e:
            db.rollback()
            if e.code != "table_occupied":
                raise
    raise bad_request("Could not place the order. Please try again.")


@router.post("/{token}/request-bill", response_model=PublicOrder)
def request_bill(token: str, request: Request, db: Session = Depends(get_db)):
    limiter.check(f"pub-bill:{client_ip(request)}", 20, 600)
    table, t = _resolve(db, token)
    _require_can_order(t)
    order = order_service.active_order_for_table(db, t.id, table.id)
    if not order:
        raise bad_request("There is no running order on this table.", "no_active_order")
    order_service.request_bill(db, t, order.id)
    db.commit()
    return _public_order(order_service.get_order(db, t.id, order.id))
