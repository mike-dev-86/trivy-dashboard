"""
SBOM 解析模組，支援 CycloneDX 和 SPDX JSON 格式。

格式對應：
  CycloneDX: components[] → 套件；vulnerabilities[] → 弱點
  SPDX:      packages[]   → 套件；packages[].externalRefs (SECURITY) → 弱點 (best-effort)

公開介面：
  detect_format(sbom)              → "cyclonedx" | "spdx"
  extract_components(sbom, fmt?)   → list[dict] (name/version/purl/type/supplier)
  parse_vulnerabilities(sbom, fmt?) → list[dict] (cve_id/package_name/…)
"""
import re
from typing import Optional

CYCLONEDX = "cyclonedx"
SPDX = "spdx"

_CVE_RE = re.compile(r"CVE-\d{4}-\d+", re.IGNORECASE)
_SEVERITY_KEYWORDS = ["CRITICAL", "HIGH", "MEDIUM", "LOW"]

# 明確排除的檔名（相依性描述檔，不是實際套件）
_NON_PACKAGE_RE = re.compile(
    r"(^|[/\\])("
    r"requirements.*\.txt|constraints\.txt|"
    r"package(-lock)?\.json|yarn\.lock|pnpm-lock\.ya?ml|"
    r"Gemfile(\.lock)?|"
    r"go\.(mod|sum)|"
    r"Cargo\.(toml|lock)|"
    r"composer\.(json|lock)|"
    r"pyproject\.toml|setup\.(py|cfg)|"
    r"Podfile(\.lock)?|"
    r".*\.(csproj|vbproj|fsproj|sln)"
    r")$",
    re.IGNORECASE,
)

