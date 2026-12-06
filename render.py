#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""体育日刊 · 渲染层：data/*.json -> output/YYYY_MM_DD_Sports_Schedule.html"""
import html
import json
import os
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

import names as NAMES


def disp(n):
    n = (n or "").strip()
    return NAMES.ES_TEAM_CN.get(n) or NAMES.TEAM_CN.get(n) or n


BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
OUT = os.path.join(BASE, "output")
TZ = timezone(timedelta(hours=8))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

CAT_LABEL = {"ball": "球类", "auto": "赛车", "esport": "电竞",
             "fight": "格斗", "racket": "网球·高球", "other": "其他"}
CAT_ICON = {"ball": "◉", "auto": "◈", "esport": "▣",
            "fight": "◆", "racket": "◎", "other": "•"}
WEEK = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
BLOCKS = [(0, 6, "凌晨"), (6, 12, "上午"), (12, 18, "下午"), (18, 24, "晚间")]

# 二级项目：球类下细分（含网球/高尔夫），赛车下按系列细分
SUB_GROUPS = {
    "ball": ["足球", "篮球", "棒球", "冰球", "美式橄榄球", "高尔夫", "网球"],
    "auto": ["方程式", "拉力", "GT/耐力", "摩托", "房车"],
    "esport": ["CS2", "英雄联盟", "无畏契约", "Dota 2"],
    "fight": ["综合格斗"],
}


def sub_of(e):
    """返回事件的二级项目名，用于筛选。"""
    cat = e.get("cat")
    s = (e.get("sport") or "").strip()
    if cat == "auto":
        up = ((e.get("league") or "") + " " + s).upper()
        if any(k in up for k in ("WRC", "拉力")):
            return "拉力"
        if any(k in up for k in ("F1", "F2", "FORMULA", "INDYCAR", " FE")):
            return "方程式"
        if any(k in up for k in ("MOTOGP", "WSBK", "SBK")):
            return "摩托"
        if any(k in up for k in ("NASCAR", "TRUCK")):
            return "房车"
        return "GT/耐力"
    return s or "其他"


def esc(s):
    return html.escape(str(s or ""), quote=True)


def load(name, default):
    p = os.path.join(DATA, name)
    if not os.path.exists(p):
        return default
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def shorten_league(s):
    s = str(s or "").strip()
    if ":" in s:
        s = s.split(":")[0].strip()
    if len(s) > 19:
        s = s[:18].rstrip() + "…"
    return s


def ev_row(e, now):
    dt = datetime.fromtimestamp(e["start"], TZ)
    cat = e.get("cat", "other")
    league = esc(shorten_league(e.get("league", "")))
    title = e.get("title", "")

    title = title.replace("TBD", "待定")
    home, away = e.get("home"), e.get("away")
    if home and away and home.get("name") and away.get("name"):
        a, b = disp(away["name"]), disp(home["name"])
        mt = f'{esc(a)}<span class="vs">vs</span>{esc(b)}'
    elif " vs " in title:
        a, b = title.split(" vs ", 1)
        mt = f'{esc(disp(a))}<span class="vs">vs</span>{esc(disp(b))}'
    else:
        for k, v in NAMES.RACE_TERM_CN.items():
            title = title.replace(k, v)
        mt = esc(title)

    meta = [esc(e.get("sport", ""))]
    detail = str(e.get("detail") or "")
    if detail and detail not in ("Scheduled", "正赛") and "/" not in detail[:3]:
        meta.append(esc(detail.replace(" - ", " · ")))
    if e.get("venue"):
        meta.append(esc(e["venue"]))

    state = e.get("state", "pre")
    score_txt, badge, bcls = "", "未开始", ""
    if state in ("in", "post") and home and away and home.get("score") not in ("", None) and away.get("score") not in ("", None):
        score_txt = f'{esc(away["score"])} : {esc(home["score"])}'
    if state == "in":
        badge, bcls = "进行中", " live"
    elif state == "post":
        badge, bcls = ("完场" if score_txt else "已结束"), " done"
    elif dt.hour == 0 and dt.minute == 0:
        badge, bcls = "时间待定", " tbd"

    past = " past" if (state == "post" or (state == "pre" and e["start"] < now.timestamp() - 3600)) else ""
    tip = esc(e.get("broadcast") or "")

    sub = sub_of(e)
    return f'''      <div class="ev{past}" data-cat="{cat}" data-sub="{esc(sub)}"{f' title="转播：{tip}"' if tip else ''}>
        <div class="t">{dt:%H:%M}</div>
        <div class="pj">{esc(sub)}</div>
        <div class="mid">
          <div class="mt">{mt}</div>
          <div class="meta">{esc(league)}<span class="sep"></span>{'<span class="sep"></span>'.join(meta)}</div>
        </div>
        <div class="rt"><span class="score">{score_txt}</span><span class="badge{bcls}">{badge}</span></div>
      </div>'''


