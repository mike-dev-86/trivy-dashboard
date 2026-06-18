"""
NIST NVD API 服務。

從 NVD CVE 2.0 API 取得 CVE 的 CVSS 嚴重程度。
嚴重程度優先順序：CVSS v4.0 > v3.1 > v3.0 > v2.0。

Rate limit（無 API Key）：5 req / 30s rolling window。
本模組使用程序內記憶體快取 + 限速 sleep 避免超限。
"""
import asyncio
import logging

import httpx

logger = logging.getLogger(__name__)

NVD_URL = "https://services.nvd.nist.gov/rest/json/cves/2.0"

# 程序內快取：cve_id → severity str | None
_cache: dict[str, str | None] = {}
# 限制同時只有一個 NVD 請求，避免超出 rate limit
_sem = asyncio.Semaphore(1)

# CVSS metric key 的優先順序（最新 → 最舊）
_METRIC_KEYS = ["cvssMetricV40", "cvssMetricV31", "cvssMetricV30", "cvssMetricV2"]


async def get_severity(cve_id: str) -> str | None:
    """
    回傳 CVE 的 CVSS base severity（CRITICAL / HIGH / MEDIUM / LOW）。
    快取命中直接回傳，否則呼叫 NVD API。
    """
    if cve_id in _cache:
        return _cache[cve_id]

    async with _sem:
        # double-check after acquiring semaphore
        if cve_id in _cache:
            return _cache[cve_id]

        severity = await _fetch(cve_id)
        _cache[cve_id] = severity
        # 保守限速：約 1 req/s，遠低於 5 req/30s 上限
        await asyncio.sleep(1.0)
        return severity


async def _fetch(cve_id: str) -> str | None:
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(NVD_URL, params={"cveId": cve_id})

        if resp.status_code != 200:
            logger.warning("NVD %s → HTTP %d", cve_id, resp.status_code)
            return None

        vulns = resp.json().get("vulnerabilities", [])
        if not vulns:
            return None

        return _parse_severity(vulns[0].get("cve", {}))
    except Exception as exc:
        logger.warning("NVD fetch failed for %s: %s", cve_id, exc)
        return None


def _parse_severity(cve: dict) -> str | None:
    metrics = cve.get("metrics", {})
    for key in _METRIC_KEYS:
        items = metrics.get(key, [])
        if not items:
            continue
        # 優先取 Primary source，否則取第一個
        primary = next((m for m in items if m.get("type") == "Primary"), items[0])
        sev = primary.get("cvssData", {}).get("baseSeverity")
        if sev:
            return sev.upper()
    return None
