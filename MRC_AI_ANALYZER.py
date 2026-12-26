
# ============================================================
# MRC AI ANALYZER FINAL
# CORRECTED COMPLETE WEB INTEGRATION EDITION
# Educational Rule-Based Analyzer
# BTCUSDT | Binance Public API
# M5 / M15 / H1
# ============================================================

import urllib.request
import json
import io
from contextlib import redirect_stdout
from datetime import datetime, timezone, timedelta
from collections import Counter

# ---------------- CONFIGURATION ----------------

BASE_URL = "https://data-api.binance.vision/api/v3"
SYMBOL = "BTCUSDT"
LIMIT = 150

TIMEFRAMES = {
    "M5": {"interval": "5m", "seconds": 300},
    "M15": {"interval": "15m", "seconds": 900},
    "H1": {"interval": "1h", "seconds": 3600}
}

LEFT = 3
RIGHT = 3
VOLUME_PERIOD = 20
VOLUME_THRESHOLD = 1.5
BODY_THRESHOLD = 0.60
FOLLOW_BARS = 3

UAE = timezone(timedelta(hours=4))


# ---------------- UTILITIES ----------------

def line():
    print("=" * 65)


def get_json(url):
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0"}
    )

    with urllib.request.urlopen(request, timeout=20) as response:
        return json.loads(response.read().decode("utf-8"))


def get_server_time():
    data = get_json(BASE_URL + "/time")
    return int(data["serverTime"])


def get_time_string(ms):
    return datetime.fromtimestamp(
        ms / 1000,
        UAE
    ).strftime("%Y-%m-%d %H:%M:%S")


# ---------------- DATA COLLECTION ----------------

def fetch_candles(interval, server_time):

    url = (
        BASE_URL
        + "/klines?symbol="
        + SYMBOL
        + "&interval="
        + interval
        + "&limit="
        + str(LIMIT)
    )

    raw = get_json(url)

    candles = []

    for row in raw:

        candle = {
            "open_time": int(row[0]),
            "open": float(row[1]),
            "high": float(row[2]),
            "low": float(row[3]),
            "close": float(row[4]),
            "volume": float(row[5]),
            "close_time": int(row[6])
        }

        if candle["close_time"] < server_time:
            candles.append(candle)

    return candles


# ---------------- DATA QUALITY AUDIT ----------------

def data_quality(candles, seconds, server_time):

    result = {
        "gaps": 0,
        "duplicates": 0,
        "invalid": 0,
        "order_errors": 0,
        "age_ms": None,
        "passed": False
    }

    if len(candles) < 30:
        return result

    seen = set()

    for i, c in enumerate(candles):

        if c["open_time"] in seen:
            result["duplicates"] += 1

        seen.add(c["open_time"])

        if (
            c["high"] < c["low"]
            or c["high"] < max(c["open"], c["close"])
            or c["low"] > min(c["open"], c["close"])
            or c["volume"] < 0
        ):
            result["invalid"] += 1

        if i > 0:

            difference = (
                c["open_time"]
                - candles[i - 1]["open_time"]
            )

            expected = seconds * 1000

            if difference != expected:
                result["gaps"] += 1

            if c["open_time"] <= candles[i - 1]["open_time"]:
                result["order_errors"] += 1

    result["age_ms"] = (
        server_time - candles[-1]["close_time"]
    )

    result["passed"] = (
        result["gaps"] == 0
        and result["duplicates"] == 0
        and result["invalid"] == 0
        and result["order_errors"] == 0
        and 0 <= result["age_ms"] <= seconds * 2000
    )

    return result


# ---------------- SWING DETECTION ----------------

def detect_swings(candles):

    highs = []
    lows = []

    for i in range(LEFT, len(candles) - RIGHT):

        current_high = candles[i]["high"]
        current_low = candles[i]["low"]

        left_highs = [
            candles[j]["high"]
            for j in range(i - LEFT, i)
        ]

        right_highs = [
            candles[j]["high"]
            for j in range(i + 1, i + RIGHT + 1)
        ]

        left_lows = [
            candles[j]["low"]
            for j in range(i - LEFT, i)
        ]

        right_lows = [
            candles[j]["low"]
            for j in range(i + 1, i + RIGHT + 1)
        ]

        if (
            current_high > max(left_highs)
            and current_high > max(right_highs)
        ):
            highs.append({
                "index": i,
                "confirm": i + RIGHT,
                "price": current_high
            })

        if (
            current_low < min(left_lows)
            and current_low < min(right_lows)
        ):
            lows.append({
                "index": i,
                "confirm": i + RIGHT,
                "price": current_low
            })

    return highs, lows


