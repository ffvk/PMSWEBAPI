from fastapi import APIRouter
from app.api.routes import auth,seed
from app.modules.role import role_router
from app.modules.user import user_router
from app.modules.subscription_plan import subscriptionPlan_router
from app.modules.menu import menu_router
from app.modules.menu_privilege import menuPrivilege_router
from app.modules.menuPermissions import menuPermission_router
from app.modules.country import country_router
from app.modules.state import state_router
from app.modules.city import city_router
from app.modules.imageFiles import imageFile_router
from app.modules.userUsaseList import userUsaseList_router
from app.modules.subscriptionEndDate import subscriptionEndDate_router
from app.modules.paymentHistory import paymentHistory_router
from app.modules.feedBack import feedBack_router
from app.modules.dicomViewer import dicomViewer_router






routes = APIRouter()

routes.include_router(seed.router, prefix="/seed", tags=["Seed"])
routes.include_router(auth.router, prefix="/auth", tags=["Auth"])
routes.include_router(role_router.router, prefix="/roles", tags=["Roles"])
routes.include_router(user_router.router, prefix="/users", tags=["Users"])
routes.include_router(subscriptionPlan_router.router, prefix="/subscription_plans", tags=["Subscription Plans"])
routes.include_router(menu_router.router, prefix="/menu", tags=["Menus"])
routes.include_router(menuPrivilege_router.router, prefix="/menu_privilege", tags=["Menu Privileges"])
routes.include_router(menuPermission_router.router, prefix="/menu_permission_router", tags=["Menu Permissions"])
# routes.include_router(country_router.router, prefix="/country", tags=["Countries"])
# routes.include_router(state_router.router, prefix="/state", tags=["States"])
# routes.include_router(city_router.router, prefix="/city", tags=["Cities"])
routes.include_router(imageFile_router.router, prefix="/image_file", tags=["Upload Image Files"])
routes.include_router(userUsaseList_router.router, prefix="/user_usase_list", tags=["User Usase Lists"])
routes.include_router(subscriptionEndDate_router.router, prefix="/subscription_schedule_job", tags=["Subscription Schedule Job"])
routes.include_router(paymentHistory_router.router, prefix="/paymentHistory", tags=["Payment History"])
routes.include_router(feedBack_router.router, prefix="/feedback", tags=["Feed Back"])
routes.include_router(dicomViewer_router.router, prefix="/dicom_viewer", tags=["Dicom Viewer"])








