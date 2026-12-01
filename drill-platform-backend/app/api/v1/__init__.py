from fastapi import APIRouter

from app.api.v1 import auth, customers, deployments, range_api, scenarios, solutions, sync, workbench

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(range_api.router)
api_router.include_router(customers.router)
api_router.include_router(scenarios.router)
api_router.include_router(solutions.router)
api_router.include_router(deployments.router)
api_router.include_router(workbench.router)
api_router.include_router(sync.router)
