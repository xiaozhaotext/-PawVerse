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

from .pet_honors import router as pet_honors_router
router.include_router(pet_honors_router)