def build_subnav(events):
    """二级项目筛选：球类/赛车等大类下面细分。"""
    cnt = Counter((e.get("cat", "other"), sub_of(e)) for e in events)
    groups = []
    for cat, subs in SUB_GROUPS.items():
        chips = []
        for s in subs:
            n = cnt.get((cat, s), 0)
            if not n:
                continue
            chips.append(f'<button class="sb" data-cat="{cat}" data-sub="{esc(s)}">'
                         f'{esc(s)}<span class="c">{n}</span></button>')
        if not chips:
            continue
        groups.append(f'<div class="sbgroup" data-cat="{cat}">'
                      f'<span class="sbl">{CAT_LABEL[cat]}</span>{"".join(chips)}</div>')
    if not groups:
        return ""
    return ('  <div class="subnav">\n'
            '    <div class="sbhint">二级项目</div>\n'
            + "\n".join(groups) + '\n  </div>')


def build_zonenav(events, now, today):
    """时间分区导航：今天 / 明天 / 过时，点击定位并随滚动高亮。"""
    items = []
    for key, label, target in (("today", "今天", "today"),
                               ("tomorrow", "明天", "tomorrow"),
                               ("past", "过时", "past")):
        if key == "today":
            n = sum(1 for e in events
                    if datetime.fromtimestamp(e["start"], TZ).date() == today)
        elif key == "tomorrow":
            n = sum(1 for e in events
                    if datetime.fromtimestamp(e["start"], TZ).date() == today + timedelta(days=1))
        else:
            n = sum(1 for e in events
                    if e.get("state") == "post"
                    and datetime.fromtimestamp(e["start"], TZ).date() < today
                    and e["start"] >= now.timestamp() - 30 * 3600)
        items.append(f'<a class="zn{" on" if key == "today" else ""}" data-z="{key}" '
                     f'href="#{target}">{label}<span class="c">{n}</span></a>')
    return '  <div class="zonenav">' + "".join(items) + '</div>'


CAT_ORDER = ["ball", "auto", "esport", "fight", "racket", "other"]


def build_table(items, now, day_label=None):
    """一张独立大表：大类通栏色条 → 二级项目缩进 → 赛事行。"""
    by_cat = defaultdict(list)
    for e in items:
        by_cat[e.get("cat", "other")].append(e)

    parts = ['    <div class="grid">',
             '      <div class="thead"><span>时间</span><span>项目</span>'
             '<span>赛事 / 对阵</span><span>比分 · 状态</span></div>']
    for cat in CAT_ORDER:
        grp = by_cat.get(cat)
        if not grp:
            continue
        parts.append(f'      <div class="catrow" data-cat="{cat}">'
                     f'<span class="ic">{CAT_ICON.get(cat, "•")}</span>'
                     f'<b>{CAT_LABEL.get(cat, "其他")}</b>'
                     f'<span class="sub">{len(grp)} 场</span></div>')
        by_sub = defaultdict(list)
        for e in grp:
            by_sub[sub_of(e)].append(e)
        for sub in sorted(by_sub, key=lambda s: -len(by_sub[s])):
            rows = "\n".join(ev_row(e, now) for e in sorted(by_sub[sub], key=lambda x: x["start"]))
            parts.append(f'      <div class="subrow" data-cat="{cat}" data-sub="{esc(sub)}">'
                         f'{esc(sub)} <span class="c">{len(by_sub[sub])} 场</span></div>')
            parts.append(rows)
    parts.append('    </div>')
    return "\n".join(parts)


