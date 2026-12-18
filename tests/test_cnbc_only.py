"""Macro pulse is CNBC only: freshness by CNBC's own quote time, and no Yahoo call at all."""
import datetime as dt
import sys
from pathlib import Path
from unittest.mock import Mock

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gather as G
import validate as V

TODAY = dt.date(2026, 12, 4)
PULLED = G.pd.Timestamp("2026-12-04T08:35:20-05:00")
YIELD_SYMBOLS = {"US2Y": 4.806, "US5Y": 4.868, "US10Y": 5.032, "US30Y": 5.391}
VOL_SYMBOLS = {"VIX": 19.43, "VIX9D": 17.99}
NO_YAHOO = "Yahoo must not be called for the macro pulse"


def quote(symbol, last, stamp, change="+0.10"):
    return {"symbol": symbol, "last": f"{last}", "change": change,
            "last_time": stamp, "curmktstatus": "REG_MKT"}


def cnbc_response(quotes):
    return httpx.Response(200, json={"FormattedQuoteResult": {"FormattedQuote": quotes}},
                          request=httpx.Request("GET", "https://example.invalid"))


@pytest.fixture
def feeds(monkeypatch):
    """Serve CNBC from fixtures; every Yahoo entry point fails the test if touched."""
    stamps = {}
    omitted = set()
    down = set()

    def get(url, params=None, **kwargs):
        assert "yahoo" not in url.lower(), NO_YAHOO
        assert "quote.cnbc.com" in url, f"unexpected host in test: {url}"
        symbols = (params or {})["symbols"].split("|")
        if any(s in down for s in symbols):
            return httpx.Response(503, request=httpx.Request("GET", url))
        table = {**YIELD_SYMBOLS, **VOL_SYMBOLS}
        return cnbc_response([quote(s, table[s], stamps.get(s, "2026-12-04T08:35:15.000-0500"))
                              for s in symbols if s not in omitted])

    http = Mock(side_effect=get)
    monkeypatch.setattr(G.httpx, "get", http)
    monkeypatch.setattr(G.pd.Timestamp, "now", lambda **kw: PULLED)
    yahoo = {"pull_daily": Mock(side_effect=AssertionError(NO_YAHOO)),
             "download": Mock(side_effect=AssertionError(NO_YAHOO)),
             "Ticker": Mock(side_effect=AssertionError(NO_YAHOO))}
    monkeypatch.setattr(G, "pull_daily", yahoo["pull_daily"])
    monkeypatch.setattr(G.yf, "download", yahoo["download"])
    monkeypatch.setattr(G.yf, "Ticker", yahoo["Ticker"])
    # The labelled end-of-day official fallbacks are covered elsewhere; here they are absent.
    monkeypatch.setattr(G, "treasury_yields", lambda _: {
        "tenors": {}, "source": "UNAVAILABLE", "failures": [], "error": "Yields unavailable: synthetic"})
    monkeypatch.setattr(G, "cboe_vol_official", lambda: {
        "error": "Cboe curve unavailable: synthetic", "failures": [("Cboe VIX", "synthetic")]})
    yield {"stamps": stamps, "omitted": omitted, "down": down, "http": http}
    for name, fn in yahoo.items():
        fn.assert_not_called()
    assert all("yahoo" not in str(c.args[0]).lower() for c in http.call_args_list)


def render(macro):
    block = {"date": str(TODAY), "as_of": PULLED.isoformat(), "event_gate": {}, "index_recap": {},
             "macro_pulse": macro, "gex": {s: {"error": "synthetic"} for s in G.GEX_SYMBOLS},
             "finnhub": {}}
    return G.render_md(block)


def test_tolerance_is_a_named_five_minute_constant():
    assert G.CNBC_LIVE_TOLERANCE == dt.timedelta(minutes=5)


@pytest.mark.parametrize("age,live", [
    (dt.timedelta(0), True),
    (dt.timedelta(minutes=4, seconds=59), True),
    (dt.timedelta(minutes=5), True),
    (dt.timedelta(minutes=5, seconds=1), False),
    (dt.timedelta(minutes=15), False),
    (-dt.timedelta(minutes=6), False),
])
def test_cnbc_freshness_boundary(age, live):
    stamp = (PULLED - age).strftime("%Y-%m-%dT%H:%M:%S.000%z")
    assert G._cnbc_is_live(stamp, PULLED.isoformat()) is live


@pytest.mark.parametrize("stamp", [None, "", "not a time", "2026-12-04T08:35:15"])
def test_undated_or_unreadable_cnbc_time_is_not_live(stamp):
    assert G._cnbc_is_live(stamp, PULLED.isoformat()) is False


