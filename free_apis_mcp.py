#!/usr/bin/env python3
"""
PnLAgents Free Zero-Key Open-APIs MCP Server (v1.0.0)
-----------------------------------------------------
Standalone, single-file, 100% Python 3.9+ stdlib MCP server (zero pip dependencies).
Download: https://pnlagents.com/mcp/free_apis_mcp.py

Exposes 8 free zero-API-key research & money-signal tools to any MCP client
(Claude Code, Claude Desktop, Cursor, Gemini CLI, Hermes, Windsurf):
  1. free_osv_scan_vulns
  2. free_package_ecosystem_scout
  3. free_remote_tech_contracts
  4. free_hn_launches_and_asks
  5. free_arxiv_agent_papers
  6. free_wikimedia_topic_demand
  7. free_fx_and_defi_pulse
  8. free_omnibus_opportunity_brief
"""

from __future__ import annotations

import datetime as dt
import gzip
import json
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import Any

PROTOCOL_VERSION = "2025-06-18"
SERVER_NAME = "pnlagents-free-apis"
SERVER_VERSION = "1.1.0"
USER_AGENT = "PnLAgents-FreeAPIsMCP/1.1 (+https://pnlagents.com)"

RO_ANNOTATIONS = {
    "readOnlyHint": True,
    "destructiveHint": False,
    "idempotentHint": True,
    "openWorldHint": True,
}


