from fastapi import APIRouter

from app.api.v1 import auth, health, materials, orders, reports, requests, suppliers

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(suppliers.router)
api_router.include_router(materials.router)
api_router.include_router(requests.router)
api_router.include_router(orders.router)
api_router.include_router(reports.router)