def build_sections(events, today, now):
    by_day = defaultdict(list)
    for e in events:
        by_day[datetime.fromtimestamp(e["start"], TZ).date()].append(e)

    out = []
    for offset, (label, zid, tag) in enumerate([
        ("今天", "today", "TODAY"), ("明天", "tomorrow", "TOMORROW"), ("后天", "", "")
    ]):
        day = today + timedelta(days=offset)
        items = sorted(by_day.get(day, []), key=lambda x: x["start"])
        if not items:
            continue
        zattr = f' id="{zid}" data-z="{zid}"' if zid else ""
        tag_html = f'<span class="tag">{tag}</span>' if tag else ""
        out.append(f'''  <section class="day"{zattr}>
    <div class="dayhead">
      <h2>{label}</h2>
      <div class="d">{day.month} 月 {day.day} 日 · {WEEK[day.weekday()]}</div>
      {tag_html}
      <div class="cnt">{len(items)} 场</div>
    </div>
{build_table(items, now)}
  </section>''')
    return "\n".join(out)


def build_results(events, now, today):
    rows_by_day = defaultdict(list)
    for e in events:
        if e.get("state") != "post":
            continue
        dt = datetime.fromtimestamp(e["start"], TZ)
        if dt.date() >= today or e["start"] < now.timestamp() - 30 * 3600:
            continue
        rows_by_day[dt.date()].append(e)
    if not rows_by_day:
        return ""

    total = sum(len(v) for v in rows_by_day.values())
    blocks = []
    for day in sorted(rows_by_day, reverse=True):
        items = sorted(rows_by_day[day], key=lambda x: x["start"], reverse=True)[:40]
        blocks.append(
            '    <div class="group">\n'
            '      <div class="grouph"><span class="gl">%d 月 %d 日 · %s</span>'
            '<span class="ln"></span><span class="gc">%d 场</span></div>\n%s\n    </div>'
            % (day.month, day.day, WEEK[day.weekday()], len(items),
               build_table(items, now)))

    return ('  <section class="day results" id="past" data-z="past">\n'
            '    <div class="dayhead">\n'
            '      <h2>战报 / 过时</h2>\n'
            '      <div class="d">RESULTS &middot; 最近 30 小时完赛</div>\n'
            '      <div class="cnt">%d 场</div>\n'
            '    </div>\n%s\n  </section>' % (total, "\n".join(blocks)))


def build_filters(events, today_cnt):
    cnt = Counter(e.get("cat", "other") for e in events)
    order = ["ball", "auto", "esport", "fight", "racket"]
    chips = [f'<button class="chip on" data-f="all">全部<span class="c">{len(events)}</span></button>']
    for k in order:
        if cnt.get(k):
            chips.append(f'<button class="chip" data-f="{k}">{CAT_LABEL[k]}<span class="c">{cnt[k]}</span></button>')
    return "".join(chips)


def build_tv(epg, today, now):
    days = (epg or {}).get("days") or []
    if not days:
        return ""
    labels = ["今天", "明天"]
    panels = []
    for i, day in enumerate(days[:2]):
        cols = []
        for ch in day.get("channels", []):
            rows = []
            live_hit = False
            for p in ch.get("programs", []):
                st, et = p["s"], p["e"]
                is_now = st <= now.timestamp() < et
                if is_now:
                    live_hit = True
                past = et <= now.timestamp()
                dt = datetime.fromtimestamp(st, TZ)
                cls = "tvrow"
                if is_now:
                    cls += " now"
                elif past:
                    cls += " past"
                tag = '<span class="tvlive">直播中</span>' if is_now else ""
                rows.append(
                    '<div class="%s"><span class="tvt2">%s</span>'
                    '<span class="tvti" title="%s">%s</span>%s</div>'
                    % (cls, dt.strftime("%H:%M"), esc(p["t"]), esc(p["t"]), tag))
            if not rows:
                continue
            head = esc(ch["name"]) + ('<span class="tvpill">直播中</span>' if live_hit else "")
            cols.append('<div class="tvcol"><div class="tvch"><b>%s</b></div>'
                        '<div class="tvlist">%s</div></div>' % (head, "".join(rows)))
        if not cols:
            continue
        hidden = " hide" if i else ""
        panels.append('<div class="tvday%s" data-d="%d"><div class="tvgrid">%s</div></div>'
                      % (hidden, i, "".join(cols)))

    if not panels:
        return ""
    tabs = "".join(
        '<button class="tvt%s" data-d="%d">%s</button>' % (" on" if i == 0 else "", i, labels[i])
        for i in range(len(panels)))
    head = ('  <section class="tv">\n'
            '    <div class="mhead">\n'
            '      <h2>电视直播</h2><span>CCTV-5 / 5+ / 16 &middot; 节目单</span>\n'
            '      <div class="tvtabs">' + tabs + '</div>\n'
            '    </div>\n'
            '    <div class="tvdays">\n')
    return head + "\n".join(panels) + "\n    </div>\n  </section>"


