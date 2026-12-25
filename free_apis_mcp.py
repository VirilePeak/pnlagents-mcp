#!/usr/bin/env python3
"""
PnLAgents Free Zero-Key Open-APIs & Scraper MCP Server (v1.4.0)
---------------------------------------------------------------
Standalone, single-file, 100% Python 3.9+ stdlib MCP server (zero pip dependencies).
Download: https://pnlagents.com/mcp/free_apis_mcp.py

Exposes 20 free zero-API-key research, scraper & money-signal tools to any MCP client
(Claude Code, Claude Desktop, Cursor, Gemini CLI, Hermes, Windsurf):
  1. free_osv_scan_vulns
  2. free_package_ecosystem_scout
  3. free_remote_tech_contracts
  4. free_hn_launches_and_asks
  5. free_arxiv_agent_papers
  6. free_wikimedia_topic_demand
  7. free_fx_and_defi_pulse
  8. free_omnibus_opportunity_brief
  9. free_huggingface_trending_radar
 10. free_dev_pain_and_stackoverflow
 11. free_github_bounties_and_breakouts
 12. free_mcp_registry_and_docker_scout
 13. free_rdap_domain_intel
 14. free_prediction_market_odds
 15. free_geo_ai_readiness_audit
 16. free_universal_webpage_scraper
 17. free_rss_atom_sitemap_scraper
 18. free_eu_ted_procurement_tenders
 19. free_plugin_extension_gap_scraper
 20. free_ct_wayback_domain_recon
"""

from __future__ import annotations

import datetime as dt
import gzip
import ipaddress
import json
import re
import socket
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import Any

