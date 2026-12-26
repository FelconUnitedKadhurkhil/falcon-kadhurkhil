from flask import Flask, jsonify, render_template_string
from datetime import datetime
from zoneinfo import ZoneInfo
import urllib.request
import json
import re
import traceback

import MRC_AI_ANALYZER as analyzer

app = Flask(__name__)

BASE_URL = "https://data-api.binance.vision/api/v3"
SYMBOL = "BTCUSDT"

TIMEFRAMES = {
    "M5": "5m",
    "M15": "15m",
    "H1": "1h"
}


def get_json(url):
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0"}
    )
    with urllib.request.urlopen(req, timeout=15) as response:
        return json.loads(response.read().decode())


def get_market_data(interval):
    url = (
        f"{BASE_URL}/klines"
        f"?symbol={SYMBOL}"
        f"&interval={interval}"
        f"&limit=60"
    )
    candles = get_json(url)

    # The final candle is still forming, so use only completed candles.
    return [
        {
            "time": int(c[0]),
            "open": float(c[1]),
            "high": float(c[2]),
            "low": float(c[3]),
            "close": float(c[4]),
            "volume": float(c[5])
        }
        for c in candles[:-1]
    ]


def get_current_price():
    data = get_json(
        f"{BASE_URL}/ticker/price?symbol={SYMBOL}"
    )
    return float(data["price"])


