"""Dataset loader for EnterpriseOps-Gym v1.1 Harbor tasks."""

import hashlib
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from inspect_ai._util._async import run_coroutine
from inspect_ai.dataset import MemoryDataset, Sample
from inspect_ai.model import ChatMessageSystem, ChatMessageUser
from inspect_ai.util import (
    ComposeBuild,
    ComposeConfig,
    ComposeService,
    SandboxEnvironmentSpec,
)

from inspect_swallow._harbor.hub import (
    HubClient,
    HubTaskRef,
    download_hub_tasks,
    resolve_hub_dataset,
)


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
    items = [s for s in domains.split(",") if s.strip()] if isinstance(domains, str) else list(domains) # e.g. -T domains=csm,itsm,hr
    normalized = {d.strip().lower() for d in items}
    unknown = normalized - set(ALL_DOMAINS)
    if unknown:
        raise ValueError(f"Unknown domain(s): {sorted(unknown)}. Valid domains: {list(ALL_DOMAINS)}")
    if not normalized:
        raise ValueError("At least one domain must be selected.")
    return normalized


def _download_dataset_tasks() -> list[tuple[HubTaskRef, Path]]:
    async def _fetch() -> list[tuple[HubTaskRef, Path]]:
        slug = f"{PACKAGE_NAME}@{PACKAGE_REF}"
        client = HubClient()
        try:
            metadata = await resolve_hub_dataset(slug, client=client)
            if not metadata.task_refs:
                raise ValueError(f"Dataset {slug!r} has no tasks")
            paths = await download_hub_tasks(metadata.task_refs, client=client)
            await client.record_dataset_download(metadata.dataset_version_id)
            return list(zip(metadata.task_refs, paths, strict=True))
        finally:
            await client.aclose()

    return run_coroutine(_fetch())


def load_enterpriseops_dataset(
    domains: Sequence[str] | str | None = None,
    compose_extensions: dict[str, Any] | None = None,
) -> MemoryDataset:
    """Download and convert EnterpriseOps-Gym v1.1 Harbor tasks into an Inspect MemoryDataset.

    Usage:
        dataset = load_enterpriseops_dataset(domains=["csm", "hr"])

    Arguments:
        domains: Optional. Domain filter ("csm", "hr", "itsm"), which defaults to all three domains.
        compose_extensions: Optional. Top-level x-* compose extensions merged into each sample's ComposeConfig.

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

    task_entries = _download_dataset_tasks()

    samples: list[Sample] = []
    for hub_task_ref, task_dir in task_entries:
        config_path = task_dir / "tests" / "enterpriseops.json"
        if not config_path.is_file():
            raise FileNotFoundError(f"Missing tests/enterpriseops.json for task '{hub_task_ref.slug}': {config_path}")
        task_cfg = json.loads(config_path.read_text(encoding="utf-8"))

        if len(task_cfg["gym_servers_config"]) != 1:
            raise ValueError(f"Expected exactly 1 gym server for task '{hub_task_ref.slug}', got {len(task_cfg["gym_servers_config"])}")
        gym_cfg = task_cfg["gym_servers_config"][0]

        mcp_server_name = gym_cfg["mcp_server_name"]
        domain = _SERVER_NAME_TO_DOMAIN[mcp_server_name]
        if domain not in selected_domains:
            # if the user only runs -T domains=csm/hr/itsm, we ignore those not specified.
            continue

        seed_rel = gym_cfg["seed_database_file"]
        seed_sql_path = (task_dir / seed_rel) if seed_rel else (task_dir / "environment" / f"seed_{mcp_server_name}.sql")
        if not seed_sql_path.is_file():
            raise FileNotFoundError(f"Missing seed SQL for task '{hub_task_ref.slug}': {seed_sql_path}")

        verifiers = list(task_cfg["verifiers"])
        if not verifiers:
            raise ValueError(f"Task '{hub_task_ref.slug}' has no verifiers.")
        unsupported_verifiers = sorted({str(v["verifier_type"]) for v in verifiers if v["verifier_type"] != "database_state"})
        if unsupported_verifiers:
            raise NotImplementedError(f"Task '{hub_task_ref.slug}' has unsupported verifier type(s): {unsupported_verifiers}")

        selected_tools = list(task_cfg["selected_tools"])
        if not selected_tools:
            raise ValueError(f"Task '{hub_task_ref.slug}' has no selected_tools.")

        restricted_tools = list(task_cfg["restricted_tools"])
        if restricted_tools:
            raise ValueError(f"Task '{hub_task_ref.slug}' has unsupported non-empty restricted_tools: {restricted_tools}")

        sample_id = hub_task_ref.name
        # system prompt, user prompt は task の enterpriseops.json から収集される. 
        # instruction.md の内容と変わらないので, instruction.md を読まなくても収集できる.
        system_prompt = task_cfg["system_prompt"]
        user_prompt = task_cfg["user_prompt"]
        if not system_prompt or not user_prompt:
            raise ValueError(f"Task '{hub_task_ref.slug}' has empty system_prompt or user_prompt.")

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
                    "task_name": hub_task_ref.slug,
                    "mcp_server_name": mcp_server_name,
                    "seed_sql_path": str(seed_sql_path),
                    "context_headers": normalize_context_headers(gym_cfg["context"]), # acting user's context=identification
                    "selected_tools": selected_tools,
                    "restricted_tools": restricted_tools,
                    "verifiers": verifiers,
                },
            )
        )

    return MemoryDataset(samples=samples, name="enterpriseops-gym-v1.1")
