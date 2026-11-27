"""weather provider — 当日天气 + 优先提醒（open-meteo，纯 stdlib）。

复刻旧 skills/info/weather/scripts/weather_engine.py。零宿主 import，
网络走 net.http_get（重试 3 次），失败返回 None / []（fail-soft）。
"""

from __future__ import annotations

import json

from .. import net, pool as pool_mod

# open-meteo weather_code → 中文描述（复刻旧脚本）
_CODE_DESC = {
    0: "晴", 1: "晴间多云", 2: "多云", 3: "阴", 45: "雾", 48: "雾",
    51: "毛毛雨", 53: "小雨", 55: "中雨", 61: "小雨", 63: "中雨", 65: "大雨",
    71: "小雪", 73: "中雪", 75: "大雪", 80: "阵雨", 81: "阵雨", 82: "暴雨",
    95: "雷阵雨", 96: "雷雨",
}


def _payload(url):
    try:
        txt = net.http_get(url, retries=3)
        if not txt:
            return None
        return json.loads(txt)
    except Exception:
        return None


def fetch(ctx) -> dict | None:
    """抓当日天气+UV，返回 {temp, code, wind, uv}；失败 None。"""
    cfg = pool_mod.load_config()
    w = (cfg or {}).get("sources", {}).get("weather", {})
    if not w.get("enabled", True):
        return None
    lat, lon = w.get("lat", 39.8585), w.get("lon", 116.287)
    url = (f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
           "&current=temperature_2m,weather_code,wind_speed_10m"
           "&daily=uv_index_max&timezone=Asia%2FShanghai&forecast_days=1")
    d = _payload(url)
    c = (d or {}).get("current") or {}
    temp = c.get("temperature_2m")
    if temp is None:
        return None
    uv_list = ((d or {}).get("daily") or {}).get("uv_index_max") or []
    uv = uv_list[0] if uv_list else 0
    return {"temp": temp, "code": c.get("weather_code", 0),
            "wind": c.get("wind_speed_10m", 0), "uv": uv}


def fetch_priority_weather(weather: dict) -> str | None:
    """检测需要优先提醒的天气 → 文案；无则 None（复刻旧逻辑）。"""
    if not weather:
        return None
    temp = weather.get("temp", 0)
    code = weather.get("code", 0)
    wind = weather.get("wind", 0)
    uv = weather.get("uv", 0)
    if code in (51, 53, 55, 61, 63, 65, 80, 81, 82, 95, 96, 99):
        if temp >= 20:
            return f"今儿有雨，出门带伞，{temp:.0f}°C 闷着呢。"
        return f"今儿有雨还凉（{temp:.0f}°C），多穿点，伞别忘。"
    if code in (71, 73, 75, 77, 85, 86):
        return f"今儿下雪（{temp:.0f}°C），路滑，慢点走，围巾围好。"
    if temp >= 35:
        return f"今儿{temp:.0f}°C，热浪，别硬扛，该歇就歇，多喝水。"
    if temp <= 0:
        return f"今儿{temp:.0f}°C，冻人，里三层外三层穿好了再出门。"
    if wind >= 50:
        return f"今儿风大（{wind:.0f}km/h），帽子戴稳，别被吹跑了。"
    if uv >= 6:
        return f"今儿紫外线强（{uv:.0f}），防晒霜涂上，晒黑了我可不答应。"
    return None


def pool_lines(ctx) -> list[str]:
    w = fetch(ctx)
    if not w:
        return []
    desc = _CODE_DESC.get(w["code"], "天气多变")
    lines = [f"天气|北京{w['temp']:.0f}°C，{desc}"]
    pri = fetch_priority_weather(w)
    if pri:
        lines.append(f"天气|{pri}")
    return lines
