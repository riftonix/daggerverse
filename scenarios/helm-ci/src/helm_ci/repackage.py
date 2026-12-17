"""Helpers for repackaging an overlay Helm chart onto a base OCI Helm chart."""

from typing import Any

import yaml

# Chart.yaml fields owned by the overlay; the others (such as dependencies) come from the base chart.
OVERLAY_CHART_FIELDS = (
    "apiVersion",
    "name",
    "description",
    "type",
    "version",
    "appVersion",
    "home",
    "icon",
    "sources",
    "keywords",
    "maintainers",
    "annotations",
)


def parse_base_chart_oci_url(base_chart_oci_url: str) -> tuple[str, str]:
    """Split `[oci://]<registry>/<repository>:<version>` into the reference and the version."""
    raw = base_chart_oci_url.strip()
    ref, separator, version = raw.removeprefix("oci://").rpartition(":")
    ref = ref.strip("/")
    if not separator or not version or "/" in version or "/" not in ref or any(char.isspace() for char in raw):
        raise ValueError(f"base_chart_oci_url: expected <registry>/<repository>:<version>, got {base_chart_oci_url!r}")
    return ref, version


def merge_chart_yaml(base_chart_yaml: str, overlay_chart_yaml: str) -> str:
    """Replace the base chart identity and metadata with the overlay fields, dropping fields the overlay omits."""
    base = _load_mapping(base_chart_yaml, "base Chart.yaml")
    overlay = _load_mapping(overlay_chart_yaml, "overlay Chart.yaml")
    if overlay.get("dependencies"):
        raise ValueError("overlay Chart.yaml: dependencies are not supported with base_chart_oci_url")
    merged = {field: overlay[field] for field in OVERLAY_CHART_FIELDS if overlay.get(field) is not None}
    merged |= {key: value for key, value in base.items() if key not in OVERLAY_CHART_FIELDS}
    return _dump(merged)


def merge_values_yaml(base_values_yaml: str, overlay_values_yaml: str) -> str:
    """Deep-merge values.yaml documents with the overlay winning on conflicts."""
    return _dump(
        _deep_merge(
            _load_mapping(base_values_yaml, "base values.yaml"),
            _load_mapping(overlay_values_yaml, "overlay values.yaml"),
        )
    )


def _deep_merge(base: dict[str, Any], overlay: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in overlay.items():
        if isinstance(merged.get(key), dict) and isinstance(value, dict):
            value = _deep_merge(merged[key], value)
        merged[key] = value
    return merged


def _load_mapping(content: str, label: str) -> dict[str, Any]:
    loaded = yaml.safe_load(content) or {}
    if not isinstance(loaded, dict):
        raise ValueError(f"{label}: expected a YAML mapping")
    return loaded


def _dump(data: dict[str, Any]) -> str:
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=True)
