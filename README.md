# Broad Bid, Small Stake: 0.12 SOL Momentum, 5 Slots, 20-Mint Probes

Entry for the make.fun bounty "Pump.fun 6H Paper Sprint (Dec 25)".
`main.py` is a low-concentration momentum bot: 0.12 SOL per coin, at
most 5 open positions, entries only on broad buy pressure (6+ buys,
4+ distinct buyers, no wallet over 45% of the bid, net inflow at least
0.8 SOL over 400 slots and accelerating, price up 5-120% in the
window). Exits are a 30% stop, a trailing stop armed at +50% that
sells below 65% of peak, and a 6000-slot time limit. Quiet windows
still satisfy the 20-distinct-mint guardrail with 0.02 SOL probe round
trips on liquid curves. Deterministic, standard library plus the
vendored SDK shim.