def extract_trend(report, timeframe):
    # Keep the original analyzer report format; support several common labels.
    section_pattern = (
        rf"TIMEFRAME:\s*{re.escape(timeframe)}\b"
        rf"(.*?)(?=^TIMEFRAME:\s*(?:M5|M15|H1)\b|"
        rf"^MULTI-TIMEFRAME|\\Z)"
    )
    section = re.search(
        section_pattern, report,
        re.IGNORECASE | re.MULTILINE | re.DOTALL
    )
    text = section.group(1) if section else report

    patterns = [
        r"FINAL\s+TREND\s*:\s*(BULLISH|BEARISH|NEUTRAL)",
        r"CURRENT\s+TREND\s*:\s*(BULLISH|BEARISH|NEUTRAL)",
        r"TREND\s*:\s*(BULLISH|BEARISH|NEUTRAL)"
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(1).upper()
    return "UNKNOWN"


def split_reports(report):
    result = {}
    matches = list(re.finditer(
        r"^TIMEFRAME:\s*(M5|M15|H1)\s*$",
        report,
        re.MULTILINE | re.IGNORECASE
    ))

    for i, match in enumerate(matches):
        name = match.group(1).upper()
        start = match.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(report)
        result[name] = report[start:end].strip()

    summary_match = re.search(
        r"^MULTI-TIMEFRAME DASHBOARD.*",
        report,
        re.MULTILINE | re.IGNORECASE
    )
    result["MULTI"] = (
        report[summary_match.start():].strip()
        if summary_match else "Multi-Timeframe report is not available."
    )
    return result


HTML = r"""
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Falcon Of United Kadhurkhil</title>
<style>
:root {
  --bg:#020916; --panel:#07172b; --blue:#078cff; --gold:#f0b90b;
  --green:#00df83; --red:#ff454f; --muted:#a9bad0;
}
* { box-sizing:border-box; }
body {
  margin:0; padding:12px; color:#f5f8ff; background:
  radial-gradient(ellipse at 50% 0%, #10264a 0%, #030b19 48%, #010611 100%);
  font-family:Arial,Helvetica,sans-serif;
}
.header {
  min-height:86px; display:flex; align-items:center; justify-content:center;
  gap:16px; text-align:center; padding:12px;
  border:2px solid #078cff; border-radius:17px;
  background:linear-gradient(110deg,#0b1c35,#020916 55%,#0a1a32);
  box-shadow:0 0 14px #078cff, inset 0 0 16px #087de044;
}
.falcon { font-size:clamp(30px,6vw,54px); filter:drop-shadow(0 0 7px #f0b90b); }
.brand { color:var(--gold); font-weight:900; font-size:clamp(16px,3.4vw,30px); letter-spacing:.5px; }
.tagline { margin-top:5px; color:#c1d1e5; font-size:11px; letter-spacing:3px; }
.binance { color:var(--gold); font-weight:bold; white-space:nowrap; font-size:clamp(11px,2vw,18px); }
.livebar {
  max-width:840px; margin:12px auto 17px; padding:10px 16px;
  display:flex; align-items:center; justify-content:space-around; gap:12px;
  border:2px solid var(--gold); border-radius:22px;
  background:linear-gradient(100deg,#101c2e,#020916,#101c2e);
  box-shadow:0 0 14px #f0b90b66;
}
.coin { font-size:27px; background:#f7931a; border-radius:50%; width:44px; height:44px;
  display:grid; place-items:center; color:white; font-weight:bold; }
.live-label { font-size:11px; color:#a9c6df; font-weight:bold; }
.live-price { font-size:clamp(20px,4vw,34px); font-weight:900; color:var(--green); white-space:nowrap; }
.live-price.down { color:var(--red); }
.live-price.flat { color:white; }
.live-change { font-size:12px; font-weight:bold; }
.live-pill { color:#fff; background:#008b4b; border:1px solid #00f08b; border-radius:30px;
  padding:9px 14px; font-weight:bold; box-shadow:0 0 10px #00df83; white-space:nowrap; }
.dashboard { display:grid; grid-template-columns:minmax(0,1fr) minmax(0,1fr); gap:15px; }
.card {
  min-width:0; padding:11px; border:2px solid var(--blue); border-radius:14px;
  background:linear-gradient(145deg,#10233d,#041020 75%);
  box-shadow:0 0 11px #078cff77, inset 0 0 14px #078cff17;
}
.card.bearish { border-color:var(--red); box-shadow:0 0 12px #ff454f66; }
.card.multi { border-color:#a34dff; box-shadow:0 0 12px #a34dff66; }
.card-head { display:flex; justify-content:space-between; align-items:center; gap:6px; margin-bottom:9px; }
.tf { font-size:clamp(18px,2.7vw,26px); font-weight:900; }
.trend { padding:6px 10px; border-radius:30px; font-size:11px; font-weight:900;
  background:#4b5a70; color:#fff; text-align:center; }
.trend.bullish { background:#087d48; box-shadow:0 0 8px #00df83; }
.trend.bearish { background:#a91e2b; box-shadow:0 0 8px #ff454f; }
.trend.mixed { background:#6126a5; }
.chart { width:100%; height:145px; display:block; background:#041020; border-radius:6px; }
.price-area { display:grid; grid-template-columns:1fr 1fr; gap:6px; margin-top:10px; }
.price-label { font-size:11px; color:var(--muted); }
.price-value { margin-top:4px; font-size:clamp(11px,1.8vw,15px); font-weight:900; overflow-wrap:anywhere; }
.closing { color:#ffd34d; }
.details {
  width:100%; margin-top:11px; padding:10px 5px; border:1px solid #149cff;
  border-radius:8px; color:#fff; background:linear-gradient(#0868c5,#06458d);
  font-weight:900; cursor:pointer; box-shadow:0 0 8px #078cff66;
}
.details:active { transform:scale(.98); }
.center-button { display:flex; justify-content:center; align-items:center; padding:13px 0 15px; }
.diamond {
  width:132px; height:132px; transform:rotate(45deg); border:3px solid #ffd21c;
  background:linear-gradient(145deg,#241b00,#030916); color:var(--gold);
  box-shadow:0 0 18px #f0b90b, inset 0 0 17px #f0b90b66;
  cursor:pointer; display:grid; place-items:center; border-radius:5px;
}
.diamond-inner { transform:rotate(-45deg); text-align:center; }
.diamond-icon { font-size:31px; line-height:1.1; }
.diamond-text { font-size:15px; line-height:1.25; font-weight:900; }
.diamond:disabled { opacity:.55; cursor:wait; }
.status-bar {
  margin-top:16px; padding:11px 7px; border:2px solid var(--gold); border-radius:13px;
  background:#09172a; display:grid; grid-template-columns:repeat(5,1fr); gap:7px;
  box-shadow:0 0 10px #f0b90b55;
}
.status-item { text-align:center; min-width:0; border-right:1px solid #69551b; }
.status-item:last-child { border:0; }
.status-label { font-size:10px; color:var(--muted); }
.status-value { font-size:12px; font-weight:900; margin-top:5px; overflow-wrap:anywhere; }
.footer { margin:18px 0 8px; text-align:center; color:var(--gold); font-weight:900; letter-spacing:2px; font-size:12px; }
#status { text-align:center; margin:10px 0; color:#c1d1e5; font-size:12px; }

/* Full-screen blurred background + centered details modal */
.modal-overlay {
  display:none; position:fixed; inset:0; z-index:1000; padding:18px;
  align-items:center; justify-content:center; background:rgba(0,5,15,.62);
  backdrop-filter:blur(9px); -webkit-backdrop-filter:blur(9px);
}
.modal-overlay.open { display:flex; }
.modal {
  width:min(900px,100%); max-height:90vh; overflow:hidden; position:relative;
  border:3px solid #078cff; border-radius:22px;
  background:linear-gradient(145deg,#071a31,#020916 75%);
  box-shadow:0 0 25px #078cff, inset 0 0 20px #078cff22;
  animation:modalIn .22s ease-out;
}
@keyframes modalIn { from { opacity:0; transform:translateY(14px) scale(.97); } to { opacity:1; transform:none; } }
.modal-head { display:flex; align-items:center; justify-content:space-between; gap:10px;
  padding:13px 17px; border-bottom:1px solid #17649c; }
.modal-title { display:flex; align-items:center; gap:10px; font-size:clamp(18px,3vw,27px); font-weight:900; }
.modal-title strong { color:#ffd21c; }
.close-x { width:40px; height:40px; border:0; border-radius:50%; background:#d92235;
  color:white; font-size:25px; font-weight:bold; cursor:pointer; }
.modal-body { padding:13px; overflow:auto; max-height:calc(90vh - 75px); }
.modal-trend { text-align:center; padding:12px; margin-bottom:12px; border:2px solid var(--green);
  border-radius:13px; background:#04251f; font-size:20px; font-weight:900; }
.modal-trend.bearish { border-color:var(--red); background:#2a0c18; }
.modal-grid { display:grid; grid-template-columns:1.1fr .9fr; gap:12px; }
.modal-chart-wrap { border:1px solid #087de0; border-radius:10px; padding:7px; background:#030d1b; }
.modal-chart { height:210px; }
.metrics { border:1px solid #087de0; border-radius:10px; padding:8px 12px; background:#061326; }
.metric { display:flex; justify-content:space-between; gap:8px; padding:10px 0; border-bottom:1px solid #203b59; font-size:13px; }
.metric:last-child { border:0; }
.metric span { color:#c4d4e7; }
.metric b { text-align:right; overflow-wrap:anywhere; }
.report-box { margin-top:12px; border:1px solid #078cff; border-radius:11px; overflow:hidden; background:#030d1b; }
.report-title { padding:10px 13px; color:#6fc4ff; font-weight:900; border-bottom:1px solid #17466f; }
.report-text { padding:12px; margin:0; max-height:220px; overflow:auto; white-space:pre-wrap;
  overflow-wrap:anywhere; font:12px/1.55 Arial,sans-serif; color:#e0eafa; }
.close-bottom { display:block; width:min(230px,80%); margin:12px auto 2px; padding:11px;
  border:1px solid #00ed80; border-radius:30px; background:linear-gradient(#0abf5d,#087b3e);
  color:white; font-weight:900; font-size:15px; cursor:pointer; }
@media(max-width:560px) {
  body { padding:7px; }
  .header { gap:6px; padding:10px 5px; min-height:70px; }
  .falcon { font-size:27px; }
  .tagline { font-size:8px; letter-spacing:1.5px; }
  .binance { font-size:10px; }
  .livebar { gap:7px; padding:8px; margin:10px auto 13px; }
  .coin { width:34px; height:34px; font-size:20px; }
  .live-pill { font-size:10px; padding:7px 9px; }
  .dashboard { gap:8px; }
  .card { padding:7px; }
  .chart { height:112px; }
  .trend { font-size:9px; padding:5px 7px; }
  .price-label { font-size:9px; }
  .details { font-size:11px; padding:9px 3px; }
  .diamond { width:105px; height:105px; }
  .diamond-icon { font-size:25px; }
  .diamond-text { font-size:12px; }
  .status-bar { grid-template-columns:repeat(2,1fr); }
  .status-item { padding:5px 2px; border-right:0; border-bottom:1px solid #69551b; }
  .status-item:last-child { grid-column:span 2; }
  .modal-overlay { padding:8px; }
  .modal { max-height:94vh; border-radius:15px; }
  .modal-body { max-height:calc(94vh - 68px); padding:9px; }
  .modal-grid { grid-template-columns:1fr; }
  .modal-chart { height:170px; }
}
</style>
</head>
<body>

<header class="header">
  <div class="falcon">🦅</div>
  <div>
    <div class="brand">FALCON OF UNITED KADHURKHIL</div>
    <div class="tagline">SMART • ACCURATE • REAL-TIME</div>
  </div>
  <div class="binance">◆ BINANCE</div>
</header>

<section class="livebar">
  <div class="coin">₿</div>
  <div>
    <div style="font-weight:900">BTC / USDT</div>
    <div class="live-label">LIVE PRICE</div>
  </div>
  <div style="width:2px;height:42px;background:#d9a900"></div>
  <div>
    <div id="livePrice" class="live-price flat">--</div>
    <div id="liveChange" class="live-change">Waiting for live data</div>
  </div>
  <div class="live-pill">● LIVE</div>
</section>

<div class="dashboard">
  <section class="card" id="card-M5">
    <div class="card-head"><span class="tf">M5</span><span class="trend" id="trend-M5">WAITING</span></div>
    <canvas class="chart" id="chart-M5"></canvas>
    <div class="price-area">
      <div><div class="price-label">Opening Price</div><div class="price-value" id="open-M5">--</div></div>
      <div><div class="price-label">Closing Price</div><div class="price-value closing" id="close-M5">--</div></div>
    </div>
    <button class="details" onclick="openDetails('M5')">M5 DETAILS</button>
  </section>

  <section class="card" id="card-M15">
    <div class="card-head"><span class="tf">M15</span><span class="trend" id="trend-M15">WAITING</span></div>
    <canvas class="chart" id="chart-M15"></canvas>
    <div class="price-area">
      <div><div class="price-label">Opening Price</div><div class="price-value" id="open-M15">--</div></div>
      <div><div class="price-label">Closing Price</div><div class="price-value closing" id="close-M15">--</div></div>
    </div>
    <button class="details" onclick="openDetails('M15')">M15 DETAILS</button>
  </section>
</div>

<div class="center-button">
  <button class="diamond" id="runBtn" onclick="runAnalysis()">
    <div class="diamond-inner"><div class="diamond-icon">◆</div><div class="diamond-text">RUN<br>ANALYSIS</div></div>
  </button>
</div>

<div class="dashboard">
  <section class="card" id="card-H1">
    <div class="card-head"><span class="tf">H1</span><span class="trend" id="trend-H1">WAITING</span></div>
    <canvas class="chart" id="chart-H1"></canvas>
    <div class="price-area">
      <div><div class="price-label">Opening Price</div><div class="price-value" id="open-H1">--</div></div>
      <div><div class="price-label">Closing Price</div><div class="price-value closing" id="close-H1">--</div></div>
    </div>
    <button class="details" onclick="openDetails('H1')">H1 DETAILS</button>
  </section>

  <section class="card multi" id="card-MULTI">
    <div class="card-head"><span class="tf">MULTI-TF</span><span class="trend" id="trend-MULTI">WAITING</span></div>
    <canvas class="chart" id="chart-MULTI"></canvas>
    <div class="price-area">
      <div><div class="price-label">Opening Price</div><div class="price-value" id="open-MULTI">--</div></div>
      <div><div class="price-label">Closing Price</div><div class="price-value closing" id="close-MULTI">--</div></div>
    </div>
    <button class="details" onclick="openDetails('MULTI')">SUMMARY DETAILS</button>
  </section>
</div>

<div id="status">Waiting for analysis...</div>

<div class="status-bar">
  <div class="status-item"><div class="status-label">UAE TIME</div><div class="status-value" id="uaeTime">--</div></div>
  <div class="status-item"><div class="status-label">BD TIME</div><div class="status-value" id="bdTime">--</div></div>
  <div class="status-item"><div class="status-label">MARKET</div><div class="status-value">BTC / USDT</div></div>
  <div class="status-item"><div class="status-label">SOURCE</div><div class="status-value">BINANCE API</div></div>
  <div class="status-item"><div class="status-label">DATA QUALITY</div><div class="status-value" id="quality">--</div></div>
</div>
<div class="footer">FALCON OF UNITED KADHURKHIL</div>

<!-- One shared modal is populated with the selected timeframe report. -->
<div class="modal-overlay" id="modalOverlay" onclick="overlayClick(event)">
  <section class="modal" role="dialog" aria-modal="true" aria-labelledby="modalTitle">
    <div class="modal-head">
      <div class="modal-title"><span>🦅</span><span id="modalTitle">M5 <strong>DETAILS</strong></span></div>
      <button class="close-x" onclick="closeDetails()" aria-label="Close">×</button>
    </div>
    <div class="modal-body">
      <div class="modal-trend" id="modalTrend">TIMEFRAME TREND</div>
      <div class="modal-grid">
        <div class="modal-chart-wrap"><canvas class="chart modal-chart" id="modalChart"></canvas></div>
        <div class="metrics">
          <div class="metric"><span>Timeframe</span><b id="modalTf">--</b></div>
          <div class="metric"><span>Current Trend</span><b id="modalTrendValue">--</b></div>
          <div class="metric"><span>Opening Price</span><b id="modalOpen">--</b></div>
          <div class="metric"><span>Closing Price</span><b id="modalClose">--</b></div>
          <div class="metric"><span>Live Price</span><b id="modalLive">--</b></div>
        </div>
      </div>
      <div class="report-box">
        <div class="report-title">▤ FULL ANALYSIS REPORT</div>
        <pre class="report-text" id="modalReport">Run analysis to load the full report.</pre>
      </div>
      <button class="close-bottom" onclick="closeDetails()">✓ CLOSE</button>
    </div>
  </section>
</div>

<script>
let latestData = null;
let previousLivePrice = null;
let livePollBusy = false;

function formatPrice(value) {
  const n = Number(value);
  if (!Number.isFinite(n)) return "--";
  return "$" + n.toLocaleString("en-US", {minimumFractionDigits:2, maximumFractionDigits:2});
}

function updateClocks() {
  const now = new Date();
  document.getElementById("uaeTime").textContent =
    new Intl.DateTimeFormat("en-GB", {timeZone:"Asia/Dubai", hour:"2-digit", minute:"2-digit", second:"2-digit"}).format(now) + " (UTC+4)";
  document.getElementById("bdTime").textContent =
    new Intl.DateTimeFormat("en-GB", {timeZone:"Asia/Dhaka", hour:"2-digit", minute:"2-digit", second:"2-digit"}).format(now) + " (UTC+6)";
}
updateClocks();
setInterval(updateClocks, 1000);

function setLivePrice(price) {
  const el = document.getElementById("livePrice");
  const changeEl = document.getElementById("liveChange");
  const value = Number(price);
  if (!Number.isFinite(value)) return;

  let direction = "flat";
  let arrow = "—";
  let changeText = "No change";

  if (previousLivePrice !== null) {
    if (value > previousLivePrice) {
      direction = "up"; arrow = "▲";
      changeText = "+" + formatPrice(value - previousLivePrice);
    } else if (value < previousLivePrice) {
      direction = "down"; arrow = "▼";
      changeText = "-" + formatPrice(previousLivePrice - value);
    }
  }
  el.textContent = formatPrice(value) + " " + arrow;
  el.className = "live-price " + (direction === "up" ? "" : direction);
  if (direction === "up") el.style.color = "var(--green)";
  else if (direction === "down") el.style.color = "var(--red)";
  else el.style.color = "white";
  changeEl.textContent = changeText;
  changeEl.style.color = direction === "up" ? "var(--green)" : direction === "down" ? "var(--red)" : "#c4d4e7";
  previousLivePrice = value;
}

async function refreshLivePrice() {
  if (livePollBusy) return;
  livePollBusy = true;
  try {
    const response = await fetch("/api/live-price", {cache:"no-store"});
    const data = await response.json();
    if (response.ok && data.price !== undefined) {
      setLivePrice(data.price);
      if (latestData) {
        latestData.current_price = data.price;
        document.getElementById("modalLive").textContent = formatPrice(data.price);
      }
    }
  } catch (e) {
    document.getElementById("liveChange").textContent = "Live feed reconnecting...";
  } finally {
    livePollBusy = false;
  }
}
refreshLivePrice();
setInterval(refreshLivePrice, 2500);

function drawChart(canvasId, candles) {
  const canvas = document.getElementById(canvasId);
  if (!canvas || !candles || !candles.length) return;
  const rect = canvas.getBoundingClientRect();
  if (!rect.width || !rect.height) return;
  const dpr = window.devicePixelRatio || 1;
  canvas.width = Math.round(rect.width * dpr);
  canvas.height = Math.round(rect.height * dpr);
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  const width = rect.width, height = rect.height;
  ctx.clearRect(0, 0, width, height);

  const max = Math.max(...candles.map(c => c.high));
  const min = Math.min(...candles.map(c => c.low));
  const pad = (max - min) * 0.08 || 1;
  const hi = max + pad, lo = min - pad;
  const top = 8, bottom = height - 8, usable = bottom - top;

  ctx.strokeStyle = "#1b3553"; ctx.lineWidth = 0.7;
  for (let i=1; i<=4; i++) {
    const y = top + usable * i / 5;
    ctx.beginPath(); ctx.moveTo(0,y); ctx.lineTo(width,y); ctx.stroke();
  }
  const slot = width / candles.length;
  const candleWidth = Math.max(1.5, Math.min(7, slot * 0.58));
  const yPrice = p => bottom - ((p-lo)/(hi-lo))*usable;

  candles.forEach((c,i) => {
    const x = i*slot + slot/2;
    const color = c.close >= c.open ? "#00d68f" : "#ff454f";
    ctx.strokeStyle = color; ctx.fillStyle = color; ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(x,yPrice(c.high)); ctx.lineTo(x,yPrice(c.low)); ctx.stroke();
    const oy=yPrice(c.open), cy=yPrice(c.close);
    ctx.fillRect(x-candleWidth/2, Math.min(oy,cy), candleWidth, Math.max(2,Math.abs(cy-oy)));
  });
}

function setTrend(name, trend) {
  const badge = document.getElementById("trend-" + name);
  badge.textContent = trend || "UNKNOWN";
  badge.className = "trend " + String(trend || "UNKNOWN").toLowerCase();
  const card = document.getElementById("card-" + name);
  card.classList.toggle("bearish", trend === "BEARISH");
}


async function runAnalysis() {
  const button = document.getElementById("runBtn");
  const status = document.getElementById("status");

  button.disabled = true;
  status.textContent = "Analysis running...";

  try {
    const response = await fetch("/api/analyzer", {
      cache: "no-store"
    });

    const data = await response.json();

    if (!response.ok || data.status === "ERROR") {
      throw new Error(data.error || "Analysis failed");
    }

    latestData = data;

    if (data.current_price !== undefined) {
      setLivePrice(data.current_price);
    }

    ["M5", "M15", "H1"].forEach(name => {
      const item = data.timeframes?.[name];

      if (!item) return;

      document.getElementById("open-" + name).textContent =
        formatPrice(item.opening_price);

      document.getElementById("close-" + name).textContent =
        formatPrice(item.closing_price);

      setTrend(name, item.trend);
      drawChart("chart-" + name, item.candles);
    });

    const multi = data.timeframes?.MULTI;

    if (multi) {
      document.getElementById("open-MULTI").textContent =
        formatPrice(multi.opening_price);

      document.getElementById("close-MULTI").textContent =
        formatPrice(multi.closing_price);

      setTrend("MULTI", multi.trend);
      drawChart("chart-MULTI", multi.candles);
    }

    document.getElementById("quality").textContent =
      data.quality || "UNKNOWN";

    status.textContent = "Analysis completed successfully.";

  } catch (error) {
    status.textContent = "ERROR: " + error.message;
    console.error("Analysis Error:", error);

  } finally {
    button.disabled = false;
  }
}


function openDetails(name) {
  if (!latestData) {
    document.getElementById("status").textContent = "Please run analysis first.";
    return;
  }
  const item = latestData.timeframes[name];
  if (!item) return;
  const titleName = name === "MULTI" ? "MULTI-TF" : name;
  document.getElementById("modalTitle").innerHTML = titleName + " <strong>DETAILS</strong>";
  document.getElementById("modalTf").textContent = titleName;
  document.getElementById("modalTrendValue").textContent = item.trend;
  document.getElementById("modalOpen").textContent = formatPrice(item.opening_price);
  document.getElementById("modalClose").textContent = formatPrice(item.closing_price);
  document.getElementById("modalLive").textContent = formatPrice(latestData.current_price);
  document.getElementById("modalTrend").textContent = titleName + " TIMEFRAME — " + item.trend;
  document.getElementById("modalTrend").className = "modal-trend " + (item.trend === "BEARISH" ? "bearish" : "");
  document.getElementById("modalReport").textContent = latestData.reports[name] || "Report unavailable.";
  drawChart("modalChart", item.candles);
  document.getElementById("modalOverlay").classList.add("open");
  document.body.style.overflow = "hidden";
}
function closeDetails() {
  document.getElementById("modalOverlay").classList.remove("open");
  document.body.style.overflow = "";
}
function overlayClick(event) {
  if (event.target.id === "modalOverlay") closeDetails();
}
document.addEventListener("keydown", event => {
  if (event.key === "Escape") closeDetails();
});
window.addEventListener("resize", () => {
  if (!latestData) return;
  ["M5","M15","H1"].forEach(n => drawChart("chart-"+n, latestData.timeframes[n].candles));
  drawChart("chart-MULTI", latestData.timeframes.MULTI.candles);
  if (document.getElementById("modalOverlay").classList.contains("open")) {
    const title = document.getElementById("modalTf").textContent;
    const key = title === "MULTI-TF" ? "MULTI" : title;
    if (latestData.timeframes[key]) drawChart("modalChart", latestData.timeframes[key].candles);
  }
});
</script>
</body>
</html>
"""


@app.route("/")
def home():
    return render_template_string(HTML)


@app.route("/api/status")
def status():
    return jsonify({
        "project": "Falcon Of United Kadhurkhil",
        "status": "CONNECTED",
        "market": SYMBOL,
        "time": datetime.now(ZoneInfo("Asia/Dubai")).isoformat()
    })


@app.route("/api/live-price")
def live_price_api():
    try:
        return jsonify({
            "status": "CONNECTED",
            "symbol": SYMBOL,
            "price": get_current_price()
        })
    except Exception as error:
        return jsonify({"status": "ERROR", "error": str(error)}), 502


@app.route("/api/analyzer")
def analyzer_api():
    try:
        result = analyzer.run_for_web()
        if result.get("status") != "COMPLETED":
            return jsonify(result), 500

        report = result.get("report", "")
        current_price = get_current_price()
        reports = split_reports(report)
        timeframes = {}

        for name, interval in TIMEFRAMES.items():
            candles = get_market_data(interval)
            if not candles:
                raise Exception(f"No candle data for {name}")

            timeframes[name] = {
                "trend": extract_trend(report, name),
                "opening_price": candles[-1]["open"],
                "closing_price": candles[-1]["close"],
                "candles": candles
            }

        trends = [timeframes[name]["trend"] for name in TIMEFRAMES]
        if all(t == "BULLISH" for t in trends):
            multi_trend = "BULLISH"
        elif all(t == "BEARISH" for t in trends):
            multi_trend = "BEARISH"
        else:
            multi_trend = "MIXED"

        h1 = timeframes["H1"]
        timeframes["MULTI"] = {
            "trend": multi_trend,
            "opening_price": h1["opening_price"],
            "closing_price": h1["closing_price"],
            "candles": h1["candles"]
        }

        quality = "PASSED" if "DATA QUALITY: PASSED" in report.upper() else "CHECK REPORT"

        return jsonify({
            "status": "COMPLETED",
            "current_price": current_price,
            "timeframes": timeframes,
            "reports": reports,
            "quality": quality,
            "report": report
        })

    except Exception as error:
        return jsonify({
            "status": "ERROR",
            "error": str(error),
            "traceback": traceback.format_exc()
        }), 500


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
