from fastapi import APIRouter

from app.api.v1 import analytics, auth, business, counters, public, queue_staff, services

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(business.router)
api_router.include_router(services.router)
api_router.include_router(counters.router)
api_router.include_router(public.router)
api_router.include_router(queue_staff.router)
api_router.include_router(analytics.router)
