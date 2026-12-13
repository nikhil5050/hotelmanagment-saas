from fastapi import APIRouter

from app.api.v1.endpoints import admin, auth, billing, kitchen, menu, orders, reports, restaurant, subscription, tables

api_router = APIRouter()
for r in (auth.router, restaurant.router, menu.router, tables.router, orders.router, kitchen.router, billing.router, reports.router, subscription.router, admin.router):
    api_router.include_router(r)
