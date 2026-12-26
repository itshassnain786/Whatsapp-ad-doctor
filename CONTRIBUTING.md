# Contributing

Thanks for helping make WhatsApp Ad Doctor better.

## Most valuable contributions

1. **A wrong verdict.** Share an anonymized CSV row (change the campaign
   name, keep the numbers) where the decision looks wrong, and say what
   you would have done instead. Rule changes start from real cases.
2. **Column presets** for other exports (TikTok, Google, other languages).
3. **Tests** for edge cases: zero chats, refunds, partial data.

## Ground rules

- Standard library only. No new dependencies without discussion.
- Every verdict must name its rule and numbers. No black-box scoring.
- No invented benchmarks. Compare against the seller's own target CPA.
- Run the tests before opening a PR:

```bash
python3 -m unittest discover -s tests -v
```
