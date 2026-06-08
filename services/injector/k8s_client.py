import logging
import os

from kubernetes import client, config
from kubernetes.client.rest import ApiException
from kubernetes.stream import stream


"""
Loghive Kubernetes client.

Wraps the kubernetes Python client to expose the pod operations needed by the
fault injector:

    * delete a pod (triggers StatefulSet restart)
    * exec a command inside a pod (used for tc netem network delay)

The client loads in-cluster configuration when running inside Kubernetes and
falls back to the local kubeconfig for development.
"""

_NAMESPACE = os.getenv("K8S_NAMESPACE", "loghive")

logger = logging.getLogger(__name__)


def _load_config() -> None:
    """
    Load Kubernetes client configuration.

    Uses in-cluster config when the service account token is present,
    falls back to local kubeconfig otherwise.

    :return: None
    """
    try:
        config.load_incluster_config()
    except config.ConfigException:
        config.load_kube_config()


_load_config()

_core = client.CoreV1Api()


def delete_pod(pod_name: str) -> None:
    """
    Delete a pod by name, triggering a StatefulSet-managed restart.

    :param pod_name: Full pod name including the StatefulSet index suffix.
    :return: None
    """
    try:
        _core.delete_namespaced_pod(name=pod_name, namespace=_NAMESPACE)
        logger.info("Deleted pod %s in namespace %s", pod_name, _NAMESPACE)
    except ApiException as exc:
        logger.error("Failed to delete pod %s: %s", pod_name, exc)
        raise


def exec_in_pod(pod_name: str, container: str, command: list[str]) -> str:
    """
    Execute a command inside a running pod container.

    :param pod_name: Full pod name.
    :param container: Container name within the pod.
    :param command: Command and arguments as a list.
    :return: str
    """
    try:
        response = stream(
            _core.connect_get_namespaced_pod_exec,
            name=pod_name,
            namespace=_NAMESPACE,
            container=container,
            command=command,
            stderr=True,
            stdin=False,
            stdout=True,
            tty=False,
        )
        logger.info("Exec in %s: %s -> %s", pod_name, command, response)
        return response
    except ApiException as exc:
        logger.error("Failed to exec in pod %s: %s", pod_name, exc)
        raise


def pod_name(statefulset_name: str, index: int) -> str:
    """
    Construct the full pod name for a StatefulSet pod by index.

    Format: <statefulset-name>-<index>

    :param statefulset_name: Name of the StatefulSet.
    :param index: Pod ordinal index.
    :return: str
    """
    return f"{statefulset_name}-{index}"

