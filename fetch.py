#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
体育日刊 · 数据抓取层
多源抓取：ESPN（传统体育/赛车/格斗/网球）+ Liquipedia（电竞）
输出：data/events.json, data/health.json
"""
import gzip
import html
import json
import os
import re
import socket
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
TZ_CN = timezone(timedelta(hours=8))

UA = "SportsDailyBot/1.0 (personal daily calendar; contact: local-user)"
LIQUI_UA = "SportsDailyBot/1.0 (https://github.com/local/sports-daily; contact@local)"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def http_get(url, headers=None, timeout=30, retries=2, sleep=1.5):
    hdr = {"User-Agent": UA, "Accept-Encoding": "gzip", "Accept": "*/*"}
    if headers:
        hdr.update(headers)
    last_err = None
    for i in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers=hdr)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
                if (r.headers.get("Content-Encoding") or "").lower() == "gzip":
                    try:
                        raw = gzip.decompress(raw)
                    except OSError:
                        pass
                return raw.decode("utf-8", "replace")
        except (urllib.error.HTTPError, urllib.error.URLError, socket.timeout, OSError) as e:
            last_err = e
            if i < retries:
                time.sleep(sleep * (i + 1))
    raise RuntimeError(str(last_err))


def strip_tags(s):
    s = re.sub(r"<script.*?</script>", " ", s, flags=re.S | re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


def parse_iso(s):
    s = s.replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(s)
    except ValueError:
        return None


# ---------------------------------------------------------------- ESPN
ESPN_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)


def fetch_espn(league, days):
    out = []
    payloads = []
    targets = [None] if league.get("no_dates") else days
    for day in targets:
        url = (
            "https://site.api.espn.com/apis/site/v2/sports/"
            f"{league['path']}/scoreboard?limit=500"
        )
        if day is not None:
            url += f"&dates={day:%Y%m%d}"
        try:
            payloads.append(json.loads(http_get(url, headers={"User-Agent": ESPN_UA}, timeout=25)))
        except Exception:
            if not payloads:
                raise
    for payload in payloads:
        out.extend(parse_espn_payload(payload, league))
    return out


def parse_espn_payload(payload, league):
    out = []
    for e in payload.get("events", []):
        comp = (e.get("competitions") or [{}])[0]
        status = (comp.get("status") or {}).get("type") or {}
        state = status.get("state", "pre")
        detail = status.get("shortDetail") or status.get("detail") or ""

        home = away = None
        for c in comp.get("competitors", []):
            side = c.get("homeAway")
            item = {
                "name": (c.get("team") or {}).get("displayName")
                or (c.get("team") or {}).get("name")
                or "",
                "short": (c.get("team") or {}).get("abbreviation", ""),
                "logo": (c.get("team") or {}).get("logo", ""),
                "score": c.get("score", ""),
            }
            if side == "home":
                home = item
            elif side == "away":
                away = item

        start = parse_iso(e.get("date", ""))
        if not start:
            continue
        if home and away:
            title = f"{away['name']} vs {home['name']}"
        else:
            title = e.get("name") or league["name"]

        broadcasts = []
        for b in comp.get("broadcasts") or []:
            for n in b.get("names") or []:
                if n not in broadcasts:
                    broadcasts.append(n)

        out.append({
            "start": int(start.timestamp()),
            "sport": league["sport"],
            "league": league["name"],
            "cat": league["cat"],
            "title": title,
            "home": home, "away": away,
            "detail": detail,
            "state": state,
            "venue": (comp.get("venue") or {}).get("fullName", ""),
            "broadcast": " / ".join(broadcasts[:3]),
            "source": "ESPN",
            "url": "",
        })
    return out


# ---------------------------------------------------------------- LoL Esports (官方)
def fetch_lol(cfg):
    key = cfg.get("api_key", "")
    url = "https://esports-api.lolesports.com/persisted/gw/getSchedule?hl=zh-CN"
    payload = json.loads(http_get(url, headers={"x-api-key": key}, timeout=25))
    events = (payload.get("data") or {}).get("schedule", {}).get("events", [])
    out = []
    for e in events:
        m = e.get("match") or {}
        teams = [t.get("name") for t in (m.get("teams") or []) if t.get("name")]
        if len(teams) < 2:
            continue
        dt = parse_iso(e.get("startTime", ""))
        if not dt:
            continue
        st = e.get("state", "unstarted")
        state = {"inProgress": "in", "completed": "post"}.get(st, "pre")
        stage = e.get("blockName") or ""
        out.append({
            "start": int(dt.timestamp()),
            "sport": "英雄联盟",
            "league": (e.get("league") or {}).get("name", "LoL") + (f" · {stage}" if stage else ""),
            "cat": "esport",
            "title": f"{teams[0]} vs {teams[1]}",
            "home": {"name": teams[1], "short": "", "logo": "", "score": ""},
            "away": {"name": teams[0], "short": "", "logo": "", "score": ""},
            "detail": stage,
            "state": state,
            "venue": "",
            "broadcast": "",
            "source": "LoL Esports 官方",
            "url": "https://lolesports.com",
        })
    return out


# ---------------------------------------------------------------- bo3.gg（电竞赛程聚合）
BO3_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
BO3_GAMES = {1: "CS2", 2: "无畏契约", 3: "英雄联盟", 4: "Dota 2",
             5: "Deadlock", 7: "彩虹六号", 8: "MLBB"}


def bo3_get(path):
    return json.loads(http_get("https://api.bo3.gg/api/v1/" + path,
                               headers={"User-Agent": BO3_UA}, timeout=25))


def fetch_bo3(w_start, w_end):
    raw = []
    for status in ("upcoming", "live"):
        offset, total = 0, 1
        while offset < total and offset < 300:
            d = bo3_get(f"matches?filter%5Bmatches.status%5D%5Beq%5D={status}"
                        f"&sort=start_date&limit=100&offset={offset}")
            batch = d.get("results") or []
            total = (d.get("total") or {}).get("count", 0)
            raw.extend(batch)
            if not batch:
                break
            offset += len(batch)

    def name_map(kind, ids):
        out = {}
        ids = [i for i in ids if i][:80]
        if not ids:
            return out
        q = ",".join(str(i) for i in ids)
        d = bo3_get(f"{kind}?filter%5B{kind}.id%5D%5Bin%5D={q}&per_page=100")
        for r in d.get("results") or []:
            out[r["id"]] = r.get("name") or ""
        return out

    teams = name_map("teams", {m.get("team1_id") for m in raw} | {m.get("team2_id") for m in raw})
    tours = name_map("tournaments", {m.get("tournament_id") for m in raw})

    out = []
    for m in raw:
        dt = parse_iso(str(m.get("start_date", "")).replace("+00:00", "+00:00"))
        if not dt:
            continue
        t1, t2 = teams.get(m.get("team1_id"), ""), teams.get(m.get("team2_id"), "")
        if not t1 or not t2:
            continue
        ts = int(dt.timestamp())
        if not (w_start - 6 * 3600 <= ts < w_end):
            continue
        game = BO3_GAMES.get(m.get("discipline_id"), "电竞")
        tour = tours.get(m.get("tournament_id")) or game
        out.append({
            "start": ts,
            "sport": game,
            "league": tour,
            "cat": "esport",
            "title": f"{t1} vs {t2}",
            "home": {"name": t2, "short": "", "logo": "", "score": m.get("team2_score") or ""},
            "away": {"name": t1, "short": "", "logo": "", "score": m.get("team1_score") or ""},
            "detail": f"Bo{m['bo_type']}" if m.get("bo_type") else "",
            "state": "in" if m.get("status") == "live" else "pre",
            "venue": "",
            "broadcast": "",
            "source": "bo3.gg",
            "url": "https://bo3.gg",
        })
    return out


# ---------------------------------------------------------------- PandaScore（可选，需 token）
def fetch_pandascore(token, days):
    if not token:
        return []
    out = []
    vids = [("csgo", "CS2"), ("dota2", "Dota 2"), ("valorant", "无畏契约")]
    for slug, name in vids:
        url = (f"https://api.pandascore.co/{slug}/matches/upcoming"
               f"?page=1&per_page=50&sort=begin_at")
        payload = json.loads(http_get(url, headers={"Authorization": f"Bearer {token}"}, timeout=25))
        for m in payload if isinstance(payload, list) else []:
            dt = parse_iso(m.get("begin_at") or "")
            if not dt:
                continue
            ops = [o.get("opponent", {}).get("name", "") for o in (m.get("opponents") or [])]
            if len(ops) < 2 or not all(ops):
                continue
            out.append({
                "start": int(dt.timestamp()),
                "sport": name,
                "league": (m.get("league") or {}).get("name", name),
                "cat": "esport",
                "title": f"{ops[0]} vs {ops[1]}",
                "home": {"name": ops[1], "short": "", "logo": "", "score": ""},
                "away": {"name": ops[0], "short": "", "logo": "", "score": ""},
                "detail": f"Bo{m.get('number_of_games', '')}" if m.get("number_of_games") else "",
                "state": "in" if m.get("status") == "running" else "pre",
                "venue": "",
                "broadcast": "",
                "source": "PandaScore",
                "url": "https://www.pandascore.co",
            })
    return out


# ---------------------------------------------------------------- CCTV 体育 EPG（电视直播日程）
CCTV_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
           "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
CCTV_CHANNELS = "cctv5,cctv5plus,cctv16"


def fetch_cctv_epg(days):
    out = []
    for day in days:
        url = ("https://api.cntv.cn/epg/getEpgInfoByChannelNew"
               f"?c={CCTV_CHANNELS}&serviceId=pcsports&d={day:%Y%m%d}&t=json")
        payload = json.loads(http_get(url, headers={
            "User-Agent": CCTV_UA,
            "Referer": "https://sports.cctv.com/epg/",
        }, timeout=25))
        data = payload.get("data") or {}
        channels = []
        for key, v in data.items():
            progs = []
            for p in (v.get("list") or []):
                title = (p.get("title") or "").strip()
                if not title:
                    continue
                st, et = p.get("startTime"), p.get("endTime")
                if not st or not et:
                    continue
                progs.append({"s": int(st), "e": int(et), "t": title})
            progs.sort(key=lambda x: x["s"])
            channels.append({
                "key": key,
                "name": v.get("channelName") or key.upper(),
                "live": v.get("isLive") or "",
                "live_ts": v.get("liveSt") or 0,
                "programs": progs,
            })
        channels.sort(key=lambda c: ("cctv5", "cctv5plus", "cctv16").index(c["key"])
                      if c["key"] in ("cctv5", "cctv5plus", "cctv16") else 9)
        out.append({"date": day.strftime("%Y-%m-%d"), "channels": channels})
    return out


# ---------------------------------------------------------------- raceweek.io（多系列赛车）
RACEWEEK_UA = ESPN_UA


def fetch_raceweek(series):
    def one(item):
        try:
            html = http_get(f"https://raceweek.io/{item['slug']}/",
                            headers={"User-Agent": RACEWEEK_UA}, timeout=25)
        except Exception:
            return item, []
        out = []
        for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
            try:
                data = json.loads(block)
            except Exception:
                continue
            items = data.get("@graph", [data]) if isinstance(data, dict) else data
            if not isinstance(items, list):
                continue
            for ev in items:
                if not isinstance(ev, dict) or ev.get("@type") != "SportsEvent":
                    continue
                try:
                    st = parse_iso(ev.get("startDate", ""))
                    et = parse_iso(ev.get("endDate", "")) or st
                except Exception:
                    continue
                if not st:
                    continue
                full = ev.get("name") or ""
                name = full.split(" \u2014 ", 1)[1] if " \u2014 " in full else full
                loc = (ev.get("location") or {}).get("name") or ""
                out.append({
                    "start": int(st.timestamp()),
                    "sport": "赛车",
                    "league": item["cn"],
                    "cat": "auto",
                    "title": name.strip() or item["cn"],
                    "home": None, "away": None,
                    "detail": "至 " + et.astimezone(TZ_CN).strftime("%m/%d") if et else "",
                    "state": "in" if st.timestamp() <= time.time() <= et.timestamp() else
                             ("post" if et.timestamp() < time.time() else "pre"),
                    "venue": loc,
                    "broadcast": "",
                    "source": "raceweek.io",
                    "url": f"https://raceweek.io/{item['slug']}/",
                    "_end": int(et.timestamp()),
                })
        return item, out

    results = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        for item, got in pool.map(one, series):
            results.extend(got)
    return results


# ---------------------------------------------------------------- F1 (Ergast)
def fetch_f1(now):
    out = []
    for year in {now.year, now.year + 1}:
        try:
            url = f"https://api.jolpi.ca/ergast/f1/{year}/races.json?limit=100"
            payload = json.loads(http_get(url, timeout=25))
            races = payload["MRData"]["RaceTable"]["Races"]
        except Exception:
            continue
        for r in races:
            t = r.get("time", "00:00:00Z").replace("Z", "")
            try:
                dt = datetime.fromisoformat(f"{r['date']}T{t}").replace(tzinfo=timezone.utc)
            except ValueError:
                continue
            out.append({
                "start": int(dt.timestamp()),
                "sport": "赛车",
                "league": "F1 世界锦标赛",
                "cat": "auto",
                "title": f"R{r['round']} {r['raceName']}",
                "home": None, "away": None,
                "detail": "正赛",
                "state": "post" if dt.timestamp() < time.time() - 10800 else ("in" if dt.timestamp() < time.time() else "pre"),
                "venue": r["Circuit"]["circuitName"],
                "broadcast": "",
                "source": "Ergast F1",
                "url": "",
            })
    return out


# ---------------------------------------------------------------- main
def main():
    cfg = json.load(open(os.path.join(BASE, "config.json"), encoding="utf-8"))
    now = datetime.now(TZ_CN)
    start_day = now.date()
    end_day = start_day + timedelta(days=int(cfg.get("days_ahead", 2)))

    events, health = [], []

    for lg in cfg["espn_leagues"]:
        try:
            days = [start_day + timedelta(days=i)
                    for i in range(-1, int(cfg.get("days_ahead", 2)) + 1)]
            got = fetch_espn(lg, days)
            events.extend(got)
            health.append({"source": f"ESPN · {lg['name']}", "ok": True, "count": len(got)})
            print(f"[ESPN] {lg['name']:<10} {len(got):>3} 场")
        except Exception as e:
            health.append({"source": f"ESPN · {lg['name']}", "ok": False, "count": 0, "error": str(e)[:120]})
            print(f"[ESPN] {lg['name']:<10} 失败 {e}")

    if cfg.get("f1", {}).get("enabled"):
        try:
            got = fetch_f1(now)
            events.extend(got)
            health.append({"source": "Ergast · F1", "ok": True, "count": len(got)})
            print(f"[F1]   {'赛历':<10} {len(got):>3} 场")
        except Exception as e:
            health.append({"source": "Ergast · F1", "ok": False, "count": 0, "error": str(e)[:120]})
            print(f"[F1]   失败 {e}")

    window_end = int((datetime.combine(end_day + timedelta(days=1), datetime.min.time(), TZ_CN)).timestamp())
    back_h = int(cfg.get("results_hours_back", 30))
    window_start = int(datetime.combine(start_day, datetime.min.time(), TZ_CN).timestamp()) - back_h * 3600

    if cfg.get("racing_series"):
        try:
            got = fetch_raceweek(cfg["racing_series"])
            got = [g for g in got if g["start"] < window_end and g.get("_end", 0) > window_start - 6 * 3600]
            events.extend(got)
            health.append({"source": "raceweek.io · 赛车", "ok": True, "count": len(got)})
            print(f"[RW]   {'赛车系列':<10} {len(got):>3} 场")
        except Exception as e:
            health.append({"source": "raceweek.io · 赛车", "ok": False, "count": 0, "error": str(e)[:120]})
            print(f"[RW]   失败 {e}")


    if cfg.get("bo3", {}).get("enabled"):
        try:
            got = fetch_bo3(window_start, window_end)
            events.extend(got)
            health.append({"source": "bo3.gg · 电竞", "ok": True, "count": len(got)})
            print(f"[B3]   {'电竞':<10} {len(got):>3} 场")
        except Exception as e:
            health.append({"source": "bo3.gg · 电竞", "ok": False, "count": 0, "error": str(e)[:120]})
            print(f"[B3]   失败 {e}")

    if cfg.get("lol_esports", {}).get("enabled"):
        try:
            got = fetch_lol(cfg["lol_esports"])
            events.extend(got)
            health.append({"source": "LoL Esports 官方", "ok": True, "count": len(got)})
            print(f"[LOL]  {'英雄联盟':<10} {len(got):>3} 场")
        except Exception as e:
            health.append({"source": "LoL Esports 官方", "ok": False, "count": 0, "error": str(e)[:120]})
            print(f"[LOL]  失败 {e}")

    token = cfg.get("pandascore_token") or os.environ.get("PANDASCORE_TOKEN", "")
    if token:
        try:
            got = fetch_pandascore(token, None)
            events.extend(got)
            health.append({"source": "PandaScore · CS2/Dota2/Valorant", "ok": True, "count": len(got)})
            print(f"[PS]   {'电竞三项':<10} {len(got):>3} 场")
        except Exception as e:
            health.append({"source": "PandaScore · CS2/Dota2/Valorant", "ok": False, "count": 0, "error": str(e)[:120]})
            print(f"[PS]   失败 {e}")

    events = [e for e in events if window_start <= e["start"] < window_end]
    events = [e for e in events if not (e["title"].upper().count("TBD") >= 2)]

    seen, uniq = set(), []
    for e in sorted(events, key=lambda x: x["start"]):
        key = (e["start"] // 1800, e["title"].lower())
        if key in seen:
            continue
        seen.add(key)
        uniq.append(e)

    try:
        epg_days = fetch_cctv_epg([start_day, start_day + timedelta(days=1)])
        with open(os.path.join(DATA, "epg.json"), "w", encoding="utf-8") as f:
            json.dump({"generated": int(time.time()), "days": epg_days}, f, ensure_ascii=False, indent=1)
        n_prog = sum(len(c["programs"]) for d in epg_days for c in d["channels"])
        health.append({"source": "央视体育 EPG", "ok": True, "count": n_prog})
        print(f"[EPG]  央视体育     {n_prog:>3} 条节目")
    except Exception as e:
        health.append({"source": "央视体育 EPG", "ok": False, "count": 0, "error": str(e)[:120]})
        print(f"[EPG]  失败 {e}")

    os.makedirs(DATA, exist_ok=True)
    with open(os.path.join(DATA, "events.json"), "w", encoding="utf-8") as f:
        json.dump({"generated": int(time.time()), "events": uniq}, f, ensure_ascii=False, indent=1)
    with open(os.path.join(DATA, "health.json"), "w", encoding="utf-8") as f:
        json.dump({"generated": int(time.time()), "health": health}, f, ensure_ascii=False, indent=1)

    ok = sum(1 for h in health if h["ok"])
    print(f"\n合计 {len(uniq)} 场 | 数据源 {ok}/{len(health)} 正常")


if __name__ == "__main__":
    main()