PROTOCOL_VERSION = "2025-06-18"
SERVER_NAME = "pnlagents-free-apis"
SERVER_VERSION = "1.4.0"
USER_AGENT = "PnLAgents-FreeAPIsMCP/1.4 (+https://pnlagents.com)"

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
    {
        "name": "free_mcp_registry_and_docker_scout",
        "title": "Scout Official MCP Registry & Docker MCP Catalog",
        "description": "Queries the official zero-key Model Context Protocol Registry and Docker Hub's official mcp/ image catalog to spot active servers, pull velocity, and underserved MCP tool gaps.",
        "annotations": RO_ANNOTATIONS,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "query": {
                    "type": "string",
                    "default": "mcp",
                    "description": "Keyword used to filter servers in the official MCP Registry search API (e.g. agent, finance).",
                },
                "limit": {
                    "type": "integer",
                    "default": 6,
                    "minimum": 1,
                    "maximum": 12,
                    "description": "Maximum number of registry servers and Docker Hub MCP images to return (1 to 12).",
                },
            },
        },
    },
    {
        "name": "free_rdap_domain_intel",
        "title": "Lookup ICANN RDAP Domain Registration & Nameservers",
        "description": "Performs a safe, zero-key ICANN RDAP lookup via rdap.org to inspect domain registration status, lifecycle dates, and authoritative nameservers for due diligence or B2B domain audits.",
        "annotations": RO_ANNOTATIONS,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "domain": {
                    "type": "string",
                    "description": "Public fully qualified domain name to query via ICANN RDAP (e.g. pnlagents.com).",
                },
            },
            "required": ["domain"],
        },
    },
    {
        "name": "free_prediction_market_odds",
        "title": "Query Open Prediction Market Probabilities & Liquidity",
        "description": "Queries Manifold Markets' public zero-key search API sorted by open liquidity so AI agents can monitor real-time crowd probabilities, AI forecast shifts, and high-attention topics.",
        "annotations": RO_ANNOTATIONS,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "term": {
                    "type": "string",
                    "default": "AI",
                    "description": "Search keyword used to discover open high-liquidity prediction markets (e.g. AI, Bitcoin, MCP).",
                },
                "limit": {
                    "type": "integer",
                    "default": 6,
                    "minimum": 1,
                    "maximum": 12,
                    "description": "Maximum number of open prediction markets sorted by liquidity to return (1 to 12).",
                },
            },
        },
    },
    {
        "name": "free_geo_ai_readiness_audit",
        "title": "Passive GEO, llms.txt & AI-Search Readiness Domain Audit",
        "description": "Passively audits any public domain over HTTPS (SSRF-safe, read-only GET) for Generative Engine Optimization (GEO) and AI-agent discovery: /llms.txt, /robots.txt AI-crawler permissions (GPTBot, ClaudeBot, PerplexityBot), /sitemap.xml, JSON-LD Schema.org types, OpenGraph/canonical tags, and /.well-known/agent.json & mcp.json.",
        "annotations": RO_ANNOTATIONS,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "domain": {
                    "type": "string",
                    "description": "Public domain name to audit passively over HTTPS for GEO and AI readiness (e.g. pnlagents.com).",
                },
            },
            "required": ["domain"],
        },
    },
    {
        "name": "free_universal_webpage_scraper",
        "title": "Scrape Public Webpage Intel, Stack, Pricing & Contacts",
        "description": "SSRF-safe zero-key HTML and header scraper extracting HTTP status, CDN/tech-stack fingerprints, title, meta description, canonical, OpenGraph, JSON-LD types, pricing indicators, contacts, security.txt, and link counts.",
        "annotations": RO_ANNOTATIONS,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "url": {
                    "type": "string",
                    "description": "Public HTTPS webpage URL to scrape passively without API keys (no localhost or private IPs).",
                },
            },
            "required": ["url"],
        },
    },
    {
        "name": "free_rss_atom_sitemap_scraper",
        "title": "Parse Any Public RSS, Atom Feed or XML Sitemap",
        "description": "Zero-key SSRF-safe XML scraper parsing RSS 2.0 items, Atom entries, or sitemap.xml URLs with optional keyword filtering so agents can monitor niche job boards, blogs, and SaaS catalogs.",
        "annotations": RO_ANNOTATIONS,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "url": {
                    "type": "string",
                    "description": "Public HTTPS URL pointing to an RSS, Atom, or XML sitemap document to scrape.",
                },
                "keyword": {
                    "type": "string",
                    "default": "",
                    "description": "Optional case-insensitive keyword filter applied to feed titles, descriptions, or sitemap URLs.",
                },
                "limit": {
                    "type": "integer",
                    "default": 15,
                    "minimum": 1,
                    "maximum": 40,
                    "description": "Maximum number of parsed feed items or sitemap URLs to return (1 to 40).",
                },
            },
            "required": ["url"],
        },
    },
    {
        "name": "free_eu_ted_procurement_tenders",
        "title": "Search Official EU TED Public IT & AI Tenders",
        "description": "Queries the official zero-key European Union TED v3 procurement API for public software, cybersecurity, cloud, and AI tenders with canonical notice links suitable for B2B subcontracting.",
        "annotations": RO_ANNOTATIONS,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "query": {
                    "type": "string",
                    "default": "software OR cybersecurity OR artificial intelligence",
                    "description": "Full-text search expression sent to the EU TED v3 notices API (e.g. software OR cybersecurity).",
                },
                "limit": {
                    "type": "integer",
                    "default": 10,
                    "minimum": 1,
                    "maximum": 25,
                    "description": "Maximum number of EU TED procurement tender notices to return (1 to 25).",
                },
            },
        },
    },
    {
        "name": "free_plugin_extension_gap_scraper",
        "title": "Scrape WordPress & Open-VSX Plugin Opportunity Gaps",
        "description": "Scrapes WordPress.org Plugin Directory or Open-VSX IDE extension search APIs and scores rebuild opportunities where active installs/downloads are high but ratings or support responsiveness are weak.",
        "annotations": RO_ANNOTATIONS,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "ecosystem": {
                    "type": "string",
                    "default": "wordpress",
                    "enum": ["wordpress", "openvsx"],
                    "description": "Target plugin or IDE extension ecosystem directory to scan for underserved gaps.",
                },
                "query": {
                    "type": "string",
                    "default": "ai",
                    "description": "Search keyword filtering plugins or IDE extensions (e.g. ai, seo, mcp, automation).",
                },
                "limit": {
                    "type": "integer",
                    "default": 10,
                    "minimum": 1,
                    "maximum": 20,
                    "description": "Maximum number of scored plugin or extension gap opportunities to return (1 to 20).",
                },
            },
        },
    },
    {
        "name": "free_ct_wayback_domain_recon",
        "title": "Recon Domain Subdomains (crt.sh) & Wayback History",
        "description": "Performs passive zero-key domain reconnaissance combining Certificate Transparency subdomain discovery via crt.sh and/or historical Wayback Machine CDX archive snapshots for B2B audits and domain flipping.",
        "annotations": RO_ANNOTATIONS,
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "domain": {
                    "type": "string",
                    "description": "Public domain name to inspect via crt.sh Certificate Transparency and Wayback CDX APIs.",
                },
                "mode": {
                    "type": "string",
                    "default": "both",
                    "enum": ["both", "ct_subdomains", "wayback"],
                    "description": "Reconnaissance source selector: crt.sh subdomains, Wayback history, or both combined.",
                },
                "limit": {
                    "type": "integer",
                    "default": 15,
                    "minimum": 1,
                    "maximum": 40,
                    "description": "Maximum number of unique subdomains or Wayback historical snapshots to return (1 to 40).",
                },
            },
            "required": ["domain"],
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


