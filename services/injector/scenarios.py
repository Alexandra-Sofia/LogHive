import asyncio
import logging
import time

from operations import inject_network_delay, inject_request_drop, kill_pod
from schemas import (
    DropRequestsRequest,
    FaultTarget,
    NetworkDelayRequest,
    KillPodRequest,
    PodAction,
    ScenarioName,
    ScenarioRequest,
)


"""
Loghive pre-defined fault scenarios.

Each scenario runs a scripted sequence of fault injection steps with controlled
timing, designed to produce measurable and reproducible experiment results.

Scenario A -- Secondary node loss (eventual tier)
    Kill a secondary MongoDB pod in the eventual replica set.
    Measures read staleness under eventual consistency with a degraded replica set.

Scenario B -- Network delay under strong consistency
    Inject 500ms network delay on the strong replica set primary.
    Measures write latency inflation under majority writeConcern.

Scenario C -- Primary failover (strong tier)
    Kill the primary MongoDB pod in the strong replica set.
    Measures failover time and the availability gap during re-election.
"""

_SCENARIO_WAIT_SECONDS = 30

logger = logging.getLogger(__name__)


def _step(label: str, detail: str) -> dict:
    """
    Build a structured scenario step log entry.

    :param label: Step label.
    :param detail: Step detail string.
    :return: dict
    """
    return {"step": label, "detail": detail, "ts": time.time()}


async def run_scenario_a(target: FaultTarget) -> list[dict]:
    """
    Scenario A: Secondary node loss on the target replica set.

    Kills secondary pod at index 1, waits for observation window, then restarts.

    :param target: FaultTarget replica set to affect.
    :return: list[dict]
    """
    steps = []
    logger.info("Scenario A: starting secondary kill on %s", target.value)

    detail = kill_pod(KillPodRequest(target=target, pod_index=1, action=PodAction.KILL))
    steps.append(_step("kill_secondary", detail))

    await asyncio.sleep(_SCENARIO_WAIT_SECONDS)
    steps.append(_step("observation_window", f"Waited {_SCENARIO_WAIT_SECONDS}s for staleness observation."))

    detail = kill_pod(KillPodRequest(target=target, pod_index=1, action=PodAction.RESTART))
    steps.append(_step("restart_secondary", detail))

    logger.info("Scenario A: complete")
    return steps


async def run_scenario_b(target: FaultTarget) -> list[dict]:
    """
    Scenario B: Network delay injection on the strong replica set primary.

    Applies 500ms delay with 50ms jitter on pod 0 (primary), waits for
    observation window, then clears the delay.

    :param target: FaultTarget replica set to affect.
    :return: list[dict]
    """
    steps = []
    logger.info("Scenario B: injecting network delay on %s primary", target.value)

    detail = inject_network_delay(
        NetworkDelayRequest(target=target, pod_index=0, delay_ms=500, jitter_ms=50)
    )
    steps.append(_step("apply_delay", detail))

    await asyncio.sleep(_SCENARIO_WAIT_SECONDS)
    steps.append(_step("observation_window", f"Waited {_SCENARIO_WAIT_SECONDS}s for latency observation."))

    detail = inject_network_delay(
        NetworkDelayRequest(target=target, pod_index=0, delay_ms=0, jitter_ms=0)
    )
    steps.append(_step("clear_delay", detail))

    logger.info("Scenario B: complete")
    return steps


async def run_scenario_c(target: FaultTarget) -> list[dict]:
    """
    Scenario C: Primary node failover on the strong replica set.

    Kills primary pod at index 0, waits for the MongoDB re-election window,
    then confirms the scenario is complete. The replica set self-heals.

    :param target: FaultTarget replica set to affect (typically strong).
    :return: list[dict]
    """
    steps = []
    logger.info("Scenario C: primary failover on %s", target.value)

    detail = kill_pod(KillPodRequest(target=target, pod_index=0, action=PodAction.KILL))
    steps.append(_step("kill_primary", detail))

    await asyncio.sleep(_SCENARIO_WAIT_SECONDS)
    steps.append(_step("election_window", f"Waited {_SCENARIO_WAIT_SECONDS}s for re-election to complete."))

    steps.append(_step("self_heal", "Replica set re-election managed by MongoDB. No manual restart needed."))

    logger.info("Scenario C: complete")
    return steps


async def run_scenario(request: ScenarioRequest) -> list[dict]:
    """
    Dispatch and execute a named fault scenario.

    :param request: ScenarioRequest with scenario name and target.
    :return: list[dict]
    """
    if request.scenario == ScenarioName.A:
        return await run_scenario_a(request.target)
    if request.scenario == ScenarioName.B:
        return await run_scenario_b(request.target)
    if request.scenario == ScenarioName.C:
        return await run_scenario_c(FaultTarget.STRONG)
    raise ValueError(f"Unknown scenario: {request.scenario}")

