from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


"""
Loghive fault injector schemas.

Defines the request and response models for all fault injection operations
supported by the injector service.
"""


class FaultTarget(str, Enum):
    """Identifies which MongoDB replica set to target."""

    STRONG = "strong"
    EVENTUAL = "eventual"


class PodAction(str, Enum):
    """Pod lifecycle actions available via the injector."""

    KILL = "kill"
    RESTART = "restart"


class KillPodRequest(BaseModel):
    """Request body for pod kill and restart operations."""

    target: FaultTarget = Field(..., description="Replica set to target: strong or eventual.")
    pod_index: int = Field(
        ...,
        ge=0,
        le=2,
        description="MongoDB StatefulSet pod index (0=primary, 1-2=secondary).",
    )
    action: PodAction = Field(PodAction.KILL, description="Kill or restart the pod.")


class NetworkDelayRequest(BaseModel):
    """Request body for network delay injection."""

    target: FaultTarget = Field(..., description="Replica set to target.")
    pod_index: int = Field(..., ge=0, le=2, description="Pod index to apply delay to.")
    delay_ms: int = Field(..., ge=0, le=5000, description="Delay in milliseconds (0 to clear).")
    jitter_ms: int = Field(0, ge=0, le=1000, description="Jitter in milliseconds.")


class DropRequestsRequest(BaseModel):
    """Request body for request drop injection."""

    target: FaultTarget = Field(..., description="Replica set to target.")
    drop_percent: int = Field(..., ge=0, le=100, description="Percentage of requests to drop (0 to clear).")


class ScenarioName(str, Enum):
    """Pre-defined fault scenarios."""

    A = "A"
    B = "B"
    C = "C"


class ScenarioRequest(BaseModel):
    """Request body for running a pre-defined fault scenario."""

    scenario: ScenarioName = Field(..., description="Scenario identifier.")
    target: FaultTarget = Field(
        FaultTarget.EVENTUAL,
        description="Target replica set for scenarios that support it.",
    )


class FaultResult(BaseModel):
    """Standard response for all fault injection operations."""

    ok: bool
    operation: str
    detail: Optional[str] = None

