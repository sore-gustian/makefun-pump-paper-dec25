[![make.fun](https://make.fun/badge/u-anhtan7d123-pump-fun-6h-paper-sprint-dec-25-192eb899.svg)](https://make.fun/bounty/u-anhtan7d123-pump-fun-6h-paper-sprint-dec-25-192eb899)
[![rank](https://make.fun/badge/u-anhtan7d123-pump-fun-6h-paper-sprint-dec-25-192eb899/sore-gustian/makefun-pump-paper-dec25/rank.svg)](https://make.fun/bounty/u-anhtan7d123-pump-fun-6h-paper-sprint-dec-25-192eb899/leaderboard)
[![reward](https://make.fun/badge/u-anhtan7d123-pump-fun-6h-paper-sprint-dec-25-192eb899/sore-gustian/makefun-pump-paper-dec25/reward.svg)](https://make.fun/bounty/u-anhtan7d123-pump-fun-6h-paper-sprint-dec-25-192eb899)

# Broad Bid, Small Stake: 0.05 SOL Momentum, 5 Slots, Equity Brake

Entry for the make.fun bounty "Pump.fun 6H Paper Sprint (Dec 25)".
`main.py` is a low-concentration momentum bot: 0.05 SOL per coin, at
most 5 open positions, entries only on broad buy pressure (10+ buys,
6+ distinct buyers, no wallet over 45% of the bid, net inflow at least
2 SOL over 400 slots and accelerating, price up 10-60% in the
window), and no new signal entries once marked equity falls under
9.7 SOL. Exits are a 15% stop, a trailing stop armed at +30% that
sells below 80% of peak, and a 1500-slot time limit. Quiet windows
still satisfy the 20-distinct-mint guardrail with 0.02 SOL probe round
trips on liquid curves. Deterministic, standard library plus the
vendored SDK shim.
