from .deps import router
from .identity import *
from .pets import *
from .media import *
from .models import *
from .companionship import *
from .community import *
# Mount the admin API after all wildcard imports so the exported package router
# is the final shared /api router and the management routes cannot be shadowed.
from .admin import router as admin_router, public_router
router.include_router(admin_router)

from .events import router as event_router
router.include_router(event_router)

from .marathons import router as marathon_router
router.include_router(marathon_router)

from .commerce import router as commerce_router, admin_router as commerce_admin_router
router.include_router(commerce_router)
router.include_router(commerce_admin_router)
from .cart import router as cart_router
router.include_router(cart_router)

from .memorial_leads import router as memorial_lead_router, admin_router as memorial_lead_admin_router
router.include_router(memorial_lead_router)
router.include_router(memorial_lead_admin_router)

from .memorial_pages import router as memorial_pages_router
router.include_router(memorial_pages_router)
