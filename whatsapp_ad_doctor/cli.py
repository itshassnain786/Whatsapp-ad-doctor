"""Command line interface: python -m whatsapp_ad_doctor campaigns.csv --target-cpa 800"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .core import Campaign, Settings, Verdict, analyze, parse_csv, totals


def _fmt(value, spec="{:,.0f}", suffix=""):
    return "—" if value is None else spec.format(value) + suffix


def render_text(verdicts: list[Verdict], s: Settings) -> str:
    lines = [
        "WhatsApp Ad Doctor",
        f"Target CPA: {s.currency} {s.target_cpa:,.0f}  "
        f"(kill after {s.kill_multiple:g}x target spend with no orders)",
        "",
    ]
    for v in verdicts:
        c = v.campaign
        lines += [
            f"[{v.decision}] {c.name}",
            f"  Spend {s.currency} {c.spend:,.0f} | chats {c.chats:.0f} "
            f"({s.currency} {_fmt(c.cost_per_chat)}/chat) | orders {c.orders:.0f} "
            f"| CPA {s.currency} {_fmt(c.cpa)} | chat→order "
            f"{_fmt(c.chat_to_order * 100 if c.chat_to_order is not None else None, '{:.0f}', '%')}",
            f"  Why: {v.reason}",
            f"  Money: {v.money}",
            f"  Next: {v.next_step}",
        ]
        for flag in v.flags:
            lines.append(f"  Note: {flag}")
        lines.append("")
    t = totals([v.campaign for v in verdicts])
    lines.append(
        f"Totals: spend {s.currency} {t['spend']:,.0f}, chats {t['chats']:.0f}, "
        f"orders {t['orders']:.0f}, blended CPA {s.currency} "
        f"{_fmt(t['blended_cpa'])}, chat→order "
        f"{_fmt(t['chat_to_order'] * 100 if t['chat_to_order'] is not None else None, '{:.0f}', '%')}"
    )
    return "\n".join(lines)


def render_markdown(verdicts: list[Verdict], s: Settings) -> str:
    lines = [
        "# WhatsApp Ad Doctor report",
        "",
        f"Target CPA: **{s.currency} {s.target_cpa:,.0f}**",
        "",
        "| Campaign | Decision | Spend | Chats | Cost/chat | Orders | CPA | Chat→order |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for v in verdicts:
        c = v.campaign
        lines.append(
            f"| {c.name} | **{v.decision}** | {c.spend:,.0f} | {c.chats:.0f} | "
            f"{_fmt(c.cost_per_chat)} | {c.orders:.0f} | {_fmt(c.cpa)} | "
            f"{_fmt(c.chat_to_order * 100 if c.chat_to_order is not None else None, '{:.0f}', '%')} |"
        )
    lines.append("")
    for v in verdicts:
        lines += [
            f"## {v.decision} — {v.campaign.name}",
            "",
            f"- **Why:** {v.reason}",
            f"- **Money:** {v.money}",
            f"- **Next:** {v.next_step}",
        ]
        for flag in v.flags:
            lines.append(f"- **Note:** {flag}")
        lines.append("")
    return "\n".join(lines)


def render_json(verdicts: list[Verdict], s: Settings) -> str:
    payload = {
        "target_cpa": s.target_cpa,
        "currency": s.currency,
        "campaigns": [
            {
                "name": v.campaign.name,
                "decision": v.decision,
                "spend": v.campaign.spend,
                "impressions": v.campaign.impressions,
                "clicks": v.campaign.clicks,
                "chats": v.campaign.chats,
                "orders": v.campaign.orders,
                "revenue": v.campaign.revenue,
                "ctr": v.campaign.ctr,
                "cost_per_chat": v.campaign.cost_per_chat,
                "chat_to_order": v.campaign.chat_to_order,
                "cpa": v.campaign.cpa,
                "roas": v.campaign.roas,
                "reason": v.reason,
                "money": v.money,
                "next_step": v.next_step,
                "flags": v.flags,
            }
            for v in verdicts
        ],
        "totals": totals([v.campaign for v in verdicts]),
    }
    return json.dumps(payload, indent=2)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="whatsapp-ad-doctor",
        description="Kill / scale / hold decisions for click-to-WhatsApp ads, "
                    "from a CSV export. The math is scripted, not guessed.",
    )
    parser.add_argument("csv", help="CSV export from Ads Manager (or your own sheet)")
    parser.add_argument(
        "--target-cpa", type=float, required=True,
        help="Most you can pay for one order and still profit, e.g. 800",
    )
    parser.add_argument("--currency", default="PKR",
                        help="Currency label for the report (default: PKR)")
    parser.add_argument("--format", choices=("text", "markdown", "json"),
                        default="text")
    parser.add_argument("--kill-multiple", type=float, default=3.0,
                        help="Kill after this multiple of target CPA spent "
                             "with no orders (default: 3)")
    args = parser.parse_args(argv)

    if args.target_cpa <= 0:
        parser.error("--target-cpa must be greater than 0")

    try:
        text = Path(args.csv).read_text(encoding="utf-8-sig")
        campaigns: list[Campaign] = parse_csv(text)
    except (OSError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    settings = Settings(target_cpa=args.target_cpa, currency=args.currency,
                        kill_multiple=args.kill_multiple)
    verdicts = analyze(campaigns, settings)
    renderer = {"text": render_text, "markdown": render_markdown,
                "json": render_json}[args.format]
    print(renderer(verdicts, settings))
    # Exit 1 when something needs action, so scripts/CI can notice.
    return 1 if any(v.decision in ("KILL", "FIX FUNNEL", "FIX CREATIVE")
                    for v in verdicts) else 0


if __name__ == "__main__":
    raise SystemExit(main())
