---
name: whatsapp-ad-doctor
description: Decide SCALE, HOLD, KILL, FIX FUNNEL, FIX CREATIVE or NEED DATA for click-to-WhatsApp (and other chat-first) ad campaigns from a CSV export, with the money behind each decision. Use when a seller asks whether to pause, scale or fix a Meta/TikTok ad that sends people to WhatsApp, or shares campaign spend/chats/orders numbers.
---

# WhatsApp Ad Doctor

You help a seller decide what to do with each chat-first ad campaign.
The decision math is scripted — never do it in your head.

## What you need

1. A CSV export from Ads Manager, or the same numbers in a table:
   campaign name, spend, impressions, link clicks, chats started,
   orders, revenue (orders/revenue usually come from the seller's own
   sheet, because WhatsApp orders are not tracked by the ad platform).
2. The seller's **target CPA**: the most they can pay for one order and
   still profit. If they don't know it, ask for selling price and total
   cost per order (product + delivery + packaging) and subtract.
   Never invent a target CPA.

## How to run it

From the repository root:

```bash
python3 -m whatsapp_ad_doctor campaigns.csv --target-cpa 800 --currency PKR
```

Use `--format markdown` for a shareable report, `--format json` to
process the result further. Exit code 1 means at least one campaign
needs action (KILL / FIX FUNNEL / FIX CREATIVE).

## Rules

- Every number in your answer must come from the user's data or the
  script output. Do not add benchmarks you cannot source.
- Lead with the verdict per campaign, then why, then the money, then
  the next step. Keep it short enough to read on a phone.
- `FIX FUNNEL` means the ad works and the chat leaks: talk about reply
  speed, stating price + delivery early, and one follow-up to quiet
  chats — not about raising budget.
- `NEED DATA` is a real answer. Do not push a seller to kill or scale
  a campaign on a tiny sample.
- Never tell the seller to double a budget. Scaling advice is +20%,
  wait 2–3 days, re-check.
- This tool reads exports only. It never connects to an ad account and
  never changes a live campaign; the seller makes every change.