def build_major(cfg, today):
    cards = []
    for m in cfg.get("major_events", []):
        try:
            s = datetime.strptime(m["start"], "%Y-%m-%d").date()
            e = datetime.strptime(m["end"], "%Y-%m-%d").date()
        except (KeyError, ValueError):
            continue
        if e < today:
            continue
        if s <= today <= e:
            big, unit = "LIVE", "进行中"
        else:
            big, unit = str((s - today).days), "天后开幕"
        cards.append(f'''      <div class="mcard">
        <div class="cd">{big}<u>{unit}</u></div>
        <div class="nm">{esc(m['name'])}</div>
        <div class="dt">{s.month}.{s.day} – {e.month}.{e.day} · {esc(m.get('place',''))}</div>
      </div>''')
    if not cards:
        return ""
    return f'''  <section class="major">
    <div class="mhead"><h2>大赛倒计时</h2><span>MAJOR EVENTS</span></div>
    <div class="mgrid">
{chr(10).join(cards)}
    </div>
  </section>'''


def build_sources(health):
    out = []
    for h in health:
        cls = "" if h.get("ok") else " bad"
        mark = f'{h.get("count", 0)}' if h.get("ok") else "失败"
        out.append(f'<span class="sg{cls}"><i></i><b>{esc(h["source"])}</b>{mark}</span>')
    return "".join(out)


def trim_esports(events, cap=16):
    """电竞场次过多：按赛事重要度保留每日重点场次，避免页面被低级别比赛淹没。"""
    TIER1 = ("LCK", "LPL", "LEC", "LCS", "VCT", "ESL", "BLAST", "IEM", "PGL",
             "DREAMLEAGUE", "EWC", "WORLDS", "MSI", "MAJOR", "WORLD CUP",
             "RADIANT", "LTA", "LCP")
    keep, drop = [], 0
    by_day = defaultdict(list)
    for e in events:
        if e.get("cat") == "esport":
            by_day[datetime.fromtimestamp(e["start"], TZ).date()].append(e)
        else:
            keep.append(e)
    for day, items in by_day.items():
        def score(e):
            lg = e.get("league", "").upper()
            s = 3 if any(k in lg for k in TIER1) else 0
            if "BO5" in (e.get("detail") or "").upper() or "PLAYOFF" in (e.get("detail") or "").upper():
                s += 1
            return s
        ordered = sorted(items, key=lambda e: (-score(e), e["start"]))
        keep.extend(ordered[:cap])
        drop += max(0, len(items) - cap)
    return keep, drop


