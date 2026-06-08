import logging

from fastapi import FastAPI, HTTPException
from kubernetes.client.rest import ApiException

from operations import inject_network_delay, inject_request_drop, kill_pod
from scenarios import run_scenario
from schemas import (
    DropRequestsRequest,
    FaultResult,
    KillPodRequest,
    NetworkDelayRequest,
    ScenarioRequest,
)


"""
Loghive fault injector API.

Exposes endpoints to inject controlled faults into the Loghive Kubernetes
cluster for distributed systems experiment purposes:

    POST /fault/kill-pod          -- kill or restart a MongoDB pod
    POST /fault/network-delay     -- inject or clear tc netem delay on a pod
    POST /fault/drop-requests     -- inject or clear packet drop on a replica set
    POST /fault/scenario          -- run a pre-defined experiment scenario
    GET  /health                  -- liveness check
"""

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Loghive Fault Injector", version="1.0.0")


@app.get("/health")
def health() -> dict[str, bool]:
    """
    Liveness check endpoint.

    :return: dict[str, bool]
    """
    return {"ok": True}


@app.post("/fault/kill-pod", response_model=FaultResult)
def fault_kill_pod(request: KillPodRequest) -> FaultResult:
    """
    Kill or restart a MongoDB StatefulSet pod by target and pod index.

    :param request: KillPodRequest
    :return: FaultResult
    """
    try:
        detail = kill_pod(request)
        return FaultResult(ok=True, operation="kill_pod", detail=detail)
    except ApiException as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/fault/network-delay", response_model=FaultResult)
def fault_network_delay(request: NetworkDelayRequest) -> FaultResult:
    """
    Inject or clear a tc netem network delay on a MongoDB pod.

    Send delay_ms=0 to clear existing rules.

    :param request: NetworkDelayRequest
    :return: FaultResult
    """
    try:
        detail = inject_network_delay(request)
        return FaultResult(ok=True, operation="network_delay", detail=detail)
    except ApiException as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/fault/drop-requests", response_model=FaultResult)
def fault_drop_requests(request: DropRequestsRequest) -> FaultResult:
    """
    Inject or clear random packet drop across all pods in a replica set.

    Send drop_percent=0 to clear existing rules.

    :param request: DropRequestsRequest
    :return: FaultResult
    """
    try:
        detail = inject_request_drop(request)
        return FaultResult(ok=True, operation="drop_requests", detail=detail)
    except ApiException as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/fault/scenario", response_model=FaultResult)
async def fault_scenario(request: ScenarioRequest) -> FaultResult:
    """
    Run a pre-defined fault scenario (A, B, or C).

    Scenario A: Kill a secondary in the target replica set, observe staleness.
    Scenario B: Inject 500ms delay on the strong primary, observe write latency.
    Scenario C: Kill the strong primary, observe failover and re-election time.

    :param request: ScenarioRequest
    :return: FaultResult
    """
    try:
        steps = await run_scenario(request)
        detail = " | ".join(s["detail"] for s in steps)
        return FaultResult(ok=True, operation=f"scenario_{request.scenario.value}", detail=detail)
    except ApiException as exc:
        raise HTTPException(status_code=500, detail=str(exc))

