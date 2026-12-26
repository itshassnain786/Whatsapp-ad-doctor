"""Core analysis for WhatsApp Ad Doctor.

Everything here is plain arithmetic on numbers the user exported from
Ads Manager (plus their own orders). No model guessing, no benchmarks
invented out of thin air: every verdict names the rule and the numbers
that triggered it.

The funnel this tool understands is the one most ad tools ignore:

    impressions -> clicks -> WhatsApp chats started -> orders -> revenue

A campaign can look fine on cost-per-click and still lose money because
chats never become orders. The verdicts separate those cases:

    SCALE       CPA is comfortably below target with enough orders.
    HOLD        Working, but not proven enough to push harder.
    KILL        Enough spend, no (or far too expensive) orders.
    FIX FUNNEL  Chats are cheap, orders are not: the problem is after
                the click (reply speed, price shock, no follow-up).
    FIX CREATIVE People see the ad and do not click.
    NEED DATA   Too little spend to judge. Small samples never get a
                confident verdict.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field

# Column aliases seen in Meta Ads Manager exports and in the spreadsheets
# small sellers keep by hand. Matching is case-insensitive and ignores
# spaces/underscores.
ALIASES = {
    "name": ["campaign", "campaign name", "ad name", "ad set name", "name", "ad"],
    "spend": ["spend", "amount spent", "cost", "ad spend", "amount spent (pkr)",
              "amount spent (usd)", "amount spent (inr)"],
    "impressions": ["impressions", "impr", "views"],
    "clicks": ["clicks", "link clicks", "clicks (all)", "outbound clicks"],
    "chats": ["chats", "messages", "messaging conversations started",
              "conversations started", "whatsapp chats", "chat started",
              "results", "leads"],
    "orders": ["orders", "purchases", "sales", "conversions", "order"],
    "revenue": ["revenue", "sales value", "purchase value", "conversion value",
                "order value", "amount"],
    "frequency": ["frequency", "freq"],
}


def _norm(header: str) -> str:
    return " ".join(header.strip().lower().replace("_", " ").split())


def _to_float(value) -> float:
    if value is None:
        return 0.0
    text = str(value).strip().replace(",", "").replace("%", "")
    for symbol in ("PKR", "Rs", "₹", "$", "€", "£"):
        text = text.replace(symbol, "")
    text = text.strip()
    if text in ("", "-", "—"):
        return 0.0
    try:
        return float(text)
    except ValueError:
        return 0.0


@dataclass
class Campaign:
    name: str
    spend: float = 0.0
    impressions: float = 0.0
    clicks: float = 0.0
    chats: float = 0.0
    orders: float = 0.0
    revenue: float = 0.0
    frequency: float = 0.0

    @property
    def ctr(self) -> float | None:
        return self.clicks / self.impressions if self.impressions else None

    @property
    def cpc(self) -> float | None:
        return self.spend / self.clicks if self.clicks else None

    @property
    def cost_per_chat(self) -> float | None:
        return self.spend / self.chats if self.chats else None

    @property
    def chat_to_order(self) -> float | None:
        return self.orders / self.chats if self.chats else None

    @property
    def cpa(self) -> float | None:
        return self.spend / self.orders if self.orders else None

    @property
    def roas(self) -> float | None:
        return self.revenue / self.spend if self.spend and self.revenue else None


@dataclass
class Verdict:
    campaign: Campaign
    decision: str  # SCALE / HOLD / KILL / FIX FUNNEL / FIX CREATIVE / NEED DATA
    reason: str
    money: str
    next_step: str
    flags: list[str] = field(default_factory=list)


@dataclass
class Settings:
    target_cpa: float          # most you can pay for one order and still profit
    currency: str = "PKR"
    kill_multiple: float = 3.0  # spend >= this x target CPA with 0 orders = KILL
    scale_ratio: float = 0.7    # CPA <= this x target (and enough orders) = SCALE
    min_orders_to_scale: int = 5
    weak_chat_to_order: float = 0.10
    weak_ctr: float = 0.008


def parse_csv(text: str) -> list[Campaign]:
    """Parse an Ads Manager export (or a hand-kept sheet) into campaigns."""
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("CSV has no header row.")
    header_map: dict[str, str] = {}
    normalized = {_norm(h): h for h in reader.fieldnames if h}
    for field_name, aliases in ALIASES.items():
        for alias in aliases:
            if _norm(alias) in normalized:
                header_map[field_name] = normalized[_norm(alias)]
                break
    missing = [f for f in ("name", "spend") if f not in header_map]
    if missing:
        raise ValueError(
            "CSV is missing required column(s): " + ", ".join(missing)
            + ". Expected at least a campaign name and spend column; "
            "see examples/sample-campaigns.csv."
        )
    campaigns: list[Campaign] = []
    for row in reader:
        name = str(row.get(header_map["name"], "")).strip()
        if not name or name.lower() in ("total", "totals"):
            continue
        values = {}
        for field_name in ("spend", "impressions", "clicks", "chats",
                           "orders", "revenue", "frequency"):
            if field_name in header_map:
                values[field_name] = _to_float(row.get(header_map[field_name]))
        campaigns.append(Campaign(name=name, **values))
    if not campaigns:
        raise ValueError("No campaign rows found in the CSV.")
    return campaigns


def _money(settings: Settings, amount: float) -> str:
    return f"{settings.currency} {amount:,.0f}"


def judge(c: Campaign, s: Settings) -> Verdict:
    flags: list[str] = []
    if c.frequency and c.frequency >= 3:
        flags.append(
            f"Frequency {c.frequency:.1f}: the same people keep seeing this ad; "
            "expect rising costs unless the creative changes."
        )
    if c.chats and c.clicks and c.chats > c.clicks:
        flags.append(
            "Chats are higher than link clicks: check whether 'chats' counts "
            "repeat conversations, or clicks are under-reported."
        )

    # Not enough spend to judge anything yet.
    if c.spend < s.target_cpa and c.orders == 0:
        return Verdict(
            c, "NEED DATA",
            f"Spent {_money(s, c.spend)}, less than one target CPA "
            f"({_money(s, s.target_cpa)}), with no orders yet. That is too "
            "little evidence to kill or scale.",
            f"Decision needs about {_money(s, s.kill_multiple * s.target_cpa)} "
            "of spend (or a first order) before it means anything.",
            "Leave it running until spend reaches "
            f"{_money(s, s.kill_multiple * s.target_cpa)} or the first order lands.",
            flags,
        )

    # People see it, nobody clicks.
    if c.ctr is not None and c.impressions >= 3000 and c.ctr < s.weak_ctr \
            and c.orders == 0:
        return Verdict(
            c, "FIX CREATIVE",
            f"CTR is {c.ctr * 100:.2f}% over {c.impressions:,.0f} impressions "
            "with 0 orders. The ad itself is not earning the click.",
            f"{_money(s, c.spend)} spent so far bought attention, not buyers.",
            "New first 2 seconds / first image, price or offer visible up "
            "front, then re-test. Do not raise budget on this creative.",
            flags,
        )

    # Plenty of spend, nobody bought.
    if c.orders == 0 and c.spend >= s.kill_multiple * s.target_cpa:
        if c.chats >= 10:
            return Verdict(
                c, "FIX FUNNEL",
                f"{c.chats:.0f} chats started and 0 orders after "
                f"{_money(s, c.spend)} spend. People are interested enough to "
                "message; they are not buying after the chat starts.",
                f"Every extra day at this rate burns about "
                f"{_money(s, c.spend)} with nothing back until the chat "
                "handling changes.",
                "Pause budget increases. Check first-reply time, whether the "
                "price is stated early, and whether anyone follows up chats "
                "that went quiet. Fix that before spending more.",
                flags,
            )
        return Verdict(
            c, "KILL",
            f"Spent {_money(s, c.spend)} "
            f"({c.spend / s.target_cpa:.1f}x your target CPA) with 0 orders "
            f"and only {c.chats:.0f} chats.",
            f"Stopping now saves the next {_money(s, c.spend)} this campaign "
            "would likely burn the same way.",
            "Pause it. Move the budget to a campaign that already produces "
            "orders, or test a new creative/audience as a fresh campaign.",
            flags,
        )

    # Orders exist from here on.
    assert c.cpa is not None
    if c.cpa > 1.5 * s.target_cpa and c.spend >= s.kill_multiple * s.target_cpa:
        return Verdict(
            c, "KILL",
            f"CPA is {_money(s, c.cpa)} against a {_money(s, s.target_cpa)} "
            f"target ({c.cpa / s.target_cpa:.1f}x), over "
            f"{_money(s, c.spend)} spend. This is proven, not bad luck.",
            f"Each order loses roughly {_money(s, c.cpa - s.target_cpa)} "
            "against your target before product cost.",
            "Pause it, or cut budget hard and only keep it if a specific fix "
            "(new creative, tighter audience) is being tested.",
            flags,
        )

    if (c.chat_to_order is not None and c.chats >= 20
            and c.chat_to_order < s.weak_chat_to_order
            and c.cpa > s.target_cpa):
        return Verdict(
            c, "FIX FUNNEL",
            f"Chats cost {_money(s, c.cost_per_chat or 0)} each but only "
            f"{c.chat_to_order * 100:.0f}% become orders, pushing CPA to "
            f"{_money(s, c.cpa)} (target {_money(s, s.target_cpa)}). "
            "The ad is doing its job; the chat is leaking.",
            f"At a 20% chat-to-order rate the same chats would give about "
            f"{c.chats * 0.20:.0f} orders instead of {c.orders:.0f}, with no "
            "extra ad spend.",
            "Reply faster, state price + delivery charges in the first "
            "message, and follow up quiet chats once. Re-measure before "
            "touching the budget.",
            flags,
        )

    if c.cpa <= s.scale_ratio * s.target_cpa and c.orders >= s.min_orders_to_scale:
        return Verdict(
            c, "SCALE",
            f"CPA {_money(s, c.cpa)} is well under your "
            f"{_money(s, s.target_cpa)} target across {c.orders:.0f} orders.",
            f"Each order leaves about {_money(s, s.target_cpa - c.cpa)} of "
            "headroom against target; a 20% budget step tests whether that "
            "holds at higher spend.",
            "Raise budget by about 20%, wait 2-3 days, and re-run this check. "
            "Do not double it in one jump.",
            flags,
        )

    if c.cpa <= s.target_cpa:
        return Verdict(
            c, "HOLD",
            f"CPA {_money(s, c.cpa)} is inside your {_money(s, s.target_cpa)} "
            f"target, but only {c.orders:.0f} order(s) so far — not proven "
            "enough to scale.",
            f"Headroom is {_money(s, s.target_cpa - c.cpa)} per order; a few "
            "more orders will show whether it is real.",
            f"Keep budget flat until at least {s.min_orders_to_scale} orders, "
            "then re-run.",
            flags,
        )

    return Verdict(
        c, "HOLD",
        f"CPA {_money(s, c.cpa)} is above your {_money(s, s.target_cpa)} "
        "target but spend is not yet high enough to call it proven.",
        f"Overpaying by about {_money(s, c.cpa - s.target_cpa)} per order "
        "so far.",
        f"Give it until {_money(s, s.kill_multiple * s.target_cpa)} total "
        "spend. If CPA is still above target then, kill or fix the funnel.",
        flags,
    )


def analyze(campaigns: list[Campaign], settings: Settings) -> list[Verdict]:
    return [judge(c, settings) for c in campaigns]


def totals(campaigns: list[Campaign]) -> dict:
    spend = sum(c.spend for c in campaigns)
    chats = sum(c.chats for c in campaigns)
    orders = sum(c.orders for c in campaigns)
    revenue = sum(c.revenue for c in campaigns)
    return {
        "spend": spend,
        "chats": chats,
        "orders": orders,
        "revenue": revenue,
        "blended_cpa": spend / orders if orders else None,
        "cost_per_chat": spend / chats if chats else None,
        "chat_to_order": orders / chats if chats else None,
        "roas": revenue / spend if spend and revenue else None,
    }