# ---------------- MARKET STRUCTURE ----------------

def get_structure(swings):

    if len(swings) < 2:
        return "UNKNOWN"

    previous = swings[-2]["price"]
    latest = swings[-1]["price"]

    if latest > previous:
        return "HH"

    if latest < previous:
        return "LH"

    return "EQUAL"


def get_low_structure(lows):

    if len(lows) < 2:
        return "UNKNOWN"

    previous = lows[-2]["price"]
    latest = lows[-1]["price"]

    if latest > previous:
        return "HL"

    if latest < previous:
        return "LL"

    return "EQUAL"


def calculate_structure(highs, lows):

    high_state = get_structure(highs)
    low_state = get_low_structure(lows)

    if high_state == "HH" and low_state == "HL":
        overall = "BULLISH"

    elif high_state == "LH" and low_state == "LL":
        overall = "BEARISH"

    else:
        overall = "MIXED"

    return high_state, low_state, overall


# ---------------- SWING LIFECYCLE ----------------

def audit_swings(candles, swings, kind):

    output = []

    for swing in swings:

        first_wick = None
        first_close = None

        for j in range(swing["confirm"] + 1, len(candles)):

            c = candles[j]
            level = swing["price"]

            if kind == "HIGH":

                wick_broken = c["high"] > level
                close_broken = c["close"] > level

            else:

                wick_broken = c["low"] < level
                close_broken = c["close"] < level

            if wick_broken and first_wick is None:
                first_wick = j

            if close_broken and first_close is None:
                first_close = j

        if first_close is not None:
            state = "CLOSE_BROKEN"

        elif first_wick is not None:
            state = "WICK_ONLY"

        else:
            state = "ACTIVE"

        output.append({
            "index": swing["index"],
            "confirm": swing["confirm"],
            "price": swing["price"],
            "first_wick": first_wick,
            "first_close": first_close,
            "state": state
        })

    return output


def lifecycle_counts(highs, lows):

    counts = Counter(
        s["state"] for s in highs + lows
    )

    return {
        "ACTIVE": counts["ACTIVE"],
        "WICK_ONLY": counts["WICK_ONLY"],
        "CLOSE_BROKEN": counts["CLOSE_BROKEN"]
    }


# ---------------- EVENT STRENGTH ----------------

def calculate_strength(candles, index):

    c = candles[index]

    candle_range = c["high"] - c["low"]

    if candle_range > 0:

        body_ratio = (
            abs(c["close"] - c["open"])
            / candle_range
        )

    else:
        body_ratio = 0

    previous_volumes = [
        candles[j]["volume"]
        for j in range(
            max(0, index - VOLUME_PERIOD),
            index
        )
    ]

    if previous_volumes:

        average_volume = (
            sum(previous_volumes)
            / len(previous_volumes)
        )

    else:
        average_volume = 0

    if average_volume > 0:

        volume_ratio = (
            c["volume"] / average_volume
        )

    else:
        volume_ratio = 0

    strength = (
        "STRONG"
        if (
            body_ratio >= BODY_THRESHOLD
            and volume_ratio >= VOLUME_THRESHOLD
        )
        else "WEAK"
    )

    return {
        "body": body_ratio,
        "volume": volume_ratio,
        "strength": strength
    }


# ---------------- EVENT GENERATION ----------------

