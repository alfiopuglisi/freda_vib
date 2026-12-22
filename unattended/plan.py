"""Shared helpers for unattended VIB runs: the plan file and the AVR schedule in absolute UTC.

Everything is computed from absolute times, so any script can be killed and restarted (crash, reboot)
and picks up where the plan says it should be."""
import datetime as dt
import json

UTC = dt.timezone.utc


def ts(s):
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))


def load(path):
    with open(path, encoding='utf-8') as f:
        p = json.load(f)
    p['until'] = ts(p['until_utc'])
    return p


def states(plan):
    """List of (start, end, on) for every AVR state of every block."""
    out = []
    for b in plan.get('avr_blocks', []):
        t0, step = ts(b['start_utc']), dt.timedelta(minutes=b['state_min'])
        on = b.get('first', 'on') == 'on'
        for k in range(b['states']):
            out.append((t0 + k * step, t0 + (k + 1) * step, on if k % 2 == 0 else not on))
    return out


def wanted(plan, now):
    """(on, state_end) for the state that should be active now; (None, next_start) outside the blocks."""
    st = states(plan)
    for a, b, on in st:
        if a <= now < b:
            return on, b
    nxt = [a for a, _, _ in st if a > now]
    return None, (min(nxt) if nxt else None)


def target(plan, now):
    """(on, next_boundary): the AVR state the plan wants now, using idle_avr outside the blocks."""
    on, nxt = wanted(plan, now)
    if on is None:
        on = plan.get('idle_avr', 'off') == 'on'
    return on, nxt
