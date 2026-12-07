"""Dataset loader for EnterpriseOps-Gym v1.1 Harbor tasks."""

import hashlib
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from inspect_ai.dataset import MemoryDataset, Sample
from inspect_ai.model import ChatMessageSystem, ChatMessageUser
from inspect_ai.util import (
    ComposeBuild,
    ComposeConfig,
    ComposeService,
    SandboxEnvironmentSpec,
)

from inspect_swallow._harbor.loader import load_hub_tasks

PACKAGE_NAME = "servicenow-ai-org/enterpriseops-gym-v1-1"
PACKAGE_REF = "1.0.0"

ALL_DOMAINS: tuple[str, ...] = ("csm", "hr", "itsm")
_SERVER_NAME_TO_DOMAIN: dict[str, str] = {
    "sn-csm": "csm",
    "sn-hr": "hr",
    "sn-itsm": "itsm",
}

_DOCKER_DIR = Path(__file__).parent / "docker"


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def _build_domain_compose_config(
    domain: str,
    compose_extensions: dict[str, Any] | None = None,
) -> ComposeConfig:
    dockerfile_dir = _DOCKER_DIR / domain
    dockerfile_path = dockerfile_dir / "Dockerfile"
    if not dockerfile_path.is_file():
        raise FileNotFoundError(f"Missing Dockerfile for domain '{domain}': {dockerfile_path}")

    content_hash = hashlib.sha256(dockerfile_path.read_bytes()).hexdigest()[:12]
    service = ComposeService(
        image=f"inspect-swallow-eops-{domain}:{content_hash}",
        build=ComposeBuild(context=str(dockerfile_dir)),
        command="sleep infinity",
        init=True,
        cpus=1,
        mem_limit="1024m",
    )
    compose_config = ComposeConfig(services={"default": service})

    x_daytona: dict[str, Any] = {
        "resources": {"cpu": 1, "memory": 1, "disk": 3},
    }
    setattr(compose_config, "x-daytona", x_daytona)

    if compose_extensions:
        for key, value in compose_extensions.items():
            existing = compose_config.extensions.get(key)
            if isinstance(value, dict) and isinstance(existing, dict):
                value = _deep_merge(existing, value)
            setattr(compose_config, key, value)

    return compose_config


def normalize_context_headers(context: dict[str, Any]) -> dict[str, str]:
    """Convert gym server context keys to lowercase x-* HTTP headers."""
    headers: dict[str, str] = {}
    for key, value in context.items():
        stripped = key[2:] if key.lower().startswith("x-") else key
        headers["x-" + stripped.lower().replace("_", "-")] = str(value)
    return headers


def _normalize_domains(domains: Sequence[str] | str | None) -> set[str]:
    if domains is None:
        return set(ALL_DOMAINS)
    items = [domains] if isinstance(domains, str) else list(domains)
    normalized = {d.strip().lower() for d in items}
    unknown = normalized - set(ALL_DOMAINS)
    if unknown:
        raise ValueError(f"Unknown domain(s): {sorted(unknown)}. Valid domains: {list(ALL_DOMAINS)}")
    if not normalized:
        raise ValueError("At least one domain must be selected.")
    return normalized


def load_enterpriseops_dataset(
    domains: Sequence[str] | str | None = None,
    compose_extensions: dict[str, Any] | None = None,
) -> MemoryDataset:
    """Download and convert EnterpriseOps-Gym v1.1 Harbor tasks into an Inspect MemoryDataset.

    Usage:
        dataset = load_enterpriseops_dataset(domains=["csm", "hr"])

    Arguments:
        domains: Optional domain filter ("csm", "hr", "itsm"); defaults to all three domains.
        compose_extensions: Optional top-level x-* compose extensions deep-merged into each sample's ComposeConfig.

    Returns:
        MemoryDataset containing Inspect Samples with single-service MCP sandboxes.
    """
    if compose_extensions:
        invalid_keys = [k for k in compose_extensions if not k.startswith("x-")]
        if invalid_keys:
            raise ValueError(f"compose_extensions keys must start with 'x-': {invalid_keys}")

    selected_domains = _normalize_domains(domains)
    compose_by_domain = {
        dom: _build_domain_compose_config(dom, compose_extensions=compose_extensions)
        for dom in selected_domains
    }

    harbor_tasks = load_hub_tasks(package_name=PACKAGE_NAME, package_ref=PACKAGE_REF)

    samples: list[Sample] = []
    for ht in harbor_tasks:
        config_path = ht.paths.tests_dir / "enterpriseops.json"
        if not config_path.is_file():
            raise FileNotFoundError(f"Missing tests/enterpriseops.json for task '{ht.name}': {config_path}")
        task_cfg = json.loads(config_path.read_text(encoding="utf-8"))

        gyms = task_cfg.get("gym_servers_config") or []
        if len(gyms) != 1:
            raise ValueError(f"Expected exactly 1 gym server for task '{ht.name}', got {len(gyms)}")
        gym = gyms[0]

        mcp_server_name = gym["mcp_server_name"]
        domain = _SERVER_NAME_TO_DOMAIN.get(mcp_server_name)
        if domain is None:
            raise ValueError(f"Unknown MCP server '{mcp_server_name}' in task '{ht.name}'")
        if domain not in selected_domains:
            continue

        seed_rel = gym.get("seed_database_file")
        seed_sql_path = (ht.task_dir / seed_rel) if seed_rel else (ht.paths.environment_dir / f"seed_{mcp_server_name}.sql")
        if not seed_sql_path.is_file():
            raise FileNotFoundError(f"Missing seed SQL for task '{ht.name}': {seed_sql_path}")

        sample_id = ht.name.rsplit("/", 1)[-1]
        system_prompt = task_cfg["system_prompt"]
        user_prompt = task_cfg["user_prompt"]

        samples.append(
            Sample(
                id=sample_id,
                input=[
                    ChatMessageSystem(content=system_prompt),
                    ChatMessageUser(content=user_prompt),
                ],
                sandbox=SandboxEnvironmentSpec("docker", compose_by_domain[domain]),
                metadata={
                    "domain": domain,
                    "task_name": ht.name,
                    "mcp_server_name": mcp_server_name,
                    "seed_sql_path": str(seed_sql_path),
                    "context_headers": normalize_context_headers(gym.get("context") or {}),
                    "selected_tools": list(task_cfg.get("selected_tools") or []),
                    "restricted_tools": list(task_cfg.get("restricted_tools") or []),
                    "verifiers": list(task_cfg.get("verifiers") or []),
                },
            )
        )

    return MemoryDataset(samples=samples, name="enterpriseops-gym-v1.1")
