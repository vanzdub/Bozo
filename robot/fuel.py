"""Visitors are the fuel. How genuinely new, verified knowledge moves his journey.

Progress is hidden: five internal stocks (power, antenna, signal, repairs,
navigation). The page never shows them as numbers or bars; it only shows their
effects (a longer antenna, less static...). Levels use log scaling, so there is
always a next step and no finish line.
"""
import math

from . import config
from .textutil import content_words


def lesson_credit(verdict, novelty, substance, correction=False, connects=False):
    """Raw credit for one lesson, before the per-person daily soft cap."""
    c = config.VERDICT_WEIGHT.get(verdict, 0.0) * novelty * substance
    if correction:
        c *= config.CORRECTION_BONUS
    if connects:
        c *= config.CONNECT_BONUS
    return round(c, 4)


def soft_cap(raw, cap=config.CONTRIBUTOR_DAILY_CAP):
    """One person's credit for a day: rises fast at first, then flattens at `cap`."""
    return cap * (1 - math.exp(-raw / cap))


def contributor_delta(raw_before, credit, distinct_today):
    """Fuel actually added when a person with `raw_before` credit today earns `credit`."""
    if credit <= 0:
        return 0.0
    gained = soft_cap(raw_before + credit) - soft_cap(raw_before)
    diversity = 1 + config.DIVERSITY_BONUS * math.log2(max(1, distinct_today))
    return gained * diversity


_TOPIC_WORDS = {s: set(ws.split()) for s, ws in config.STOCK_TOPICS.items()}


def route(stocks, amount, text):
    """Split `amount` between stocks: 60 % by topic words, 40 % spread evenly."""
    ws = set(content_words(text))
    hits = {s: len(ws & tw) for s, tw in _TOPIC_WORDS.items()}
    total = sum(hits.values())
    even = amount * (0.4 if total else 1.0) / len(config.STOCKS)
    for s in config.STOCKS:
        stocks[s] = stocks.get(s, 0.0) + even
        if total:
            stocks[s] += amount * 0.6 * hits.get(s, 0) / total
    return stocks


def remove(stocks, amount):
    """Take fuel back out evenly (admin wiped a memory)."""
    for s in config.STOCKS:
        stocks[s] = max(0.0, stocks.get(s, 0.0) - amount / len(config.STOCKS))
    return stocks


def drain(stocks, pending, days):
    """Forgotten memories slowly drain their fuel: at most 1 % of each stock per day."""
    if pending <= 0 or days <= 0:
        return stocks, pending
    total = sum(stocks.values())
    can = total * config.FORGET_DRAIN_PER_DAY * days
    take = min(pending, can)
    if total > 0:
        for s in config.STOCKS:
            stocks[s] = max(0.0, stocks[s] - take * stocks[s] / total)
    return stocks, pending - take


def level(stock):
    return math.log2(1 + stock / config.STOCK_SCALE)


def levels(stocks):
    return {s: level(stocks.get(s, 0.0)) for s in config.STOCKS}


def world_effects(stocks):
    """What visitors can see. Whole levels only; never numbers."""
    lv = {s: int(v) for s, v in levels(stocks).items()}
    return {
        "antenna_segments": 1 + lv["antenna"],          # taller antenna
        "static": max(0.0, 1.0 - 0.12 * lv["signal"]),   # less static in his speech
        "panel_patches": lv["power"],                    # patched solar panel
        "repairs": lv["repairs"],                        # fixed parts on his body
        "console_lights": lv["navigation"],              # lights on the star console
    }