# 沒有 purl 時，這些副檔名代表「檔案」而非套件
_FILE_EXT_RE = re.compile(
    r"\.(txt|ya?ml|toml|lock|cfg|ini|conf|xml|sh|bash|csv|md|dockerfile)$",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Format detection
# ---------------------------------------------------------------------------

def detect_format(sbom: dict) -> str:
    if "spdxVersion" in sbom or sbom.get("SPDXID"):
        return SPDX
    if (
        sbom.get("bomFormat") == "CycloneDX"
        or "specVersion" in sbom
        or "components" in sbom
        or "vulnerabilities" in sbom
    ):
        return CYCLONEDX
    raise ValueError(
        "無法識別的 SBOM 格式，請確認檔案為 CycloneDX 或 SPDX JSON 格式"
    )


# ---------------------------------------------------------------------------
# Unified public API
# ---------------------------------------------------------------------------

def extract_components(sbom: dict, fmt: Optional[str] = None) -> list[dict]:
    resolved = fmt or detect_format(sbom)
    if resolved == SPDX:
        return _extract_spdx_components(sbom)
    return _extract_cyclonedx_components(sbom)


def parse_vulnerabilities(sbom: dict, fmt: Optional[str] = None) -> list[dict]:
    resolved = fmt or detect_format(sbom)
    if resolved == SPDX:
        return _parse_spdx_vulnerabilities(sbom)
    return _parse_cyclonedx_vulnerabilities(sbom)


# ---------------------------------------------------------------------------
# Package filter
# ---------------------------------------------------------------------------

def _is_real_package(name: str, purl: Optional[str], comp_type: Optional[str]) -> bool:
    """Return True only for genuine software packages; reject file/config artefacts."""
    if not name:
        return False
    if comp_type == "file":
        return False
    if _NON_PACKAGE_RE.search(name):
        return False
    # If no purl, reject entries that look like plain files
    if not purl and _FILE_EXT_RE.search(name):
        return False
    return True


# ---------------------------------------------------------------------------
# CycloneDX parsers
# ---------------------------------------------------------------------------

def _extract_cyclonedx_components(sbom: dict) -> list[dict]:
    results = []
    for comp in sbom.get("components", []):
        purl = comp.get("purl")
        comp_type = comp.get("type")
        raw_name = comp.get("name", "")
        name, version = _parse_purl(purl or "", raw_name)
        if not _is_real_package(name, purl, comp_type):
            continue
        results.append({
            "name": name,
            "version": version,
            "purl": purl,
            "type": comp_type,
            "supplier": _cyclonedx_supplier(comp),
        })
    return results


def _cyclonedx_supplier(comp: dict) -> Optional[str]:
    """supplier.name > publisher > author（取第一個非空值）。"""
    supplier_obj = comp.get("supplier")
    if isinstance(supplier_obj, dict):
        name = supplier_obj.get("name", "").strip()
        if name:
            return name
    for key in ("publisher", "author"):
        val = comp.get(key, "")
        if isinstance(val, str) and val.strip():
            return val.strip()
    return None


def _parse_cyclonedx_vulnerabilities(sbom: dict) -> list[dict]:
    ref_to_component: dict[str, dict] = {}
    for comp in sbom.get("components", []):
        ref = comp.get("bom-ref") or comp.get("purl", "")
        ref_to_component[ref] = comp

    results = []
    for vuln in sbom.get("vulnerabilities", []):
        cve_id = vuln.get("id", "")
        severity = _cyclonedx_severity(vuln)
        fix_version = vuln.get("recommendation") or None

        for affect in vuln.get("affects", []):
            ref = affect.get("ref", "")
            comp = ref_to_component.get(ref, {})
            package_name, package_version = _parse_purl(
                comp.get("purl", ""), comp.get("name", ref)
            )
            results.append({
                "cve_id": cve_id,
                "package_name": package_name,
                "package_version": package_version,
                "severity": severity,
                "fix_version": fix_version,
            })
    return results


def _cyclonedx_severity(vuln: dict) -> Optional[str]:
    ratings = vuln.get("ratings", [])
    if not ratings:
        return None
    raw = ratings[0].get("severity", "")
    return raw.upper() if raw else None


# ---------------------------------------------------------------------------
# SPDX parsers
# ---------------------------------------------------------------------------

def _extract_spdx_components(sbom: dict) -> list[dict]:
    results = []
    for pkg in sbom.get("packages", []):
        raw_name = pkg.get("name", "")
        raw_version = pkg.get("versionInfo") or None
        purl = _spdx_purl(pkg)
        pkg_type = (pkg.get("primaryPackagePurpose") or "library").lower()

        if purl:
            name, version = _parse_purl(purl, raw_name)
            if version is None:
                version = raw_version
        else:
            name, version = raw_name, raw_version

        if not _is_real_package(name, purl, pkg_type):
            continue

        results.append({
            "name": name,
            "version": version,
            "purl": purl,
            "type": pkg_type,
            "supplier": _spdx_supplier(pkg),
        })
    return results


def _spdx_supplier(pkg: dict) -> Optional[str]:
    """Parse SPDX supplier/originator fields (format: 'Organization: foo' or 'Tool: bar')."""
    for key in ("supplier", "originator"):
        raw = pkg.get(key, "")
        if not raw or raw == "NOASSERTION":
            continue
        # Strip prefix like "Organization: ", "Person: ", "Tool: "
        if ": " in raw:
            return raw.split(": ", 1)[1].strip()
        return raw.strip()
    return None


def _parse_spdx_vulnerabilities(sbom: dict) -> list[dict]:
    results = []
    seen: set[tuple[str, str]] = set()

    for pkg in sbom.get("packages", []):
        raw_name = pkg.get("name", "")
        raw_version = pkg.get("versionInfo") or None
        purl = _spdx_purl(pkg)

        if purl:
            name, version = _parse_purl(purl, raw_name)
            if version is None:
                version = raw_version
        else:
            name, version = raw_name, raw_version

        for ref in pkg.get("externalRefs", []):
            if ref.get("referenceCategory") != "SECURITY":
                continue
            for cve_id in _CVE_RE.findall(ref.get("referenceLocator", "")):
                cve_id = cve_id.upper()
                if (cve_id, name) in seen:
                    continue
                seen.add((cve_id, name))
                results.append({
                    "cve_id": cve_id,
                    "package_name": name,
                    "package_version": version,
                    "severity": None,
                    "fix_version": None,
                })

        for ann in pkg.get("annotations", []):
            comment = ann.get("comment", "")
            for cve_id in _CVE_RE.findall(comment):
                cve_id = cve_id.upper()
                if (cve_id, name) in seen:
                    continue
                seen.add((cve_id, name))
                results.append({
                    "cve_id": cve_id,
                    "package_name": name,
                    "package_version": version,
                    "severity": _severity_from_text(comment),
                    "fix_version": None,
                })

    return results


def _spdx_purl(pkg: dict) -> Optional[str]:
    for ref in pkg.get("externalRefs", []):
        if ref.get("referenceType") == "purl":
            return ref.get("referenceLocator")
    return None


def _severity_from_text(text: str) -> Optional[str]:
    upper = text.upper()
    for sev in _SEVERITY_KEYWORDS:
        if sev in upper:
            return sev
    return None


# ---------------------------------------------------------------------------
# Backward-compatible alias
# ---------------------------------------------------------------------------

def parse_cyclonedx(sbom: dict) -> list[dict]:
    return _parse_cyclonedx_vulnerabilities(sbom)


# ---------------------------------------------------------------------------
# Shared utilities
# ---------------------------------------------------------------------------

def _parse_purl(purl: str, fallback_name: str) -> tuple[str, Optional[str]]:
    if not purl or ":" not in purl:
        return fallback_name, None

    without_scheme = purl.split(":", 1)[-1]
    name_part = without_scheme.split("?")[0]

    if "@" in name_part:
        name_segment, version = name_part.rsplit("@", 1)
    else:
        name_segment, version = name_part, None

    name = name_segment.split("/")[-1]
    return (name, version) if name else (fallback_name, version)