_TRAP_OR_MIRROR_BOUNTY_RE = re.compile(
    r"(bot-trap|honeypot|bounty-plaza|floky-board|bounty-bot|agent-bounties|bounty-board|bounty-hunter|conformance-quarantine|regression-mirror)",
    re.IGNORECASE,
)
_CROSS_REPO_REF_RE = re.compile(r"\b([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)#\d+\b")
_SPAM_BOUNTY_REPOS = frozenset({
    "claude-builders-bounty/claude-builders-bounty",
    "relayhop/sn-monetization-runtime",
    "nspg13/agent-bounties",
    "zhangjiayang6835-cyber/bounty-plaza",
    "directcode2/floky-board",
    "alfrexo95/bounty-bot",
    "phankhoa95/oss-bot-trap-benchmark",
    "ikalus1988/misakanet",
    "wholetroutmedia/agent-conformance-quarantine",
    "bad-antics/lateralus-lang",
})
_DEAD_BOUNTY_PHRASES = (
    "closed to new work",
    "closed_to_new_work",
    "scoring window ended",
    "archived duplicate",
    "verification_ready=false",
    "bounty paid",
    "bounty claimed",
    "bounty expired",
    "no escrow or automatic payout is in place",
    "subject to maintainer activation",
    "manual pull requests from human engineers are not reviewed",
    "winner:",
)
_UNAPPROVED_AUTHOR_ASSOCS = frozenset({"NONE", "FIRST_TIMER", "FIRST_TIME_CONTRIBUTOR", "CONTRIBUTOR"})
_MAX_BOUNTY_AGE_DAYS = 150


