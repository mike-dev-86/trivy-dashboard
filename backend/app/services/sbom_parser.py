"""
解析 trivy 產出的 CycloneDX JSON，回傳弱點清單。

CycloneDX 結構重點：
- components[]:     套件清單，每個元件有唯一的 bom-ref 和 purl
- vulnerabilities[]: 弱點清單，透過 affects[].ref 指向對應的 component
"""
from typing import Optional


def parse_cyclonedx(sbom: dict) -> list[dict]:
    """
    解析完整的 CycloneDX SBOM dict。
    回傳 list of dict，每筆代表一個 CVE + 套件的組合，包含：
    cve_id, package_name, package_version, severity, fix_version
    """
    # 建立 bom-ref → component 的 lookup table，方便後面用 ref 查套件資訊
    ref_to_component: dict[str, dict] = {}
    for comp in sbom.get("components", []):
        # bom-ref 是元件在這份 SBOM 裡的唯一識別碼
        # 若沒有 bom-ref 則退而用 purl
        ref = comp.get("bom-ref") or comp.get("purl", "")
        ref_to_component[ref] = comp

    results = []
    for vuln in sbom.get("vulnerabilities", []):
        cve_id = vuln.get("id", "")
        severity = _extract_severity(vuln)
        fix_version = _extract_fix_version(vuln)

        # 一個 CVE 可能影響多個套件，逐一建立紀錄
        for affect in vuln.get("affects", []):
            ref = affect.get("ref", "")
            comp = ref_to_component.get(ref, {})
            package_name, package_version = _parse_purl(
                comp.get("purl", ""),
                comp.get("name", ref),  # 找不到 purl 時用 name 當 fallback
            )

            results.append({
                "cve_id": cve_id,
                "package_name": package_name,
                "package_version": package_version,
                "severity": severity,
                "fix_version": fix_version,
            })

    return results


def _extract_severity(vuln: dict) -> Optional[str]:
    """
    從 ratings 陣列取出嚴重程度。
    統一轉大寫（CRITICAL / HIGH / MEDIUM / LOW）。
    """
    ratings = vuln.get("ratings", [])
    if not ratings:
        return None
    raw = ratings[0].get("severity", "")
    return raw.upper() if raw else None


def _extract_fix_version(vuln: dict) -> Optional[str]:
    """
    從 recommendation 欄位取出修補建議。
    CycloneDX 沒有固定的修補版本欄位，trivy 會把建議文字放在這裡。
    """
    return vuln.get("recommendation") or None


def _parse_purl(purl: str, fallback_name: str) -> tuple[str, Optional[str]]:
    """
    從 purl（Package URL）解出套件名稱和版本號。

    purl 格式：pkg:ecosystem/namespace/name@version?qualifiers
    範例：
      pkg:pypi/django@4.2.0 → ('django', '4.2.0')
      pkg:npm/lodash@4.17.21 → ('lodash', '4.17.21')
      pkg:maven/org.springframework/spring-core@6.0.0 → ('spring-core', '6.0.0')
    """
    if not purl:
        return fallback_name, None

    # 去掉 pkg: 前綴，格式不符直接回傳 fallback
    if ":" not in purl:
        return fallback_name, None

    # 去掉 pkg: 前綴
    without_scheme = purl.split(":", 1)[-1]
    # 去掉 qualifiers（? 後面的部分）
    name_part = without_scheme.split("?")[0]

    # 分離版本號
    if "@" in name_part:
        name_segment, version = name_part.rsplit("@", 1)
    else:
        name_segment, version = name_part, None

    # 取最後一段作為套件名稱（去掉 ecosystem 和 namespace）
    # split("/") 一定會回傳至少一個元素，不會 index error
    name = name_segment.split("/")[-1]

    # name 是空字串時用 fallback
    return (name, version) if name else (fallback_name, version)