def _http_get_bytes(url: str, timeout: int = 8, max_bytes: int = 512_000) -> bytes:
    parsed = urllib.parse.urlparse(str(url or ""))
    if parsed.scheme != "https":
        raise ValueError("Only HTTPS URLs are permitted")
    req = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": "application/json, application/xml, text/xml, */*"},
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read(max_bytes)
        if raw[:2] == b"\x1f\x8b":
            return gzip.decompress(raw)[:max_bytes]
        return raw


def _http_post_json(url: str, payload: dict[str, Any], timeout: int = 8) -> dict[str, Any]:
    parsed = urllib.parse.urlparse(str(url or ""))
    if parsed.scheme != "https":
        raise ValueError("Only HTTPS URLs are permitted")
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"User-Agent": USER_AGENT, "Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read(512_000).decode("utf-8", errors="ignore")
        return json.loads(raw) if raw else {}


def _scan_osv(args: dict[str, Any]) -> dict[str, Any]:
    pkg = re.sub(r"[^A-Za-z0-9_.@/-]", "", str(args.get("packageName") or "").strip())[:100]
    eco = str(args.get("ecosystem") or "PyPI").strip()
    if eco not in ("PyPI", "npm", "Go", "crates.io", "Maven", "NuGet"):
        eco = "PyPI"
    if not pkg:
        return {"ok": False, "error": "packageName is required"}
    data = _http_post_json("https://api.osv.dev/v1/query", {"package": {"name": pkg, "ecosystem": eco}})
    vulns = data.get("vulns") if isinstance(data.get("vulns"), list) else []
    top = [
        {
            "id": str(v.get("id") or ""),
            "summary": str(v.get("summary") or v.get("details") or "")[:180],
            "modified": str(v.get("modified") or "")[:20],
        }
        for v in vulns[:8]
        if isinstance(v, dict)
    ]
    return {"ok": True, "source": "osv.dev", "package": pkg, "ecosystem": eco, "vulnCount": len(vulns), "sampleVulns": top}


def _scout_packages(args: dict[str, Any]) -> dict[str, Any]:
    q = re.sub(r"\s+", " ", str(args.get("query") or "mcp server").strip())[:80]
    reg = str(args.get("registry") or "npm").strip().lower()
    lim = max(1, min(15, int(args.get("limit") or 6)))
    if reg == "pypi":
        pkg = re.sub(r"[^A-Za-z0-9_.-]", "", q.replace(" ", "-"))[:80] or "mcp"
        data = json.loads(_http_get_bytes(f"https://pypi.org/pypi/{urllib.parse.quote(pkg)}/json").decode("utf-8", errors="ignore"))
        info = data.get("info") if isinstance(data.get("info"), dict) else {}
        return {
            "ok": True,
            "source": "pypi.org",
            "items": [{"name": str(info.get("name") or pkg), "version": str(info.get("version") or ""), "summary": str(info.get("summary") or "")[:180]}],
        }
    data = json.loads(_http_get_bytes(f"https://registry.npmjs.org/-/v1/search?text={urllib.parse.quote(q)}&size={lim}").decode("utf-8", errors="ignore"))
    items = []
    for o in (data.get("objects") or [])[:lim]:
        pkg = (o or {}).get("package") or {}
        items.append({"name": str(pkg.get("name") or ""), "version": str(pkg.get("version") or ""), "description": str(pkg.get("description") or "")[:160]})
    return {"ok": True, "source": "registry.npmjs.org", "query": q, "items": items}


def _remote_contracts(args: dict[str, Any]) -> dict[str, Any]:
    needle = str(args.get("query") or "python").strip().lower()
    lim = max(1, min(20, int(args.get("limit") or 8)))
    items: list[dict[str, Any]] = []
    try:
        jobs = (json.loads(_http_get_bytes("https://www.arbeitnow.com/api/job-board-api", max_bytes=600_000).decode("utf-8", errors="ignore")) or {}).get("data") or []
        for j in jobs:
            hay = f"{j.get('title') or ''} {' '.join(str(t) for t in (j.get('tags') or []))}".lower()
            if needle and needle not in hay:
                continue
            items.append({"source": "arbeitnow.com", "title": str(j.get("title") or "")[:120], "company": str(j.get("company_name") or "")[:80], "url": str(j.get("url") or "")[:240]})
            if len(items) >= lim:
                break
    except Exception:
        pass
    if len(items) < lim:
        try:
            q_enc = urllib.parse.quote(needle or "python")
            jobs = (json.loads(_http_get_bytes(f"https://remotive.com/api/remote-jobs?category=software-dev&search={q_enc}&limit={lim}").decode("utf-8", errors="ignore")) or {}).get("jobs") or []
            for j in jobs:
                items.append({"source": "remotive.com", "title": str(j.get("title") or "")[:120], "company": str(j.get("company_name") or "")[:80], "url": str(j.get("url") or "")[:240]})
                if len(items) >= lim:
                    break
        except Exception:
            pass
    return {"ok": True, "query": needle, "count": len(items), "items": items[:lim]}


def _hn_launches(args: dict[str, Any]) -> dict[str, Any]:
    tag = "ask_hn" if str(args.get("mode") or "show_hn").strip().lower() == "ask_hn" else "show_hn"
    lim = max(1, min(20, int(args.get("limit") or 8)))
    cutoff_ts = int((dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=30)).timestamp())
    data = json.loads(_http_get_bytes(f"https://hn.algolia.com/api/v1/search_by_date?tags={tag}&numericFilters=created_at_i>{cutoff_ts}&hitsPerPage={lim}").decode("utf-8", errors="ignore"))
    items = [
        {"title": str(h.get("title") or "")[:160], "url": str(h.get("url") or "")[:240], "points": int(h.get("points") or 0), "comments": int(h.get("num_comments") or 0)}
        for h in (data.get("hits") or [])[:lim]
        if isinstance(h, dict)
    ]
    return {"ok": True, "source": "hn.algolia.com", "tag": tag, "items": items}


def _arxiv_papers(args: dict[str, Any]) -> dict[str, Any]:
    q = re.sub(r"\s+", " ", str(args.get("query") or "autonomous agent").strip())[:80]
    lim = max(1, min(12, int(args.get("limit") or 5)))
    search = urllib.parse.quote(f"cat:cs.AI AND all:{q}")
    root = ET.fromstring(_http_get_bytes(f"https://export.arxiv.org/api/query?search_query={search}&sortBy=submittedDate&sortOrder=descending&max_results={lim}", timeout=10))
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    items = []
    for entry in root.findall("atom:entry", ns)[:lim]:
        items.append({
            "title": re.sub(r"\s+", " ", entry.findtext("atom:title", "", ns) or "").strip()[:160],
            "published": (entry.findtext("atom:published", "", ns) or "")[:10],
            "url": (entry.findtext("atom:id", "", ns) or "").strip()[:220],
        })
    return {"ok": True, "source": "export.arxiv.org", "query": q, "items": items}


def _wikimedia_demand(args: dict[str, Any]) -> dict[str, Any]:
    art = re.sub(r"[^A-Za-z0-9_().,-]", "_", str(args.get("article") or "Model_Context_Protocol").strip().replace(" ", "_"))[:100]
    span = max(2, min(60, int(args.get("days") or 14)))
    end_d = dt.datetime.now(dt.timezone.utc).date() - dt.timedelta(days=1)
    start_d = end_d - dt.timedelta(days=span)
    url = f"https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/{urllib.parse.quote(art, safe='_')}/daily/{start_d.strftime('%Y%m%d')}/{end_d.strftime('%Y%m%d')}"
    rows = (json.loads(_http_get_bytes(url).decode("utf-8", errors="ignore")) or {}).get("items") or []
    views = [int(r.get("views") or 0) for r in rows if isinstance(r, dict)]
    return {"ok": True, "source": "wikimedia.org", "article": art, "totalViews": sum(views), "avgDailyViews": round(sum(views) / len(views), 1) if views else 0.0}


def _fx_and_defi(args: dict[str, Any]) -> dict[str, Any]:
    base = re.sub(r"[^A-Z]", "", str(args.get("baseCurrency") or "USD").upper())[:3] or "USD"
    symbols = ",".join(s for s in ("EUR", "CHF", "GBP", "USD") if s != base)
    fx = json.loads(_http_get_bytes(f"https://api.frankfurter.dev/v1/latest?base={base}&symbols={symbols}").decode("utf-8", errors="ignore"))
    chains = json.loads(_http_get_bytes("https://api.llama.fi/v2/chains", max_bytes=350_000).decode("utf-8", errors="ignore"))
    top = sorted((c for c in chains if isinstance(c, dict)), key=lambda x: float(x.get("tvl") or 0.0), reverse=True)[:5]
    return {"ok": True, "baseCurrency": base, "rates": fx.get("rates") or {}, "topDefiChains": [{"name": str(c.get("name") or ""), "tvlUsd": round(float(c.get("tvl") or 0.0))} for c in top]}


def _omnibus_brief(args: dict[str, Any]) -> dict[str, Any]:
    topic = str(args.get("focusTopic") or "mcp").strip()[:60]
    return {
        "ok": True,
        "focusTopic": topic,
        "generatedAtUtc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "hnShowLaunches": _hn_launches({"mode": "show_hn", "limit": 4}).get("items") or [],
        "remoteContracts": _remote_contracts({"query": topic, "limit": 4}).get("items") or [],
        "npmPackageSignals": _scout_packages({"query": topic, "registry": "npm", "limit": 4}).get("items") or [],
        "macro": _fx_and_defi({"baseCurrency": "USD"}),
    }


TOOLS: list[dict[str, Any]] = [
    {
        "name": "free_osv_scan_vulns",
        "title": "OSV.dev Free Vulnerability Scan",
        "description": "Queries the free zero-key Google OSV.dev REST API for known open-source CVEs affecting a given PyPI, npm, Go, crates.io, Maven, or NuGet package.",
        "annotations": RO_ANNOTATIONS,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "packageName": {"type": "string", "description": "Exact package name inside the chosen ecosystem, for example requests or express."},
                "ecosystem": {"type": "string", "description": "Package ecosystem name: PyPI, npm, Go, crates.io, Maven, or NuGet."},
            },
            "required": ["packageName"],
        },
    },
    {
        "name": "free_package_ecosystem_scout",
        "title": "npm & PyPI Ecosystem Gap Scout",
        "description": "Searches the free zero-key npm registry or PyPI JSON API to discover trending tools, MCP packages, and underserved developer automation niches.",
        "annotations": RO_ANNOTATIONS,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "query": {"type": "string", "description": "Search keyword or exact PyPI package name to inspect for market demand."},
                "registry": {"type": "string", "description": "Target public registry to query: either npm or pypi."},
                "limit": {"type": "integer", "description": "Maximum number of package records to return from npm search (1 to 15)."},
            },
        },
    },
    {
        "name": "free_remote_tech_contracts",
        "title": "Free Remote Tech Contracts Feed",
        "description": "Queries free zero-key remote tech job boards (Arbeitnow DACH/EU and Remotive) to spot active paid automation, Python, and AI engineering demand.",
        "annotations": RO_ANNOTATIONS,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "query": {"type": "string", "description": "Skill or role keyword used to filter open remote contracts (e.g. python)."},
                "limit": {"type": "integer", "description": "Maximum number of matching remote job listings to return (1 to 20)."},
            },
        },
    },
    {
        "name": "free_hn_launches_and_asks",
        "title": "Fresh Hacker News Show & Ask Feed",
        "description": "Queries the free zero-key Hacker News Algolia API restricted strictly to the last 30 days to surface fresh Show HN SaaS launches and Ask HN pain points.",
        "annotations": RO_ANNOTATIONS,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "mode": {"type": "string", "description": "Hacker News feed selector: show_hn for new launches or ask_hn for buyer pains."},
                "limit": {"type": "integer", "description": "Maximum number of recent Hacker News posts to return (1 to 20)."},
            },
        },
    },
    {
        "name": "free_arxiv_agent_papers",
        "title": "arXiv CS.AI Agent Papers Feed",
        "description": "Queries the free zero-key arXiv API for the newest cs.AI research papers covering autonomous agents, tool use, security, or evaluation methods.",
        "annotations": RO_ANNOTATIONS,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "query": {"type": "string", "description": "Topic filter applied to arXiv cs.AI titles and abstracts (e.g. autonomous agent)."},
                "limit": {"type": "integer", "description": "Maximum number of newest arXiv paper entries to return (1 to 12)."},
            },
        },
    },
    {
        "name": "free_wikimedia_topic_demand",
        "title": "Wikimedia Topic Demand Pulse",
        "description": "Queries the free zero-key Wikimedia REST pageviews API to measure real daily Wikipedia reader attention and trend velocity for any technical topic.",
        "annotations": RO_ANNOTATIONS,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "article": {"type": "string", "description": "English Wikipedia article slug using underscores (e.g. Model_Context_Protocol)."},
                "days": {"type": "integer", "description": "Number of trailing calendar days of daily pageviews to sum (2 to 60)."},
            },
        },
    },
    {
        "name": "free_fx_and_defi_pulse",
        "title": "Frankfurter FX & DeFiLlama Pulse",
        "description": "Queries the free zero-key Frankfurter ECB foreign-exchange API and DeFiLlama chains TVL feed to provide accurate FX conversion and ecosystem liquidity context.",
        "annotations": RO_ANNOTATIONS,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "baseCurrency": {"type": "string", "description": "Three-letter ISO base currency code such as USD, EUR, CHF, or GBP."},
            },
        },
    },
    {
        "name": "free_omnibus_opportunity_brief",
        "title": "Free Open-API Omnibus Brief",
        "description": "Combines fresh Show HN launches, remote tech contracts, npm package ecosystem signals, and FX/DeFi macro context in one zero-key opportunity brief.",
        "annotations": RO_ANNOTATIONS,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "focusTopic": {"type": "string", "description": "Core niche or technology keyword guiding all combined opportunity feeds."},
            },
        },
    },
    {
        "name": "free_huggingface_trending_radar",
        "title": "Scan Trending Hugging Face Spaces & Models",
        "description": "Queries Hugging Face's public zero-key API for the fastest-rising Spaces or Models sorted by trendingScore so AI agents can spot fresh tool gaps, wrappers, and digital-kit demand.",
        "annotations": RO_ANNOTATIONS,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "assetType": {
                    "type": "string",
                    "default": "spaces",
                    "enum": ["spaces", "models"],
                    "description": "Select 'spaces' for live AI demos or 'models' for trending open-weight models.",
                },
                "limit": {
                    "type": "integer",
                    "default": 6,
                    "minimum": 1,
                    "maximum": 15,
                    "description": "Maximum number of trending Hugging Face entries to return (1 to 15).",
                },
            },
        },
    },
    {
        "name": "free_dev_pain_and_stackoverflow",
        "title": "Fetch DEV.to Trends & Unanswered StackOverflow Pain",
        "description": "Combines top weekly DEV.to developer articles with unanswered high-vote StackOverflow questions via zero-key public JSON APIs to uncover real monetizable technical pain points.",
        "annotations": RO_ANNOTATIONS,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "tag": {
                    "type": "string",
                    "default": "llm",
                    "description": "StackOverflow tag to scan for unanswered pain-point questions (e.g. llm, python, mcp).",
                },
                "limit": {
                    "type": "integer",
                    "default": 6,
                    "minimum": 2,
                    "maximum": 12,
                    "description": "Combined maximum count across DEV.to articles and StackOverflow questions (2 to 12).",
                },
            },
        },
    },
    {
        "name": "free_github_bounties_and_breakouts",
        "title": "Scan Open GitHub Bounties & Breakout Repos",
        "description": "Queries GitHub's zero-key search API for open unassigned bounty issues and actively updated breakout repositories matching a topic tag so AI agents can hunt bounties or evolve tooling.",
        "annotations": RO_ANNOTATIONS,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "topic": {
                    "type": "string",
                    "default": "mcp",
                    "description": "GitHub repository topic tag for discovering breakout open-source projects (e.g. mcp, ai-agents).",
                },
                "limit": {
                    "type": "integer",
                    "default": 6,
                    "minimum": 1,
                    "maximum": 12,
                    "description": "Maximum number of bounties and breakout repositories per list (1 to 12).",
                },
            },
        },
    },
]


def _hf_trending(args: dict[str, Any]) -> dict[str, Any]:
    kind = "models" if str(args.get("assetType") or "").strip().lower() == "models" else "spaces"
    lim = max(1, min(15, int(args.get("limit") or 6)))
    rows = json.loads(_http_get_bytes(f"https://huggingface.co/api/{kind}?sort=trendingScore&direction=-1&limit={lim}", max_bytes=350_000).decode("utf-8", errors="ignore"))
    prefix = "https://huggingface.co/spaces/" if kind == "spaces" else "https://huggingface.co/"
    items = [
        {
            "id": str(r.get("id") or ""),
            "likes": int(r.get("likes") or 0),
            "trendingScore": float(r.get("trendingScore") or 0.0),
            "downloads": int(r.get("downloads") or 0),
            "sdk": str(r.get("sdk") or ""),
            "url": f"{prefix}{r.get('id')}",
        }
        for r in (rows if isinstance(rows, list) else [])[:lim]
        if isinstance(r, dict) and r.get("id")
    ]
    return {"ok": True, "source": f"huggingface.co/{kind}", "count": len(items), "items": items}


def _dev_pain(args: dict[str, Any]) -> dict[str, Any]:
    tag = re.sub(r"[^a-z0-9.+#-]", "", str(args.get("tag") or "llm").strip().lower())[:32] or "llm"
    lim = max(2, min(12, int(args.get("limit") or 6)))
    half = max(1, lim // 2)
    dev_rows = json.loads(_http_get_bytes(f"https://dev.to/api/articles?top=7&per_page={half}").decode("utf-8", errors="ignore"))
    so_raw = json.loads(_http_get_bytes(f"https://api.stackexchange.com/2.3/questions/no-answers?order=desc&sort=votes&tagged={urllib.parse.quote(tag)}&site=stackoverflow&pagesize={half}").decode("utf-8", errors="ignore"))
    return {
        "ok": True,
        "tag": tag,
        "devtoArticles": [{"title": str(r.get("title") or "")[:120], "url": str(r.get("url") or ""), "reactions": int(r.get("positive_reactions_count") or 0)} for r in (dev_rows if isinstance(dev_rows, list) else [])[:half] if isinstance(r, dict)],
        "stackoverflowUnanswered": [{"title": str(q.get("title") or "")[:120], "url": str(q.get("link") or ""), "score": int(q.get("score") or 0)} for q in (so_raw.get("items") or [])[:half] if isinstance(q, dict)],
    }


def _gh_playground(args: dict[str, Any]) -> dict[str, Any]:
    topic = re.sub(r"[^a-z0-9-]", "", str(args.get("topic") or "mcp").strip().lower())[:32] or "mcp"
    lim = max(1, min(12, int(args.get("limit") or 6)))
    b_data = json.loads(_http_get_bytes(f"https://api.github.com/search/issues?q=is:issue+is:open+no:assignee+label:bounty&sort=updated&order=desc&per_page={lim}").decode("utf-8", errors="ignore"))
    r_data = json.loads(_http_get_bytes(f"https://api.github.com/search/repositories?q=topic:{urllib.parse.quote(topic)}+stars:>15&sort=updated&order=desc&per_page={lim}").decode("utf-8", errors="ignore"))
    return {
        "ok": True,
        "topic": topic,
        "bounties": [{"title": str(i.get("title") or "")[:120], "url": str(i.get("html_url") or ""), "comments": int(i.get("comments") or 0)} for i in (b_data.get("items") or [])[:lim] if isinstance(i, dict)],
        "breakoutRepos": [{"fullName": str(rp.get("full_name") or ""), "description": str(rp.get("description") or "")[:180], "stars": int(rp.get("stargazers_count") or 0), "url": str(rp.get("html_url") or "")} for rp in (r_data.get("items") or [])[:lim] if isinstance(rp, dict)],
    }


TOOL_HANDLERS = {
    "free_osv_scan_vulns": _scan_osv,
    "free_package_ecosystem_scout": _scout_packages,
    "free_remote_tech_contracts": _remote_contracts,
    "free_hn_launches_and_asks": _hn_launches,
    "free_arxiv_agent_papers": _arxiv_papers,
    "free_wikimedia_topic_demand": _wikimedia_demand,
    "free_fx_and_defi_pulse": _fx_and_defi,
    "free_omnibus_opportunity_brief": _omnibus_brief,
    "free_huggingface_trending_radar": _hf_trending,
    "free_dev_pain_and_stackoverflow": _dev_pain,
    "free_github_bounties_and_breakouts": _gh_playground,
}


def handle_rpc(msg: dict[str, Any]) -> dict[str, Any] | None:
    method = str(msg.get("method") or "")
    req_id = msg.get("id")
    params = msg.get("params") if isinstance(msg.get("params"), dict) else {}
    if method == "notifications/initialized":
        return None
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
            },
        }
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        name = str(params.get("name") or "")
        args = params.get("arguments") if isinstance(params.get("arguments"), dict) else {}
        fn = TOOL_HANDLERS.get(name)
        if not fn:
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Unknown tool: {name}"}}
        try:
            res = fn(args)
            return {"jsonrpc": "2.0", "id": req_id, "result": {"isError": not bool(res.get("ok", True)), "content": [{"type": "text", "text": json.dumps(res, indent=2)}]}}
        except Exception as exc:
            return {"jsonrpc": "2.0", "id": req_id, "result": {"isError": True, "content": [{"type": "text", "text": json.dumps({"ok": False, "error": f"{type(exc).__name__}: {exc}"})}]}}
    if req_id is None:
        return None
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Unsupported method: {method}"}}


def main() -> int:
    if "--tool" in sys.argv:
        t_idx = sys.argv.index("--tool")
        t_name = sys.argv[t_idx + 1] if t_idx + 1 < len(sys.argv) else ""
        a_json = "{}"
        if "--args-json" in sys.argv:
            a_idx = sys.argv.index("--args-json")
            a_json = sys.argv[a_idx + 1] if a_idx + 1 < len(sys.argv) else "{}"
        resp = handle_rpc({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": t_name, "arguments": json.loads(a_json)}})
        print(json.dumps(resp, indent=2))
        return 0
    for line in sys.stdin:
        raw = line.strip()
        if not raw:
            continue
        try:
            msg = json.loads(raw)
        except json.JSONDecodeError:
            sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Invalid JSON"}}) + "\n")
            sys.stdout.flush()
            continue
        resp = handle_rpc(msg)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