def _is_authentic_gh_bounty(it: dict[str, Any]) -> bool:
    if not isinstance(it, dict) or "pull_request" in it:
        return False
    if str(it.get("state") or "open").lower() != "open" or it.get("assignee"):
        return False
    html_url = str(it.get("html_url") or "")
    m_repo = re.match(r"^https://github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/issues/\d+", html_url)
    repo_name = m_repo.group(1).lower() if m_repo else ""
    if repo_name in _SPAM_BOUNTY_REPOS or (repo_name and _TRAP_OR_MIRROR_BOUNTY_RE.search(repo_name)):
        return False
    title = str(it.get("title") or "")
    low_t = title.lower()
    if _TRAP_OR_MIRROR_BOUNTY_RE.search(title) or low_t.count("[bounty") >= 2 or "[$0]" in low_t or "$0 " in low_t:
        return False
    m_ref = _CROSS_REPO_REF_RE.search(title)
    if m_ref and repo_name and m_ref.group(1).lower() != repo_name:
        return False
    low_b = str(it.get("body") or "").lower()
    if any(p in low_b for p in _DEAD_BOUNTY_PHRASES):
        return False
    author_assoc = str(it.get("author_association") or "").strip().upper()
    if author_assoc in _UNAPPROVED_AUTHOR_ASSOCS and (
        "proposal" in low_t
        or "bounty proposal" in low_b[:500]
        or "i'd like to claim" in low_b[:300]
        or "i would like to claim" in low_b[:300]
    ):
        return False
    created_raw = str(it.get("created_at") or "").strip()
    if created_raw:
        try:
            created_dt = dt.datetime.fromisoformat(created_raw.replace("Z", "+00:00"))
            if (dt.datetime.now(dt.timezone.utc) - created_dt).days > _MAX_BOUNTY_AGE_DAYS:
                return False
        except Exception:
            pass
    return int(it.get("comments") or 0) <= 20


def _gh_playground(args: dict[str, Any]) -> dict[str, Any]:
    topic = re.sub(r"[^a-z0-9-]", "", str(args.get("topic") or "mcp").strip().lower())[:32] or "mcp"
    lim = max(1, min(12, int(args.get("limit") or 6)))
    fetch_n = min(40, lim * 5)
    cutoff = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=_MAX_BOUNTY_AGE_DAYS)).strftime("%Y-%m-%d")
    b_data = json.loads(_http_get_bytes(f"https://api.github.com/search/issues?q=is:issue+is:open+no:assignee+label:bounty+comments:<20+created:>{cutoff}&sort=updated&order=desc&per_page={fetch_n}").decode("utf-8", errors="ignore"))
    r_data = json.loads(_http_get_bytes(f"https://api.github.com/search/repositories?q=topic:{urllib.parse.quote(topic)}+stars:>15&sort=updated&order=desc&per_page={lim}").decode("utf-8", errors="ignore"))
    clean_bounties = [
        {"title": str(i.get("title") or "")[:120], "url": str(i.get("html_url") or ""), "comments": int(i.get("comments") or 0)}
        for i in (b_data.get("items") or [])
        if _is_authentic_gh_bounty(i)
    ][:lim]
    return {
        "ok": True,
        "topic": topic,
        "bounties": clean_bounties,
        "breakoutRepos": [{"fullName": str(rp.get("full_name") or ""), "description": str(rp.get("description") or "")[:180], "stars": int(rp.get("stargazers_count") or 0), "url": str(rp.get("html_url") or "")} for rp in (r_data.get("items") or [])[:lim] if isinstance(rp, dict)],
    }


