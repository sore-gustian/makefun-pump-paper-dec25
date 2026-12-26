"""Low-concentration momentum bot for the pump.fun 6H paper sprint.

Capital is 10 SOL with at most 5 open positions and a 1%-of-real-reserve
order cap, so no single coin can carry the run: stake is 0.12 SOL per
coin, entries need broad buy pressure (several distinct buyers, no
wallet dominating), and exits are a hard stop, a trailing stop that arms
only after a real gain, and a time limit. Small probe round trips keep
the 20-distinct-mint guardrail satisfied even in a quiet window.
Deterministic: no clock, no randomness, insertion-ordered dicts only.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bot  # noqa: E402

SOL = makefun_bot.LAMPORTS_PER_SOL
STAKE = 5 * SOL // 100           # 0.05 SOL per coin, never concentrated
PROBE = 2 * SOL // 100           # 0.02 SOL guardrail probe (min round trip 0.01)
MIN_BUY = SOL // 100             # 0.01 SOL
WINDOW = 400                     # slots of tape judged at entry (~160 s)
MIN_AGE = 150                    # skip the bundled-launch dump window
STOP = 0.85                      # sell whole below 85% of cost, fees bite fast
TRAIL_ARM = 1.30                 # trailing stop arms at +30%
TRAIL_KEEP = 0.80                # then sell below 80% of peak value
MAX_HOLD = 1500                  # slots (~10 min) then leave
PROBE_HOLD = 80
COOLDOWN = 3000

tape = {}        # mint -> list of (slot, signed_lamports, user, price)
entered = {}     # mint -> entry count this run
last_exit = {}   # mint -> slot of last exit
peak = {}        # mint -> best marked value while held
held_since = {}  # mint -> slot first seen held
probe_mints = set()
bought_mints = set()
last_buy_slot = -10**9


def price_of(curve):
    if curve.virtual_token_reserves <= 0:
        return 0.0
    return curve.virtual_quote_reserves / curve.virtual_token_reserves


def record(state, batch):
    for e in batch["events"]:
        if e["event"] != "TradeEvent":
            continue
        mint = e["mint"]
        curve = state.curves.get(mint)
        if curve is None:
            continue
        amount = int(e["sol_amount"])
        signed = amount if e["is_buy"] else -amount
        rows = tape.setdefault(mint, [])
        rows.append((e["slot"], signed, e["user"], price_of(curve)))
        cutoff = e["slot"] - WINDOW * 2
        while rows and rows[0][0] < cutoff:
            rows.pop(0)


def signal(state, mint):
    """Broad, accelerating buy pressure on a mature, liquid curve."""
    curve = state.curves.get(mint)
    if curve is None or curve.complete or curve.created_slot is None:
        return False
    slot = state.slot
    if slot - curve.created_slot < MIN_AGE:
        return False
    rq = curve.real_quote_reserves
    if rq < 8 * SOL or rq > 40 * SOL:
        return False
    rows = [r for r in tape.get(mint, []) if r[0] >= slot - WINDOW]
    buys = [r for r in rows if r[1] > 0]
    if len(buys) < 10:
        return False
    net = sum(r[1] for r in rows)
    if net < 2 * SOL:
        return False
    by_user = {}
    for _, amount, user, _ in buys:
        by_user[user] = by_user.get(user, 0) + amount
    if len(by_user) < 6:
        return False
    if max(by_user.values()) > 0.45 * sum(by_user.values()):
        return False  # one wallet is the whole bid: bundled, skip
    start_price = rows[0][3]
    now_price = price_of(curve)
    if start_price <= 0 or now_price <= 0:
        return False
    rise = now_price / start_price - 1.0
    if rise < 0.10 or rise > 0.60:
        return False  # flat tape, or already ran too far to chase
    newer = sum(r[1] for r in rows if r[0] >= slot - WINDOW // 2)
    older = net - newer
    return newer >= older  # inflow accelerating, not fading


def exits(state):
    orders = []
    slot = state.slot
    for mint, holding in list(state.positions.items()):
        curve = state.curves.get(mint)
        if curve is None or curve.complete:
            continue
        held_since.setdefault(mint, slot)
        value = price_of(curve) * holding.token_amount
        peak[mint] = max(peak.get(mint, 0.0), value)
        cost = holding.cost_lamports
        held = slot - held_since[mint]
        reason = None
        if mint in probe_mints and held >= PROBE_HOLD:
            reason = "probe done"
        elif cost > 0 and value < STOP * cost:
            reason = "stop"
        elif peak[mint] > TRAIL_ARM * cost and value < TRAIL_KEEP * peak[mint]:
            reason = "trail"
        elif held >= MAX_HOLD:
            reason = "time"
        if reason:
            orders.append({
                "side": "sell", "mint": mint,
                "token_amount": holding.token_amount,
                "max_slippage_bps": 10_000,
            })
            last_exit[mint] = slot
            peak.pop(mint, None)
            held_since.pop(mint, None)
            probe_mints.discard(mint)
    return orders


def on_batch(state, batch):
    global last_buy_slot
    record(state, batch)
    orders = exits(state)
    caps = state.hello["caps"]
    tx = state.tx_fee_lamports()
    free = state.free_cash_lamports()
    slots = caps["max_open_positions"] - state.committed_position_count()
    # Mints touched by this batch, in stream order, are the candidates.
    seen = []
    for e in batch["events"]:
        if e["mint"] not in seen:
            seen.append(e["mint"])
    # Equity brake: marked equity under 9.7 SOL stops new signal entries;
    # only guardrail probes may still run. Cash alone is not equity while
    # positions are open, so add their marked values back.
    equity = state.cash + sum(
        price_of(state.curves[m]) * h.token_amount
        for m, h in state.positions.items() if m in state.curves)
    for mint in seen:
        if equity < 97 * SOL // 10:
            break
        if slots <= 0 or len(orders) >= caps["max_orders_per_batch"]:
            break
        if mint in state.positions or entered.get(mint, 0) >= 1:
            continue
        if state.slot - last_exit.get(mint, -10**9) < COOLDOWN:
            continue
        if not signal(state, mint):
            continue
        amount = min(STAKE, state.max_buy_lamports(mint))
        if amount < MIN_BUY or free < amount + tx:
            continue
        orders.append({
            "side": "buy", "mint": mint, "quote_lamports": amount,
            "max_slippage_bps": 1500,
        })
        entered[mint] = entered.get(mint, 0) + 1
        bought_mints.add(mint)
        last_buy_slot = state.slot
        free -= amount + tx
        slots -= 1
    # Guardrail probe: 20 distinct mints need a round trip each. If the
    # signal has been quiet and we are short of distinct mints, probe the
    # most liquid curve with recent buys for 0.02 SOL and sell it back.
    if (len(bought_mints) < 24 and slots > 0
            and state.slot - last_buy_slot > 1500
            and len(orders) < caps["max_orders_per_batch"]):
        best = None
        for mint in seen:
            curve = state.curves.get(mint)
            if curve is None or curve.complete or mint in bought_mints:
                continue
            if not (10 * SOL <= curve.real_quote_reserves <= 80 * SOL):
                continue
            recent_buys = sum(1 for r in tape.get(mint, [])
                              if r[1] > 0 and r[0] >= state.slot - WINDOW)
            if recent_buys < 3:
                continue
            if best is None or curve.real_quote_reserves > best[1]:
                best = (mint, curve.real_quote_reserves)
        if best is not None:
            mint = best[0]
            amount = min(PROBE, state.max_buy_lamports(mint))
            if amount >= MIN_BUY and free >= amount + tx:
                orders.append({
                    "side": "buy", "mint": mint, "quote_lamports": amount,
                    "max_slippage_bps": 1500,
                })
                entered[mint] = entered.get(mint, 0) + 1
                bought_mints.add(mint)
                probe_mints.add(mint)
                last_buy_slot = state.slot
    return orders


if __name__ == "__main__":
    makefun_bot.run(on_batch)