def generate_events(candles, highs, lows):

    events = []
    trend = "UNKNOWN"

    used_highs = set()
    used_lows = set()

    for i in range(1, len(candles)):

        confirmed_highs = [
            s for s in highs
            if s["confirm"] < i
        ]

        confirmed_lows = [
            s for s in lows
            if s["confirm"] < i
        ]

        high_event = None
        low_event = None

        if confirmed_highs:

            s = confirmed_highs[-1]

            if (
                s["index"] not in used_highs
                and candles[i - 1]["close"] <= s["price"]
                and candles[i]["close"] > s["price"]
            ):
                high_event = s

        if confirmed_lows:

            s = confirmed_lows[-1]

            if (
                s["index"] not in used_lows
                and candles[i - 1]["close"] >= s["price"]
                and candles[i]["close"] < s["price"]
            ):
                low_event = s

        if high_event and low_event:

            events.append({
                "index": i,
                "direction": "AMBIGUOUS",
                "type": "BOTH_LEVELS_BROKEN",
                "swing_index": None,
                "swing_confirm": None,
                "level": None,
                "previous_trend": trend,
                "strength": calculate_strength(candles, i)
            })

            continue

        if high_event:

            direction = "BULLISH"
            swing = high_event
            used_highs.add(swing["index"])

        elif low_event:

            direction = "BEARISH"
            swing = low_event
            used_lows.add(swing["index"])

        else:
            continue

        previous_trend = trend

        if trend == "UNKNOWN":
            event_type = "INITIAL_BREAK"

        elif trend == direction:
            event_type = "BOS"

        else:
            event_type = "CHoCH"

        events.append({
            "index": i,
            "direction": direction,
            "type": event_type,
            "swing_index": swing["index"],
            "swing_confirm": swing["confirm"],
            "level": swing["price"],
            "previous_trend": previous_trend,
            "strength": calculate_strength(candles, i)
        })

        trend = direction

    return events, trend


# ---------------- EVENT AUDIT ----------------

def audit_events(candles, highs, lows, events):

    high_lookup = {
        s["index"]: s for s in highs
    }

    low_lookup = {
        s["index"]: s for s in lows
    }

    results = []
    seen_keys = set()
    duplicate_count = 0

    for event in events:

        if event["direction"] == "AMBIGUOUS":

            results.append({
                "status": "REVIEW",
                "checks": 0,
                "total": 6
            })

            continue

        direction = event["direction"]
        index = event["index"]
        swing_index = event["swing_index"]
        level = event["level"]

        if direction == "BULLISH":

            swing = high_lookup.get(swing_index)

        else:

            swing = low_lookup.get(swing_index)

        checks = []

        # 1. Source swing exists and matches level
        checks.append(
            swing is not None
            and swing["price"] == level
        )

        # 2. Swing confirmation happened before event
        checks.append(
            swing is not None
            and swing["confirm"] == event["swing_confirm"]
            and event["swing_confirm"] < index
        )

        # 3. Candle close crossed the level
        if direction == "BULLISH":

            cross_valid = (
                candles[index - 1]["close"] <= level
                and candles[index]["close"] > level
            )

        else:

            cross_valid = (
                candles[index - 1]["close"] >= level
                and candles[index]["close"] < level
            )

        checks.append(cross_valid)

        # 4. Source swing is earlier than event
        checks.append(swing_index < index)

        # 5. No repeated source swing
        key = (direction, swing_index)

        duplicate = key in seen_keys

        if duplicate:
            duplicate_count += 1

        seen_keys.add(key)

        checks.append(not duplicate)

        # 6. Event label matches previous trend
        previous_trend = event["previous_trend"]

        if previous_trend == "UNKNOWN":

            trend_valid = (
                event["type"] == "INITIAL_BREAK"
            )

        elif previous_trend == direction:

            trend_valid = (
                event["type"] == "BOS"
            )

        else:

            trend_valid = (
                event["type"] == "CHoCH"
            )

        checks.append(trend_valid)

        results.append({
            "status": "VALID" if all(checks) else "REVIEW",
            "checks": sum(checks),
            "total": len(checks)
        })

    return results, duplicate_count


# ---------------- FOLLOW-THROUGH AUDIT ----------------

def follow_through(candles, events):

    results = []

    for event in events:

        if event["direction"] == "AMBIGUOUS":

            results.append("NOT_APPLICABLE")
            continue

        index = event["index"]
        level = event["level"]

        future = candles[
            index + 1:index + 1 + FOLLOW_BARS
        ]

        if len(future) < FOLLOW_BARS:

            results.append("PENDING")
            continue

        if event["direction"] == "BULLISH":

            reclaimed = any(
                c["close"] < level
                for c in future
            )

        else:

            reclaimed = any(
                c["close"] > level
                for c in future
            )

        results.append(
            "RECLAIMED" if reclaimed else "HELD"
        )

    return results


