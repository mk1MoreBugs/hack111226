"""Import every model module so `Base.metadata` is complete for Alembic autogenerate."""

from app.core import models  # noqa: F401,F811
from app.modules.diagnostic import models  # noqa: F401,F811
from app.modules.learning import models  # noqa: F401,F811
from app.modules.matching import models  # noqa: F401,F811
from app.modules.pilots_escrow import models  # noqa: F401,F811
from app.modules.sandbox import models  # noqa: F401,F811