def _mcp_reg_docker(args: dict[str, Any]) -> dict[str, Any]:
    q = re.sub(r"[^a-zA-Z0-9_.-]", "", str(args.get("query") or "mcp").strip())[:40] or "mcp"
    lim = max(1, min(12, int(args.get("limit") or 6)))
    registry_servers: list[dict[str, Any]] = []
    docker_repos: list[dict[str, Any]] = []
    errors: list[str] = []
    try:
        reg_data = json.loads(_http_get_bytes(f"https://registry.modelcontextprotocol.io/v0.1/servers?search={urllib.parse.quote(q)}&limit={lim}", timeout=8).decode("utf-8", errors="ignore"))
        for entry in (reg_data.get("servers") or [])[:lim]:
            if not isinstance(entry, dict):
                continue
            srv = entry.get("server") if isinstance(entry.get("server"), dict) else {}
            name = str(srv.get("name") or "").strip()
            if name:
                registry_servers.append({
                    "name": name[:120],
                    "title": str(srv.get("title") or name)[:100],
                    "version": str(srv.get("version") or "")[:32],
                    "description": str(srv.get("description") or "")[:160],
                })
    except Exception as exc:
        errors.append(f"mcp_registry:{type(exc).__name__}")
    try:
        dh_data = json.loads(_http_get_bytes(f"https://hub.docker.com/v2/repositories/mcp/?page_size={lim}", timeout=8).decode("utf-8", errors="ignore"))
        for rp in (dh_data.get("results") or [])[:lim]:
            if not isinstance(rp, dict):
                continue
            rname = str(rp.get("name") or "").strip()
            if rname:
                docker_repos.append({
                    "name": rname[:80],
                    "pullCount": int(rp.get("pull_count") or 0),
                    "starCount": int(rp.get("star_count") or 0),
                    "description": str(rp.get("description") or "")[:160],
                    "url": f"https://hub.docker.com/r/mcp/{urllib.parse.quote(rname, safe='')}",
                })
    except Exception as exc:
        errors.append(f"docker_mcp:{type(exc).__name__}")
    return {"ok": bool(registry_servers or docker_repos), "query": q, "officialRegistryServers": registry_servers, "dockerMcpRepos": docker_repos, "errors": errors}


def _rdap_lookup(args: dict[str, Any]) -> dict[str, Any]:
    clean_dom = str(args.get("domain") or "").strip().lower().rstrip(".")
    if not clean_dom or not re.match(r"^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)+$", clean_dom):
        return {"ok": False, "domain": clean_dom, "error": "Invalid domain syntax"}
    if any(clean_dom.endswith(sfx) for sfx in (".local", ".internal", ".localhost", ".onion")):
        return {"ok": False, "domain": clean_dom, "error": "Restricted domain suffix"}
    if re.match(r"^\d{1,3}(\.\d{1,3}){3}$", clean_dom):
        return {"ok": False, "domain": clean_dom, "error": "IP literals not permitted"}
    data = json.loads(_http_get_bytes(f"https://rdap.org/domain/{urllib.parse.quote(clean_dom)}", timeout=8).decode("utf-8", errors="ignore"))
    events_map = {str(ev.get("eventAction")): str(ev.get("eventDate") or "")[:10] for ev in (data.get("events") or []) if isinstance(ev, dict) and ev.get("eventAction") and ev.get("eventDate")}
    nameservers = [str(ns.get("ldhName") or "").lower() for ns in (data.get("nameservers") or []) if isinstance(ns, dict) and ns.get("ldhName")]
    statuses = [str(s) for s in (data.get("status") or []) if isinstance(s, str)]
    return {"ok": True, "source": "rdap.org", "domain": str(data.get("ldhName") or clean_dom).lower(), "handle": str(data.get("handle") or ""), "status": statuses, "events": events_map, "nameservers": nameservers}


def _prediction_odds(args: dict[str, Any]) -> dict[str, Any]:
    clean_term = re.sub(r"\s+", " ", str(args.get("term") or "AI").strip())[:50] or "AI"
    lim = max(1, min(12, int(args.get("limit") or 6)))
    url = f"https://api.manifold.markets/v0/search-markets?term={urllib.parse.quote(clean_term)}&sort=liquidity&filter=open&limit={lim}"
    rows = json.loads(_http_get_bytes(url, timeout=8).decode("utf-8", errors="ignore"))
    markets = [
        {
            "id": str(m.get("id") or ""),
            "question": str(m.get("question") or "")[:150],
            "probability": round(float(m.get("probability") or 0.0), 4),
            "totalLiquidity": round(float(m.get("totalLiquidity") or 0.0), 2),
            "volume": round(float(m.get("volume") or 0.0), 2),
            "url": str(m.get("url") or "")[:230],
        }
        for m in (rows if isinstance(rows, list) else [])[:lim]
        if isinstance(m, dict)
    ]
    return {"ok": True, "source": "manifold.markets", "term": clean_term, "count": len(markets), "markets": markets}