# ---------------- BREAKOUT DIAGNOSTIC ----------------

def breakout_check(candles):

    if len(candles) < 25:

        return {
            "breakout": "INSUFFICIENT_DATA",
            "volume": "UNKNOWN",
            "retest": "UNKNOWN"
        }

    latest = candles[-1]
    previous = candles[-21:-1]

    resistance = max(
        c["high"] for c in previous
    )

    support = min(
        c["low"] for c in previous
    )

    average_volume = (
        sum(c["volume"] for c in previous)
        / len(previous)
    )

    if latest["close"] > resistance:

        breakout = "BULLISH"

    elif latest["close"] < support:

        breakout = "BEARISH"

    else:

        breakout = "NONE"

    if breakout == "NONE":

        volume_status = "NOT_APPLICABLE"
        retest = "NOT_APPLICABLE"

    else:

        ratio = (
            latest["volume"] / average_volume
            if average_volume > 0 else 0
        )

        volume_status = (
            "CONFIRMED"
            if ratio >= VOLUME_THRESHOLD
            else "NOT_CONFIRMED"
        )

        retest = "WAITING_FOR_FUTURE_CANDLES"

    return {
        "breakout": breakout,
        "volume": volume_status,
        "retest": retest
    }


# ---------------- EVENT STATISTICS ----------------

def event_statistics(events):

    stats = Counter()

    for e in events:

        if e["direction"] == "AMBIGUOUS":
            stats["AMBIGUOUS"] += 1
            continue

        key = e["direction"] + "_" + e["type"]
        stats[key] += 1

    return stats


# ---------------- TIMEFRAME ANALYSIS ----------------

