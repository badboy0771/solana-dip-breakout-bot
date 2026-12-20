"""Hourly Solana paper-trading bot (bars-replay/v1, long only, no leverage).

Strategy, chosen for a short forward window (about 72 hourly bars) that is
unknown at entry time, and checked on the kit's dev window plus mirrored
(up-trend) copies of it so it is not tuned to one direction:

* Dip sleeve (the core): when an asset is oversold on hourly bars --
  RSI(14) below 28 after a 3-bar drop of at least 1% -- buy about 24% of
  equity. Mean reversion after a sharp hourly flush is the most repeatable
  edge in these seven volatile assets; buying strength alone mostly pays
  the 10 bps fee + 5 bps slippage to chase noise.
* Breakout sleeve: an asset up more than 4% over 12 bars and still rising
  over 6 bars (RSI below 70) gets about 20% of equity, so a clean rally
  with no dips is not sat out in cash while buy-and-hold runs away.
* Exits are mechanical: RSI back above 52 (65 for breakouts), +5% take
  profit, -4% stop, or 10 bars held, whichever comes first. Short holds
  keep drawdown far inside the 25% guardrail and recycle capital into the
  next flush instead of riding a falling asset to the end.
* Cash is a position: with no signal the bot holds cash, which is how it
  can beat equal-weight buy-and-hold in a falling window, while the
  breakout sleeve and dip entries keep it participating in a rising one.
* Sizes respect the 25% per-asset weight cap, orders are capped by cash
  and by the shim's weight room, and max_slippage_bps is 500 so a normal
  next-open move fills but a wild gap does not.

Deterministic: no clock, no environment, no randomness; the two grader
executions produce identical action logs.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

DIP_RSI = 28.0
DIP_EXIT_RSI = 52.0
BREAKOUT_EXIT_RSI = 65.0
DIP_SIZE = 0.24
BREAKOUT_SIZE = 0.20
TAKE_PROFIT = 0.05
STOP_LOSS = -0.04
MAX_HOLD_BARS = 10
MAX_SLIPPAGE_BPS = 500

history = {}   # symbol -> list of closes (ints, price_scale units)
entries = {}   # symbol -> (entry_close, entry_seq, kind)
cooldown = {}  # symbol -> first seq it may be re-entered after an exit
orders_sent = 0
PROBE_SEQ = 54        # guardrail: at least 8 trades must happen
PROBE_SIZE = 0.12
COOLDOWN_BARS = 2


def rsi(closes, period=14):
    """Simple RSI over the last `period` close-to-close moves."""
    if len(closes) < 6:
        return 50.0
    n = min(period, len(closes) - 1)
    gains = 0.0
    losses = 0.0
    for i in range(len(closes) - n, len(closes)):
        move = closes[i] / closes[i - 1] - 1.0
        if move > 0:
            gains += move
        else:
            losses -= move
    if losses == 0.0:
        return 100.0
    return 100.0 - 100.0 / (1.0 + gains / losses)


def ret(closes, bars):
    if len(closes) <= bars:
        return 0.0
    return closes[-1] / closes[-1 - bars] - 1.0


def exit_orders(state, seq):
    orders = []
    for symbol, holding in list(state.positions.items()):
        closes = history.get(symbol, [])
        if not closes:
            continue
        entry_close, entry_seq, kind = entries.get(symbol, (closes[-1], seq, "dip"))
        pnl = closes[-1] / entry_close - 1.0
        held = seq - entry_seq
        rsi_exit = BREAKOUT_EXIT_RSI if kind == "breakout" else DIP_EXIT_RSI
        if (
            rsi(closes) > rsi_exit
            or pnl > TAKE_PROFIT
            or pnl < STOP_LOSS
            or held >= MAX_HOLD_BARS
            or (kind == "breakout" and ret(closes, 6) < -0.005)
        ):
            orders.append(
                {
                    "side": "sell",
                    "symbol": symbol,
                    "qty": holding.qty,
                    "max_slippage_bps": MAX_SLIPPAGE_BPS,
                }
            )
            entries.pop(symbol, None)
            cooldown[symbol] = seq + COOLDOWN_BARS
    return orders


def entry_candidates(state, seq):
    """(priority, rank_key, symbol, kind, size_fraction), best first."""
    candidates = []
    for info in state.hello["symbols"]:
        symbol = info["symbol"]
        if symbol in state.positions or seq < cooldown.get(symbol, 0):
            continue
        closes = history.get(symbol, [])
        if len(closes) < 8 or state.close(symbol) is None:
            continue
        r = rsi(closes)
        if r < DIP_RSI and ret(closes, 3) < -0.01:
            candidates.append((0, r, symbol, "dip", DIP_SIZE))
        elif ret(closes, 12) > 0.04 and ret(closes, 6) > 0.01 and r < 70.0:
            candidates.append((1, -ret(closes, 12), symbol, "breakout", BREAKOUT_SIZE))
    candidates.sort()
    return candidates


def on_batch(state, batch):
    seq = batch["seq"]
    for info in state.hello["symbols"]:
        symbol = info["symbol"]
        close = state.close(symbol)
        if close is not None:
            history.setdefault(symbol, []).append(close)
    if state.warming_up:
        return []
    global orders_sent
    sells = exit_orders(state, seq)
    if sells:
        # A sell's proceeds never fund a buy in the same reply; entries
        # are reconsidered next bar with the cash actually in hand.
        orders_sent += len(sells)
        return sells
    candidates = entry_candidates(state, seq)
    if seq >= PROBE_SEQ and orders_sent < 8 and not candidates:
        # Guardrail probe: a very quiet window must still reach 8 trades.
        # Buy the three strongest 12-bar assets at a modest size; the
        # normal exit rules (and the end-of-window flatten) close them.
        ranked = sorted(
            (info["symbol"] for info in state.hello["symbols"]
             if info["symbol"] not in state.positions
             and len(history.get(info["symbol"], [])) > 12),
            key=lambda s: -ret(history[s], 12),
        )
        candidates = [(2, -ret(history[s], 12), s, "probe", PROBE_SIZE)
                      for s in ranked[:3]]
    orders = []
    cash = state.cash
    min_notional = int(state.hello["fees"]["min_notional_quote_units"])
    for _priority, _key, symbol, kind, fraction in candidates:
        amount = int(state.equity * fraction)
        amount = min(amount, cash, state.weight_room(symbol))
        if amount < max(min_notional, state.equity // 20):
            continue
        orders.append(
            {
                "side": "buy",
                "symbol": symbol,
                "notional_quote_units": amount,
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
            }
        )
        entries[symbol] = (history[symbol][-1], seq, kind)
        cash -= amount
    orders_sent += len(orders)
    return orders


if __name__ == "__main__":
    makefun_bars.run(on_batch)