def main():
    cfg = json.load(open(os.path.join(BASE, "config.json"), encoding="utf-8"))
    payload = load("events.json", {"events": []})
    health = load("health.json", {"health": []}).get("health", [])
    events = [e for e in payload.get("events", []) if e.get("title", "").upper().count("TBD") < 2]
    events, dropped = trim_esports(events)
    events.sort(key=lambda e: e["start"])
    now = datetime.now(TZ)
    today = now.date()

    day_cnt = Counter(datetime.fromtimestamp(e["start"], TZ).date() for e in events)
    today_n = day_cnt.get(today, 0)
    tmrw_n = day_cnt.get(today + timedelta(days=1), 0)

    cats = {e.get("cat") for e in events}
    esp_n = sum(1 for e in events if e.get("cat") == "esport" and
                datetime.fromtimestamp(e["start"], TZ).date() == today)

    highlights = []
    for e in sorted(events, key=lambda x: x["start"]):
        dt = datetime.fromtimestamp(e["start"], TZ)
        if dt.date() == today and e.get("cat") == "auto":
            highlights.append(f'{e["league"]} {e["title"]} {dt:%H:%M}')
    leagues_today = Counter(e["league"] for e in events
                            if datetime.fromtimestamp(e["start"], TZ).date() == today
                            and e.get("cat") == "ball")
    top = [f"{k}（{v} 场）" for k, v in leagues_today.most_common(3)]
    note = ""
    if highlights:
        note += "今日焦点：" + "；".join(highlights) + "。"
    if top:
        note += " 球类主要场次集中在 " + "、".join(top) + "。"

    stats = [
        ("今日赛事", today_n, True),
        ("明日赛事", tmrw_n, False),
        ("电竞今日", esp_n, False),
        ("项目品类", len(cats), False),
    ]
    stats_html = "".join(
        f'<div class="stat{" acc" if acc else ""}"><div class="n">{n}</div><div class="l">{name}</div></div>'
        for name, n, acc in stats
    )

    tpl = open(os.path.join(BASE, "template.html"), encoding="utf-8").read()
    # 前端资源：优先读 build/ 下由 SCSS/TS 编译的产物；缺失时给出明确报错
    def load_asset(name):
        path = os.path.join(BASE, "build", name)
        if not os.path.exists(path):
            raise FileNotFoundError(
                f"缺少构建产物 build/{name}，请先运行 npm run build")
        with open(path, encoding="utf-8") as f:
            return f.read()

    repl = {
        "{{STYLE}}": f"<style>{load_asset('style.css')}</style>",
        "{{SCRIPT}}": f"<script>{load_asset('app.js')}</script>",
        "{{TITLE_DATE}}": f'{today.year} 年 {today.month} 月 {today.day} 日',
        "{{KICKER}}": "TODAY'S LINEUP · 今日赛程",
        "{{HERO_MAIN}}": f'{today.month}月{today.day}日',
        "{{HERO_SUB}}": f'{WEEK[today.weekday()]} · {today.year} · 共 {len(events)} 场',
        "{{HERO_NOTE}}": note or "今日暂无收录赛事。",
        "{{STATS}}": stats_html,
        "{{FILTERS}}": build_filters(events, today_n),
        "{{SUBNAV}}": build_subnav(events),
        "{{ZONENAV}}": build_zonenav(events, now, today),
        "{{SECTIONS}}": build_sections(events, today, now),
        "{{RESULTS}}": build_results(events, now, today),
        "{{TV}}": build_tv(load("epg.json", {}), today, now),
        "{{MAJOR}}": build_major(cfg, today),
        "{{SOURCES}}": build_sources(health),
        "{{UPDATED}}": f'更新于 {now:%H:%M}',
        "{{FINE}}": (
            "数据来源：ESPN 公开赛程接口（足球、篮球、橄榄球、棒球、冰球、网球、高尔夫、格斗）、"
            "Ergast F1 赛历、raceweek.io 赛车系列、bo3.gg 电竞赛程、央视体育 EPG（CCTV-5 / 5+ / 16 节目单）。队名中文映射 431 条，未收录者保留英文原名。时间均为北京时间，"
            "赛程可能临时调整，重要场次请以赛事官方公告为准。"
            "乒乓球、羽毛球、斯诺克等暂无稳定开放数据源，故未收录。"
        ),
    }
    page = tpl
    for k, v in repl.items():
        page = page.replace(k, v)

    os.makedirs(OUT, exist_ok=True)
    fname = f"{today:%Y_%m_%d}_Sports_Schedule.html"
    path = os.path.join(OUT, fname)
    with open(path, "w", encoding="utf-8") as f:
        f.write(page)

    # 同步一份固定名，便于长期收藏/挂到浏览器主页
    with open(os.path.join(OUT, "index.html"), "w", encoding="utf-8") as f:
        f.write(page)
    print(f"生成 {fname}（并同步 index.html）| 共 {len(events)} 场 | 今日 {today_n} · 明日 {tmrw_n}")


if __name__ == "__main__":
    main()
