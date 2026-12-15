from fastapi import APIRouter, Depends
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.errors import bad_request
from app.dependencies.auth import Tenant, get_tenant
from app.schemas.restaurant import RestaurantOut, RestaurantUpdate, SettingsOut, SettingsUpdate
from app.models import OrderItem
from app.services import audit
from app.utils import imagekit

router = APIRouter(tags=["restaurant"])


def check_image_url(url: str | None) -> None:
    """Only accept image URLs hosted on our ImageKit endpoint (when configured)."""
    if url and settings.IMAGEKIT_URL_ENDPOINT and not url.startswith(settings.IMAGEKIT_URL_ENDPOINT):
        raise bad_request("Image must be uploaded through the app", "invalid_image_url")
    if url and not url.lower().startswith("https://"):
        raise bad_request("Image URL must be https", "invalid_image_url")


@router.get("/restaurant", response_model=RestaurantOut)
def get_restaurant(t: Tenant = Depends(get_tenant)):
    return t.restaurant


@router.put("/restaurant", response_model=RestaurantOut)
def update_restaurant(data: RestaurantUpdate, t: Tenant = Depends(get_tenant), db: Session = Depends(get_db)):
    values = data.model_dump(exclude_unset=True)
    if "logo_url" in values:
        check_image_url(values["logo_url"])
    for k, v in values.items():
        setattr(t.restaurant, k, v)
    audit.log_action(db, "restaurant.updated", actor_id=t.user.id, restaurant_id=t.id, entity_type="restaurant", entity_id=t.id, details={"fields": list(values)})
    db.commit()
    return t.restaurant


@router.get("/restaurant/settings", response_model=SettingsOut)
def get_settings(t: Tenant = Depends(get_tenant)):
    return t.settings


@router.put("/restaurant/settings", response_model=SettingsOut)
def update_settings(data: SettingsUpdate, t: Tenant = Depends(get_tenant), db: Session = Depends(get_db)):
    values = data.model_dump(exclude_unset=True)
    for k, v in values.items():
        if v is not None or k == "receipt_footer":
            setattr(t.settings, k, v)
    if values.get("kitchen_enabled") is False:
        # nothing will ever mark these served, so drop them from every screen
        db.execute(update(OrderItem).where(OrderItem.restaurant_id == t.id, OrderItem.kitchen_status != "served").values(kitchen_status="served"))
    # Only affects NEW bills: finalized bills store their own tax snapshot.
    audit.log_action(db, "restaurant.settings_updated", actor_id=t.user.id, restaurant_id=t.id, entity_type="settings", entity_id=t.settings.id,
                     details={k: str(v) for k, v in values.items()})
    db.commit()
    return t.settings


@router.get("/uploads/imagekit-auth")
def imagekit_auth(t: Tenant = Depends(get_tenant)):
    if not settings.IMAGEKIT_PRIVATE_KEY:
        raise bad_request("Image uploads are not configured", "uploads_disabled")
    return imagekit.auth_parameters()
