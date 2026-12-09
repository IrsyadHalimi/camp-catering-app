from fastapi import APIRouter

from app.api.v1.endpoints import analytics, auth, catering, masters, mess, rbac, vehicles

api_router = APIRouter()
api_router.include_router(auth.router, prefix="/auth", tags=["Auth"])
api_router.include_router(rbac.router, tags=["RBAC & Users"])
api_router.include_router(masters.router, prefix="/masters", tags=["Master Data"])
api_router.include_router(mess.router, prefix="/mess", tags=["Mess Bookings"])
api_router.include_router(catering.router, prefix="/catering", tags=["Meal Box Catering"])
api_router.include_router(vehicles.router, prefix="/vehicles", tags=["Light Vehicles (LV)"])
api_router.include_router(analytics.router, tags=["Analytics & Search"])
