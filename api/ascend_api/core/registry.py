"""Imports every module's tables so metadata is complete. Used by migrations, the CLI and the drift test."""

from ascend_api.modules.academic import models as academic
from ascend_api.modules.assessment import models as assessment
from ascend_api.modules.cortex import models as cortex
from ascend_api.modules.identity import models as identity
from ascend_api.modules.learning import models as learning
from ascend_api.modules.materials import models as materials
from ascend_api.modules.memory import models as memory
from ascend_api.modules.planner import models as planner
from ascend_api.modules.simulation import models as simulation
from ascend_api.modules.studio import models as studio

from .models import Base

ALL = (academic, assessment, cortex, identity, learning, materials, memory, planner, simulation, studio)
metadata = Base.metadata
