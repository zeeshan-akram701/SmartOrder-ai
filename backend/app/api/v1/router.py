from fastapi import APIRouter

from app.api.v1 import catalogue, health, intake, orders

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(catalogue.router)
api_router.include_router(intake.router)
api_router.include_router(orders.router)
