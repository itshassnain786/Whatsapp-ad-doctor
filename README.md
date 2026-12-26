# WhatsApp Ad Doctor

**Kill, scale, or fix?** A decision tool for click-to-WhatsApp ads —
the funnel most ad tools ignore:

```
impressions → clicks → WhatsApp chats → orders → revenue
```

Most audit tools stop at cost-per-click or ROAS from a pixel. But if
your orders happen inside WhatsApp chats, the number that decides
profit is **chat → order**: a campaign with cheap chats can still lose
money if nobody buys after messaging you. WhatsApp Ad Doctor reads
your Ads Manager CSV export plus your own order count, and gives one
plain verdict per campaign, with the money behind it:

| Verdict | Meaning |
|---|---|
| **SCALE** | CPA well under your target, enough orders to trust it. Raise budget ~20%, re-check. |
| **HOLD** | Inside target but not proven yet, or above target but not proven bad. |
| **KILL** | Proven loser: 3× your target CPA spent with no orders, or CPA far above target. |
| **FIX FUNNEL** | Chats are cheap, orders are not. The ad works; the chat leaks (slow replies, price shock, no follow-up). |
| **FIX CREATIVE** | People see the ad and don't click. New hook/image before more budget. |
| **NEED DATA** | Too little spend to judge. Small samples never get a confident verdict. |

The math is scripted Python (standard library only), not an AI guess.
Every verdict names the rule and the numbers that triggered it. It
works as a plain CLI, and ships with an agent skill
(`skills/whatsapp-ad-doctor/SKILL.md`) so Claude Code / Codex / other
skill hosts can run it for you.

## Quick start (60 seconds)

No install, no API keys, no ad-account access. Python 3.10+.

```bash
git clone https://github.com/itshassnain786/whatsapp-ad-doctor.git
cd whatsapp-ad-doctor
python3 -m whatsapp_ad_doctor examples/sample-campaigns.csv --target-cpa 800
```

Output (sample data, target CPA = PKR 800):

```
[SCALE] Jhumka Eid Sale - Video A
  Spend PKR 18,400 | chats 612 (PKR 30/chat) | orders 74 | CPA PKR 249 | chat→order 12%
  Why: CPA PKR 249 is well under your PKR 800 target across 74 orders.
  Next: Raise budget by about 20%, wait 2-3 days, and re-run this check.

[FIX FUNNEL] Bracelet Broad - Image B
  Spend PKR 9,600 | chats 203 (PKR 47/chat) | orders 9 | CPA PKR 1,067 | chat→order 4%
  Why: Chats cost PKR 47 each but only 4% become orders...
  Money: At a 20% chat-to-order rate the same chats would give about
  41 orders instead of 9, with no extra ad spend.
```

Full sample report: [`examples/sample-report.md`](examples/sample-report.md)

## Use your own data

1. In Ads Manager, export your campaigns as CSV (include impressions,
   link clicks, messaging conversations started, amount spent,
   frequency).
2. Add two columns from your own records: **Orders** and **Revenue**
   per campaign. (WhatsApp orders are not tracked by the ad platform —
   this is the step everyone skips, and the one that matters.)
3. Work out your **target CPA**: selling price minus total cost per
   order (product + delivery + packaging). That is the most you can
   pay for one order and still profit.
4. Run it:

```bash
python3 -m whatsapp_ad_doctor my-campaigns.csv --target-cpa 800 --currency PKR
python3 -m whatsapp_ad_doctor my-campaigns.csv --target-cpa 12 --currency USD --format markdown
python3 -m whatsapp_ad_doctor my-campaigns.csv --target-cpa 800 --format json
```

Column names are matched flexibly (`Amount spent`, `Messaging
conversations started`, `Link clicks`, or plain `Spend`, `Chats`,
`Orders` from a hand-kept sheet all work). Exit code is `1` when any
campaign needs action, so you can script a weekly check.

## Install as an agent skill

Copy `skills/whatsapp-ad-doctor/` into your agent's skills folder
(e.g. `~/.claude/skills/` for Claude Code), or install with a skills
CLI that supports `SKILL.md` packages. Then just share your CSV and
ask: *"which of these campaigns should I kill?"* The skill makes the
agent run the script instead of estimating, and forbids inventing a
target CPA or benchmarks.

## How decisions are made

- **NEED DATA** — spend below one target CPA and no orders yet.
- **FIX CREATIVE** — CTR under 0.8% over 3,000+ impressions, no orders.
- **KILL** — 3× target CPA spent, no orders, few chats; or CPA above
  1.5× target over proven spend.
- **FIX FUNNEL** — 10+ chats and zero orders after real spend, or
  chat→order under 10% pushing CPA above target.
- **SCALE** — CPA at or below 0.7× target with at least 5 orders.
- **HOLD** — everything in between; the report says what would settle it.

Thresholds live in one place (`whatsapp_ad_doctor/core.py`, `Settings`)
and `--kill-multiple` is exposed on the CLI. Disagree with a rule?
Open an issue with your numbers — that is exactly the discussion this
project wants.

## Honest limits

- It judges the data you give it. Wrong order counts = wrong verdicts.
- It does not connect to Meta/TikTok APIs and never changes a live
  campaign. You make every change yourself.
- One export is a snapshot. A campaign can be in the learning phase or
  hit a bad weekend; re-run after 2–3 days before big moves.
- No invented benchmarks: verdicts compare a campaign against *your*
  target CPA, not against claimed industry averages.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

15 tests cover CSV parsing (Ads Manager headers, hand-kept sheets,
money symbols, total rows) and every verdict rule.

## Roadmap

- [ ] Day-by-day exports: trend verdicts (CPA rising 3 days in a row)
- [ ] Break-even chat→order rate calculator per product price
- [ ] TikTok / Google chat-campaign column presets
- [ ] Optional HTML report you can send to a client

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Real (anonymized) exports that
produce a wrong verdict are the most valuable contribution.

## License

MIT — see [LICENSE](LICENSE).