def _geo_ai_audit(args: dict[str, Any]) -> dict[str, Any]:
    raw = str(args.get("domain") or "").strip().lower()
    if "://" in raw:
        dom = (urllib.parse.urlparse(raw).hostname or "").strip(".")
    else:
        dom = raw.split("/", 1)[0].split(":", 1)[0].strip(".")
    if not dom or not re.match(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+$", dom):
        return {"ok": False, "domain": dom, "error": "Invalid public domain syntax"}
    if any(dom.endswith(sfx) for sfx in (".local", ".internal", ".localhost", ".onion")):
        return {"ok": False, "domain": dom, "error": "Restricted domain suffix"}
    try:
        for info in socket.getaddrinfo(dom, 443, type=socket.SOCK_STREAM):
            ip_obj = ipaddress.ip_address(info[4][0])
            if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_reserved or ip_obj.is_multicast:
                return {"ok": False, "domain": dom, "error": "SSRF guard: non-public IP blocked"}
    except Exception:
        return {"ok": False, "domain": dom, "error": "DNS lookup failed"}

    def _get(path: str, max_b: int = 120_000) -> tuple[int, str, str]:
        req = urllib.request.Request(f"https://{dom}{path}", headers={"User-Agent": USER_AGENT}, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=6) as resp:
                return int(resp.status), str(resp.headers.get("Content-Type") or "").lower(), resp.read(max_b).decode("utf-8", errors="ignore")
        except urllib.error.HTTPError as err:
            return int(err.code), "", ""
        except Exception:
            return 0, "", ""

    st, _, html = _get("/", 260_000)
    has_title = 200 <= st < 300 and bool(re.search(r"<title[^>]*>\s*[^<\s]", html, re.IGNORECASE))
    has_desc = bool(re.search(r'<meta[^>]+name=["\']description["\'][^>]+content=["\'][^"\']+["\']', html, re.IGNORECASE))
    has_canon = bool(re.search(r'<link[^>]+rel=["\']canonical["\'][^>]+href=["\']https?://[^"\']+["\']', html, re.IGNORECASE))
    has_og = bool(re.search(r'<meta[^>]+property=["\']og:title["\']', html, re.IGNORECASE)) and bool(re.search(r'<meta[^>]+property=["\']og:description["\']', html, re.IGNORECASE))
    ld_types: set[str] = set()
    for m in re.finditer(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', html, re.IGNORECASE | re.DOTALL):
        try:
            obj = json.loads(m.group(1).strip())
            stack = [obj]
            while stack:
                cur = stack.pop()
                if isinstance(cur, dict):
                    tp = cur.get("@type")
                    if isinstance(tp, str) and tp.strip():
                        ld_types.add(tp.strip()[:40])
                    elif isinstance(tp, list):
                        ld_types.update(str(x)[:40] for x in tp if isinstance(x, str) and x.strip())
                    stack.extend(v for v in cur.values() if isinstance(v, (dict, list)))
                elif isinstance(cur, list):
                    stack.extend(cur)
        except Exception:
            continue

    llms_st, llms_ct, llms_body = _get("/llms.txt", 32_000)
    has_llms = 200 <= llms_st < 300 and "text/html" not in llms_ct and "<!doctype html" not in llms_body[:200].lower() and len(llms_body.strip()) >= 20

    bots = ("gptbot", "claudebot", "perplexitybot", "google-extended")
    rob_st, _, rob_body = _get("/robots.txt", 32_000)
    blocked: set[str] = set()
    if 200 <= rob_st < 300:
        cur_ags: list[str] = []
        saw = False
        for ln in rob_body.splitlines():
            clean = ln.split("#", 1)[0].strip()
            if ":" not in clean:
                continue
            k, v = [p.strip().lower() for p in clean.split(":", 1)]
            if k == "user-agent":
                if saw:
                    cur_ags, saw = [], False
                cur_ags.append(v)
            elif k in ("disallow", "allow"):
                saw = True
                if k == "disallow" and v == "/":
                    for ag in cur_ags:
                        if ag == "*":
                            blocked.update(bots)
                        for b in bots:
                            if b in ag:
                                blocked.add(b)

    sm_st, _, sm_body = _get("/sitemap.xml", 64_000)
    has_sitemap = 200 <= sm_st < 300 and ("<urlset" in sm_body.lower() or "<sitemapindex" in sm_body.lower())

    a2a_st, _, a2a_body = _get("/.well-known/agent.json", 24_000)
    has_a2a = False
    if 200 <= a2a_st < 300:
        try:
            has_a2a = isinstance(json.loads(a2a_body), dict)
        except Exception:
            pass
    mcp_st, _, mcp_body = _get("/.well-known/mcp.json", 24_000)
    has_mcp = False
    if 200 <= mcp_st < 300:
        try:
            has_mcp = isinstance(json.loads(mcp_body), dict)
        except Exception:
            pass

    score = (
        (10 if has_title else 0)
        + (10 if has_desc else 0)
        + (10 if has_canon else 0)
        + (10 if has_og else 0)
        + (15 if ld_types else 0)
        + (15 if has_llms else 0)
        + (10 if not blocked else 0)
        + (10 if has_sitemap else 0)
        + (5 if has_a2a else 0)
        + (5 if has_mcp else 0)
    )
    recs: list[str] = []
    if not has_llms:
        recs.append("Publish a plain-text /llms.txt summarizing products, APIs, and canonical docs.")
    if not ld_types:
        recs.append("Add Schema.org JSON-LD (<script type='application/ld+json'>) to the homepage.")
    if blocked:
        recs.append(f"Review robots.txt rules disallowing AI crawlers: {', '.join(sorted(blocked))}.")
    if not has_sitemap:
        recs.append("Publish a valid XML /sitemap.xml with canonical URLs.")
    return {
        "ok": st > 0,
        "domain": dom,
        "httpStatus": st,
        "geoScore": score,
        "grade": "A" if score >= 90 else "B" if score >= 75 else "C" if score >= 55 else "D" if score >= 35 else "F",
        "hasLlmsTxt": has_llms,
        "robotsAllowsAiCrawlers": not blocked,
        "blockedAiBots": sorted(blocked),
        "jsonLdTypes": sorted(ld_types)[:12],
        "hasSitemapXml": has_sitemap,
        "hasA2aAgentCard": has_a2a,
        "hasMcpManifest": has_mcp,
        "recommendations": recs,
    }


def _load_universal_scrapers():
    from pathlib import Path as _P
    wdir = _P(__file__).resolve().parent.parent.parent / "worker"
    if str(wdir) not in sys.path:
        sys.path.insert(0, str(wdir))
    import universal_opportunity_scrapers as uos  # noqa: PLC0415
    return uos


def _universal_webpage_scraper(args: dict[str, Any]) -> dict[str, Any]:
    url = str(args.get("url") or "").strip()
    try:
        return _load_universal_scrapers().scrape_public_webpage_intel(url)
    except Exception:
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.hostname in ("localhost", "127.0.0.1"):
            return {"ok": False, "error": "Only public https:// URLs are permitted"}
        raw = _http_get_bytes(url, max_bytes=200_000).decode("utf-8", errors="ignore")
        tm = re.search(r"<title[^>]*>(.*?)</title>", raw, re.I | re.S)
        return {"ok": True, "url": url, "title": re.sub(r"\s+", " ", tm.group(1)).strip()[:160] if tm else "", "bytes": len(raw)}


def _rss_atom_sitemap_scraper(args: dict[str, Any]) -> dict[str, Any]:
    url = str(args.get("url") or "").strip()
    kw = str(args.get("keyword") or "").strip()
    lim = max(1, min(40, int(args.get("limit") or 15)))
    try:
        return _load_universal_scrapers().scrape_rss_atom_or_sitemap(url, keyword=kw, limit=lim)
    except Exception:
        raw = _http_get_bytes(url, max_bytes=800_000)
        root = ET.fromstring(raw)
        locs = [el.text.strip() for el in root.iter() if el.tag.lower().endswith(("loc", "link")) and el.text and el.text.strip().startswith("http")]
        if kw:
            locs = [u for u in locs if kw.lower() in u.lower()]
        return {"ok": True, "url": url, "count": len(locs[:lim]), "items": [{"url": u} for u in locs[:lim]]}


def _eu_ted_tenders(args: dict[str, Any]) -> dict[str, Any]:
    q = str(args.get("query") or "software OR cybersecurity OR artificial intelligence").strip()
    lim = max(1, min(25, int(args.get("limit") or 10)))
    try:
        return _load_universal_scrapers().scrape_eu_ted_public_tenders(query=q, limit=lim)
    except Exception:
        clean_q = re.sub(r"[^A-Za-z0-9 ()\"\-_]", " ", q).strip()[:140] or "software"
        data = _http_post_json("https://api.ted.europa.eu/v3/notices/search", {"query": f"FT ~ ({clean_q})", "fields": ["ND", "TI", "PD"], "limit": lim, "page": 1})
        items = [{"noticeId": str(n.get("ND") or ""), "publishedDate": str(n.get("PD") or "")[:10], "url": f"https://ted.europa.eu/en/notice/-/detail/{urllib.parse.quote(str(n.get('ND') or ''))}"} for n in (data.get("notices") or [])[:lim] if isinstance(n, dict)]
        return {"ok": True, "source": "api.ted.europa.eu/v3", "count": len(items), "items": items}


def _plugin_extension_gaps(args: dict[str, Any]) -> dict[str, Any]:
    eco = str(args.get("ecosystem") or "wordpress").strip().lower()
    q = str(args.get("query") or "ai").strip()
    lim = max(1, min(20, int(args.get("limit") or 10)))
    try:
        return _load_universal_scrapers().scrape_plugin_and_extension_gaps(ecosystem=eco, query=q, limit=lim)
    except Exception as exc:
        return {"ok": False, "ecosystem": eco, "error": f"{type(exc).__name__}: {exc}"}


def _ct_wayback_recon(args: dict[str, Any]) -> dict[str, Any]:
    dom = str(args.get("domain") or "").strip().lower()
    mode = str(args.get("mode") or "both").strip().lower()
    lim = max(1, min(40, int(args.get("limit") or 15)))
    try:
        uos = _load_universal_scrapers()
        out: dict[str, Any] = {"ok": True, "domain": dom}
        if mode in ("both", "ct_subdomains"):
            out["ctSubdomains"] = uos.scrape_subdomain_and_ct_surface(dom, limit=lim)
        if mode in ("both", "wayback"):
            out["wayback"] = uos.scrape_wayback_domain_history(dom, limit=lim)
        return out
    except Exception as exc:
        return {"ok": False, "domain": dom, "error": f"{type(exc).__name__}: {exc}"}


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
    "free_mcp_registry_and_docker_scout": _mcp_reg_docker,
    "free_rdap_domain_intel": _rdap_lookup,
    "free_prediction_market_odds": _prediction_odds,
    "free_geo_ai_readiness_audit": _geo_ai_audit,
    "free_universal_webpage_scraper": _universal_webpage_scraper,
    "free_rss_atom_sitemap_scraper": _rss_atom_sitemap_scraper,
    "free_eu_ted_procurement_tenders": _eu_ted_tenders,
    "free_plugin_extension_gap_scraper": _plugin_extension_gaps,
    "free_ct_wayback_domain_recon": _ct_wayback_recon,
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
