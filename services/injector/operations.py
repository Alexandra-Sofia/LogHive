import logging
import os

from kubernetes.client.rest import ApiException

from k8s_client import delete_pod, exec_in_pod, pod_name
from schemas import DropRequestsRequest, FaultTarget, KillPodRequest, NetworkDelayRequest, PodAction


"""
Loghive fault injection operations.

Implements the three fault injection primitives:

    * pod kill / restart   -- deletes a MongoDB StatefulSet pod
    * network delay        -- applies tc netem delay on the pod's eth0 interface
    * request drop         -- applies tc netem random packet drop on the pod's eth0 interface

StatefulSet names are resolved from environment variables so the injector is
portable across different Helm release names.
"""

_STRONG_STATEFULSET = os.getenv("STATEFULSET_STRONG", "loghive-mongo-strong")
_EVENTUAL_STATEFULSET = os.getenv("STATEFULSET_EVENTUAL", "loghive-mongo-eventual")
_MONGO_CONTAINER = os.getenv("MONGO_CONTAINER", "mongodb")

logger = logging.getLogger(__name__)


def _statefulset_name(target: FaultTarget) -> str:
    """
    Resolve the StatefulSet name for a given consistency tier target.

    :param target: FaultTarget enum value.
    :return: str
    """
    return _STRONG_STATEFULSET if target == FaultTarget.STRONG else _EVENTUAL_STATEFULSET


def kill_pod(request: KillPodRequest) -> str:
    """
    Delete or restart a MongoDB pod by index.

    Deleting a StatefulSet pod triggers an automatic restart managed by
    Kubernetes. The distinction between kill and restart is only semantic
    at this layer -- both result in a pod deletion.

    :param request: KillPodRequest
    :return: str
    """
    statefulset = _statefulset_name(request.target)
    target_pod = pod_name(statefulset, request.pod_index)

    delete_pod(target_pod)

    action_label = "killed" if request.action == PodAction.KILL else "restarted"
    detail = f"Pod {target_pod} {action_label}."
    logger.info(detail)
    return detail


def inject_network_delay(request: NetworkDelayRequest) -> str:
    """
    Apply or clear a tc netem network delay on a MongoDB pod's eth0 interface.

    A delay_ms of 0 clears all existing tc rules on the interface.

    :param request: NetworkDelayRequest
    :return: str
    """
    statefulset = _statefulset_name(request.target)
    target_pod = pod_name(statefulset, request.pod_index)

    clear_command = ["tc", "qdisc", "del", "dev", "eth0", "root"]
    try:
        exec_in_pod(target_pod, _MONGO_CONTAINER, clear_command)
    except ApiException:
        pass

    if request.delay_ms == 0:
        detail = f"Network delay cleared on {target_pod}."
        logger.info(detail)
        return detail

    apply_command = [
        "tc", "qdisc", "add", "dev", "eth0", "root", "netem",
        "delay", f"{request.delay_ms}ms", f"{request.jitter_ms}ms",
    ]
    exec_in_pod(target_pod, _MONGO_CONTAINER, apply_command)

    detail = f"Applied {request.delay_ms}ms delay (jitter {request.jitter_ms}ms) on {target_pod}."
    logger.info(detail)
    return detail


def inject_request_drop(request: DropRequestsRequest) -> str:
    """
    Apply or clear a tc netem random packet drop on a MongoDB pod's eth0 interface.

    A drop_percent of 0 clears all existing tc rules on the interface.

    :param request: DropRequestsRequest
    :return: str
    """
    statefulset = _statefulset_name(request.target)

    results = []
    for index in range(3):
        target_pod = pod_name(statefulset, index)

        clear_command = ["tc", "qdisc", "del", "dev", "eth0", "root"]
        try:
            exec_in_pod(target_pod, _MONGO_CONTAINER, clear_command)
        except ApiException:
            pass

        if request.drop_percent > 0:
            apply_command = [
                "tc", "qdisc", "add", "dev", "eth0", "root", "netem",
                "loss", f"{request.drop_percent}%",
            ]
            exec_in_pod(target_pod, _MONGO_CONTAINER, apply_command)
            results.append(f"{target_pod}: {request.drop_percent}% drop applied")
        else:
            results.append(f"{target_pod}: drop cleared")

    detail = ", ".join(results)
    logger.info(detail)
    return detail

