from .deps import router
from .identity import *
from .pets import *
from .media import *
from .models import *
from .companionship import *
from .admin import router as admin_router, public_router
router.include_router(admin_router)
from .community import *