def analyze_timeframe(name, config, server_time):

    line()
    print("TIMEFRAME:", name)
    line()

    candles = fetch_candles(
        config["interval"],
        server_time
    )

    if len(candles) < 30:
        raise ValueError("Insufficient completed candles")

    quality = data_quality(
        candles,
        config["seconds"],
        server_time
    )

    highs, lows = detect_swings(candles)

    high_state, low_state, overall = (
        calculate_structure(highs, lows)
    )

    high_lifecycle = audit_swings(
        candles, highs, "HIGH"
    )

    low_lifecycle = audit_swings(
        candles, lows, "LOW"
    )

    lifecycle = lifecycle_counts(
        high_lifecycle,
        low_lifecycle
    )

    events, trend = generate_events(
        candles, highs, lows
    )

    event_audits, duplicates = audit_events(
        candles, highs, lows, events
    )

    follow_results = follow_through(
        candles, events
    )

    breakout = breakout_check(candles)

    stats = event_statistics(events)

    valid = sum(
        1 for a in event_audits
        if a["status"] == "VALID"
    )

    review = sum(
        1 for a in event_audits
        if a["status"] == "REVIEW"
    )

    passed_checks = sum(
        a["checks"] for a in event_audits
    )

    total_checks = sum(
        a["total"] for a in event_audits
    )

    score = (
        passed_checks / total_checks * 100
        if total_checks else 0
    )

    follow_counts = Counter(follow_results)

    # ---------------- PRINT REPORT ----------------

    print("CANDLES:", len(candles))
    print("LATEST PRICE:", candles[-1]["close"])

    print(
        "DATA QUALITY:",
        "PASSED" if quality["passed"] else "REVIEW"
    )

    print("DATA AGE MS:", quality["age_ms"])
    print("DATA GAPS:", quality["gaps"])
    print("DUPLICATES:", quality["duplicates"])
    print("INVALID CANDLES:", quality["invalid"])
    print("ORDER ERRORS:", quality["order_errors"])

    print("\nMARKET STRUCTURE")
    print("HIGH STRUCTURE:", high_state)
    print("LOW STRUCTURE:", low_state)
    print("OVERALL STRUCTURE:", overall)

    print("\nTREND MEMORY")
    print("CURRENT TREND:", trend)

    print("\nEVENT AUDIT")
    print("TOTAL EVENTS:", len(events))
    print("VALID EVENTS:", valid)
    print("REVIEW EVENTS:", review)
    print("DUPLICATE EVENTS:", duplicates)

    print("BULLISH BOS:", stats["BULLISH_BOS"])
    print("BEARISH BOS:", stats["BEARISH_BOS"])
    print("BULLISH CHoCH:", stats["BULLISH_CHoCH"])
    print("BEARISH CHoCH:", stats["BEARISH_CHoCH"])
    print("INITIAL BREAKS:", stats["BULLISH_INITIAL_BREAK"] + stats["BEARISH_INITIAL_BREAK"])
    print("AMBIGUOUS EVENTS:", stats["AMBIGUOUS"])

    print("\nSWING LIFECYCLE AUDIT")
    print("HIGH SWINGS:", len(high_lifecycle))
    print("LOW SWINGS:", len(low_lifecycle))
    print("ACTIVE:", lifecycle["ACTIVE"])
    print("WICK ONLY:", lifecycle["WICK_ONLY"])
    print("CLOSE BROKEN:", lifecycle["CLOSE_BROKEN"])

    lifecycle_total = (
        lifecycle["ACTIVE"]
        + lifecycle["WICK_ONLY"]
        + lifecycle["CLOSE_BROKEN"]
    )

    print(
        "LIFECYCLE COUNT CHECK:",
        "PASS" if lifecycle_total == len(highs) + len(lows) else "REVIEW"
    )

    print("\nFOLLOW-THROUGH AUDIT")
    print("HELD:", follow_counts["HELD"])
    print("RECLAIMED:", follow_counts["RECLAIMED"])
    print("PENDING:", follow_counts["PENDING"])

    print("\nEVENT HISTORY — LAST 5")

    for event, audit, follow in list(
        zip(events, event_audits, follow_results)
    )[-5:]:

        age = len(candles) - 1 - event["index"]

        print(
            "TYPE:", event["type"],
            "| DIR:", event["direction"],
            "| AGE:", age,
            "| LEVEL:", event["level"],
            "| AUDIT:", audit["status"],
            "| CHECKS:",
            str(audit["checks"]) + "/" + str(audit["total"]),
            "| FOLLOW:", follow
        )

        strength = event["strength"]

        print(
            "BODY:", round(strength["body"], 3),
            "| VOLUME:", round(strength["volume"], 3),
            "| STRENGTH:", strength["strength"]
        )

    print(
        "\nINTERNAL VALIDATION SCORE:",
        round(score, 2),
        "%"
    )

    print("NOTE: This is internal rule consistency, not prediction accuracy.")

    print("\nBREAKOUT DIAGNOSTIC")
    print("BREAKOUT:", breakout["breakout"])
    print("VOLUME CONFIRMATION:", breakout["volume"])
    print("RETEST:", breakout["retest"])

    print(
        "\nDATA AUDIT:",
        "PASS" if quality["passed"] else "REVIEW"
    )

    event_pass = (
        review == 0
        and duplicates == 0
        and lifecycle_total == len(highs) + len(lows)
    )

    print(
        "EVENT AUDIT:",
        "PASS" if event_pass else "REVIEW"
    )

    return {
        "name": name,
        "trend": trend,
        "structure": overall,
        "events": len(events),
        "valid": valid,
        "review": review,
        "duplicates": duplicates,
        "data_passed": quality["passed"],
        "score": score,
        "follow": follow_counts,
        "event_stats": stats,
        "lifecycle_pass": (
            lifecycle_total == len(highs) + len(lows)
        )
    }


# ---------------- MULTI-TIMEFRAME SUMMARY ----------------

def multi_timeframe_report(results):

    line()
    print("MULTI-TIMEFRAME DASHBOARD")
    line()

    for r in results:

        print(
            r["name"],
            "| TREND:", r["trend"],
            "| STRUCTURE:", r["structure"],
            "| EVENTS:", r["events"],
            "| REVIEW:", r["review"],
            "| DATA:",
            "PASS" if r["data_passed"] else "REVIEW"
        )

    directional_trends = [
        r["trend"] for r in results
        if r["trend"] in ("BULLISH", "BEARISH")
    ]

    if not directional_trends:

        trend_consistency = "UNKNOWN"

    elif len(set(directional_trends)) == 1:

        trend_consistency = "ALIGNED"

    else:

        trend_consistency = "MIXED"

    directional_structures = [
        r["structure"] for r in results
        if r["structure"] in ("BULLISH", "BEARISH")
    ]

    if not directional_structures:

        structure_consistency = "ALL_MIXED_OR_UNKNOWN"

    elif (
        len(set(directional_structures)) == 1
        and len(directional_structures) == len(results)
    ):

        structure_consistency = "ALIGNED"

    else:

        structure_consistency = "MIXED_OR_INCOMPLETE"

    print("\nTREND CONSISTENCY:", trend_consistency)
    print("STRUCTURE CONSISTENCY:", structure_consistency)

    return trend_consistency, structure_consistency


