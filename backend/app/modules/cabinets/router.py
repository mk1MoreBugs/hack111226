from fastapi import APIRouter

from app.modules.cabinets.customer.router import router as customer_router
from app.modules.cabinets.demo import router as demo_router
from app.modules.cabinets.operator.router import router as operator_router
from app.modules.cabinets.performer.router import router as performer_router

router = APIRouter()
router.include_router(customer_router)
router.include_router(performer_router)
router.include_router(operator_router)
router.include_router(demo_router)
