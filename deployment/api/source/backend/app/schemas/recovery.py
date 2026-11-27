from typing import Literal

from pydantic import BaseModel, ConfigDict


class RecoverySimulationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scenario_id: Literal["SCN-004"]