# ---------------- MAIN ----------------

def main():

    line()
    print("MRC AI ANALYZER FINAL")
    print("CORRECTED COMPLETE EDITION")
    line()

    print("UAE TIME:", datetime.now(UAE).isoformat())
    print("MARKET:", SYMBOL)
    print("SOURCE: BINANCE PUBLIC API")
    print("TIMEFRAMES: M5 / M15 / H1")

    server_time = get_server_time()

    print("SERVER TIME:", get_time_string(server_time))

    results = []

    for name, config in TIMEFRAMES.items():

        try:

            result = analyze_timeframe(
                name,
                config,
                server_time
            )

            results.append(result)

        except Exception as error:

            line()
            print("TIMEFRAME:", name)
            print("ANALYSIS ERROR:", str(error))

    trend_consistency, structure_consistency = (
        multi_timeframe_report(results)
        if results
        else ("UNKNOWN", "UNKNOWN")
    )

    line()
    print("FINAL DIAGNOSTIC REPORT")
    line()

    print(
        "TIMEFRAMES COMPLETED:",
        len(results),
        "/", len(TIMEFRAMES)
    )

    print(
        "TOTAL EVENTS:",
        sum(r["events"] for r in results)
    )

    print(
        "TOTAL VALID EVENTS:",
        sum(r["valid"] for r in results)
    )

    print(
        "TOTAL REVIEW EVENTS:",
        sum(r["review"] for r in results)
    )

    print(
        "TOTAL DUPLICATES:",
        sum(r["duplicates"] for r in results)
    )

    print(
        "TOTAL BULLISH BOS:",
        sum(r["event_stats"]["BULLISH_BOS"] for r in results)
    )

    print(
        "TOTAL BEARISH BOS:",
        sum(r["event_stats"]["BEARISH_BOS"] for r in results)
    )

    print(
        "TOTAL BULLISH CHoCH:",
        sum(r["event_stats"]["BULLISH_CHoCH"] for r in results)
    )

    print(
        "TOTAL BEARISH CHoCH:",
        sum(r["event_stats"]["BEARISH_CHoCH"] for r in results)
    )

    all_data_passed = (
        len(results) == len(TIMEFRAMES)
        and all(r["data_passed"] for r in results)
    )

    all_events_passed = (
        len(results) == len(TIMEFRAMES)
        and all(
            r["review"] == 0
            and r["duplicates"] == 0
            and r["lifecycle_pass"]
            for r in results
        )
    )

    print(
        "OVERALL DATA STATUS:",
        "PASSED" if all_data_passed else "REVIEW REQUIRED"
    )

    print(
        "OVERALL EVENT STATUS:",
        "PASSED" if all_events_passed else "REVIEW REQUIRED"
    )

    print("TREND CONSISTENCY:", trend_consistency)
    print("STRUCTURE CONSISTENCY:", structure_consistency)

    print("FOLLOW-THROUGH: HISTORICAL DIAGNOSTIC ONLY")
    print("ANALYZER TYPE: RULE-BASED EDUCATIONAL TOOL")
    print("PREDICTION GUARANTEE: NONE")

    line()
    print("ANALYSIS COMPLETE")
    line()


# ---------------- WEB INTEGRATION ----------------

def run_for_web():

    buffer = io.StringIO()

    try:

        with redirect_stdout(buffer):
            main()

        return {
            "status": "COMPLETED",
            "report": buffer.getvalue()
        }

    except Exception as error:

        return {
            "status": "ERROR",
            "error": str(error),
            "report": buffer.getvalue()
        }


# ---------------- RUN PROGRAM ----------------

if __name__ == "__main__":

    try:
        main()

    except Exception as error:

        line()
        print("PROGRAM ERROR:", str(error))
        print("CHECK INTERNET CONNECTION OR API STATUS.")
        line()
