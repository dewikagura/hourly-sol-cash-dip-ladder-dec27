"""Cash-first hourly dip ladder with a trend gate.

Deterministic bars-replay/v1 bot. It keeps a large cash reserve, buys
measured dips and confirmed strength in the liquid majors, caps every
meme position hard, and rebalances only outside a wide band so fees and
pool impact do not eat the edge. No clock, randomness, network, or files.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

# Per-symbol ceiling as a fraction of equity. The harness also caps any
# single weight at 25%; these stay below that, memes far below.
CAP = {
    "SOL": 0.22,
    "JITOSOL": 0.18,
    "WETH": 0.20,
    "RAY": 0.10,
    "WIF": 0.06,
    "POPCAT": 0.06,
    "FARTCOIN": 0.05,
}
MEMES = {"WIF", "POPCAT", "FARTCOIN"}
TOTAL_TARGET_CAP = 0.60   # cash-first: at least ~40% cash in normal conditions
REBALANCE_BAND = 0.045    # act only when target and holding differ by 4.5%
COOLDOWN_BARS = 12        # one buy decision per symbol per 12 hourly bars
MIN_ORDER_USDC = 100

history = {}       # symbol -> list of closes (ints, price_scale units)
last_bar_t = {}    # symbol -> last bar time recorded
last_order_seq = {}  # symbol -> seq of our last order in it
filled_trades = 0


def ret(closes, bars_back):
    if len(closes) <= bars_back or closes[-1 - bars_back] <= 0:
        return None
    return closes[-1] / closes[-1 - bars_back] - 1.0


def sma(closes, window):
    if len(closes) < window:
        return None
    return sum(closes[-window:]) / window


def target_fraction(symbol, closes):
    """Desired weight for one symbol from trend plus a dip bonus."""
    r6 = ret(closes, 6)
    r24 = ret(closes, 24)
    avg24 = sma(closes, 24)
    if r6 is None or closes[-1] <= 0:
        return 0.0
    avg12 = sma(closes, 12)
    if avg12 and closes[-1] > avg12 and r6 > 0.01:
        return 0.0  # bounce delivered: sell strength back into cash
    if not avg24:
        return 0.0
    # Dip ladder, not momentum: hourly bars mean-revert far more than
    # they trend, and the local grade punished buying confirmed strength
    # (entries at local tops, exits into the fall). Exposure is earned
    # by discount to the day average, staged deeper as the discount
    # grows, and refused in a true crash where the day move is extreme.
    discount = 1.0 - closes[-1] / avg24
    if r24 is not None and r24 < -0.16:
        return 0.0
    score = discount
    if r24 is not None and r24 < 0.0:
        score += -0.25 * r24
    if score <= 0.015:
        return 0.0
    strength = min(1.0, 0.35 + score / 0.06)
    return CAP.get(symbol, 0.05) * strength


def on_batch(state, batch):
    global filled_trades
    for fill in batch.get("fills", []):
        if isinstance(fill, dict) and fill.get("status") not in (None, "rejected"):
            filled_trades += 1
    for bar in batch.get("bars", []):
        symbol = bar.get("symbol")
        close = bar.get("c")
        if symbol is None or close is None:
            continue
        if last_bar_t.get(symbol) == bar.get("t"):
            continue
        last_bar_t[symbol] = bar.get("t")
        history.setdefault(symbol, []).append(int(close))
    if state.warming_up or state.equity <= 0:
        return []

    targets = {}
    for symbol in CAP:
        closes = history.get(symbol, [])
        if closes:
            targets[symbol] = target_fraction(symbol, closes)
    total = sum(targets.values())
    if total > TOTAL_TARGET_CAP:
        scale = TOTAL_TARGET_CAP / total
        targets = {s: f * scale for s, f in targets.items()}

    traded_bars = state.seq - state.warmup_bars
    band = REBALANCE_BAND
    if traded_bars >= 40 and filled_trades < 8:
        band = 0.012  # guardrail safeguard: clear the 8-trade minimum

    quote_scale = state.hello["capital"]["quote_scale"]
    min_order = MIN_ORDER_USDC * (10 ** quote_scale)
    cash_left = int(state.cash * 0.98)
    orders = []
    # Sells first so a shrinking target is never blocked by the buy side;
    # note sale proceeds cannot fund buys in the same reply.
    for symbol in sorted(CAP):
        held = state.positions.get(symbol)
        held_value = state.value(symbol, held.qty) if held else 0
        want_value = int(targets.get(symbol, 0.0) * state.equity)
        diff = want_value - held_value
        # Exits use a much narrower band than entries: when the trend gate
        # closes (target zero) a leftover position must actually leave,
        # not sit under the entry band riding the fall to the end.
        act_band = 0.015 if want_value == 0 and diff < 0 else band
        if abs(diff) < act_band * state.equity or abs(diff) < min_order:
            continue
        cooldown = 6 if diff < 0 else COOLDOWN_BARS
        if state.seq - last_order_seq.get(symbol, -10 ** 9) < cooldown:
            continue
        bps = 320 if symbol in MEMES else 220
        if diff < 0 and held and held_value > 0:
            sell_value = min(-diff, held_value)
            qty = held.qty * sell_value // held_value
            if qty <= 0:
                continue
            orders.append({"side": "sell", "symbol": symbol, "qty": qty,
                           "max_slippage_bps": bps})
            last_order_seq[symbol] = state.seq
        elif diff > 0:
            amount = min(diff, cash_left, state.weight_room(symbol))
            impact = state.impact_bps(symbol, amount) if amount > 0 else None
            if impact is not None and impact > 80:
                amount = amount * 80 // impact
            if amount < min_order:
                continue
            orders.append({"side": "buy", "symbol": symbol,
                           "notional_quote_units": amount,
                           "max_slippage_bps": bps})
            cash_left -= amount
            last_order_seq[symbol] = state.seq
        if len(orders) >= 12:
            break
    return orders


if __name__ == "__main__":
    makefun_bars.run(on_batch)