def test_fresh_cnbc_yields_and_vix_are_accepted_as_live(feeds):
    macro = G.macro_pulse(TODAY)
    y = macro["yields"]
    assert y["source"].startswith("CNBC") and y["mode"] == "LIVE" and y["stale"] is False
    assert {t: v["last"] for t, v in y["tenors"].items()} == {
        "2Y": 4.806, "5Y": 4.868, "10Y": 5.032, "30Y": 5.391}
    assert all(v["stale"] is False for v in y["tenors"].values())
    assert macro["^VIX"]["stale"] is False and macro["^VIX"]["source"] == "CNBC"
    text = render(macro)
    assert "10Y: 5.032%  chg 0.1  [CNBC 2026-12-04T08:35:15.000-0500] live" in text
    assert "(^VIX): 19.43  chg 0.1  [2026-12-04T08:35:15.000-0500] (CNBC; relayed quote) live" in text
    assert "STALE" not in text.split("## Macro pulse", 1)[1].split("VOL CURVE", 1)[0]


def test_cnbc_quote_older_than_tolerance_is_marked_stale(feeds):
    feeds["stamps"].update({"US30Y": "2026-12-04T08:20:14.000-0500",
                            "VIX9D": "2026-12-03T16:15:00.000-0500"})
    macro = G.macro_pulse(TODAY)
    tenors = macro["yields"]["tenors"]
    assert tenors["30Y"]["stale"] is True and tenors["10Y"]["stale"] is False
    assert macro["yields"]["stale"] is True
    assert macro["^VIX9D"]["stale"] is True and macro["^VIX"]["stale"] is False
    text = render(macro)
    assert "30Y: 5.391%  chg 0.1  [CNBC 2026-12-04T08:20:14.000-0500] STALE / not current" in text
    assert "(^VIX9D): 17.99" in text and "STALE / not current" in text
    # Stale is a label, not a withholding rule: the value is still shown and not quarantined.
    assert not [i for i in V.data_issues({"macro_pulse": macro}) if i.metric in ("30Y", "^VIX9D")]


def test_value_that_disagreed_with_yahoo_is_published_when_cnbc_is_fresh(feeds):
    # 2026-12-04: CNBC 10Y 5.032 / 5Y 4.868 / VIX 19.43 vs Yahoo 5.078 / 4.927 / 19.94
    # (Yahoo stamped 08:20, CNBC 08:35). All three were blanked; now they are published.
    macro = G.macro_pulse(TODAY)
    payload = {"macro_pulse": macro, "source_crosscheck": {
        "yields": {"rows": {"10Y": {"primary": 5.032, "fallback": 5.078, "match": False}}},
        "vol": {"rows": {"^VIX": {"primary": 19.43, "fallback": 19.94, "match": False}}}}}
    issues = V.data_issues(payload)
    assert not [i for i in issues if i.metric in ("10Y", "5Y", "^VIX")]
    assert not any("Yahoo" in i.reason for i in issues)
    text = render(macro)
    assert "10Y: 5.032%" in text and "5Y: 4.868%" in text and "(^VIX): 19.43" in text
    assert "disagreement" not in text and "Yahoo" not in text and "cross-check" not in text.lower()


def test_cnbc_unavailable_reports_unavailable_and_never_calls_yahoo(feeds):
    feeds["down"].update({"US10Y", "VIX"})
    macro = G.macro_pulse(TODAY)
    text = render(macro)
    assert macro["yields"]["error"]
    assert "Treasury yields: UNAVAILABLE" in text and "CNBC yields unavailable: HTTP 503" in text
    assert macro["^VIX"]["error"].startswith(
        "^VIX unavailable: CNBC volatility (CNBC volatility unavailable: HTTP 503)")
    assert "- ^VIX: UNAVAILABLE — ^VIX unavailable: CNBC volatility (" in text
    assert "Yahoo" not in str(macro) and "yfinance" not in str(macro)
    assert "^VIX" in {i.metric for i in V.data_issues({"macro_pulse": macro})}


def test_cnbc_missing_one_tenor_reports_that_tenor_unavailable(feeds):
    feeds["omitted"].add("US10Y")
    macro = G.macro_pulse(TODAY)
    assert "10Y" not in macro["yields"]["tenors"]
    text = render(macro)
    line = next(l for l in text.splitlines() if l.startswith("- 10Y:"))
    assert "UNAVAILABLE — 10Y unavailable: CNBC 10Y (no quote returned)" in line
    assert "DO NOT PUBLISH" in line
    assert "5Y: 4.868%" in text
