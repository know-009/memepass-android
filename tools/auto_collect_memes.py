#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""밈패스(MemePass) 자동 밈 수집기 — API 키 없이 공개 소스만 사용한다.

소스
  1) Google Trends 한국 일간 급상승 RSS   https://trends.google.com/trending/rss?geo=KR
  2) YouTube 한국 검색 결과 HTML 의 ytInitialData (공개 페이지, 키 불필요)

하는 일
  - 급상승 키워드 중 정치·사건사고·주식/날씨 같은 단순 뉴스는 버리고,
    챌린지·밈·예능·숏폼·신조어·음악/게임/문화 신호가 있는 키워드만 남긴다.
  - 남은 키워드마다 유튜브에서 실제 영상을 찾아 조회수·업로드 시점·길이로 검증하고,
    썸네일(https://i.ytimg.com/vi/{id}/hqdefault.jpg)이 HTTP 200 으로 열리는 것까지 확인한다.
  - Firebase RTDB 의 items[0..9] 와 겹치지 않는 새 밈이면 items[0] 에 넣고 10개를 유지한 뒤
    data.json 전체를 PUT 한다.

안전장치
  - 새 밈이 없거나 후보가 모두 필터/검증에 걸리면 DB 를 건드리지 않고 정상 종료한다.
  - 문체는 단정형(~다. / ~중.)만 쓴다. 요체(~요)가 들어간 문장은 만들지 않고, 검사에서 걸리면
    그 후보는 버린다.
  - 쓰기 전에 10개 유지·제목 중복 없음·필수 필드·썸네일 200 을 다시 확인하고,
    쓴 뒤에는 GET 으로 되받아 첫 항목이 새 밈인지 확인한다.

사용 예
  python3 tools/auto_collect_memes.py --dry-run
  python3 tools/auto_collect_memes.py --dry-run --probe "럭키비키"
  python3 tools/auto_collect_memes.py                  # 실제 수집·기록
"""

from __future__ import annotations

import argparse
import gzip
import html as htmllib
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

DB_URL = "https://know-shared-memo-default-rtdb.firebaseio.com/memepass/data.json"
TRENDS_URL = "https://trends.google.com/trending/rss?geo=KR"
YT_SEARCH_URL = "https://www.youtube.com/results?search_query={q}&hl=ko&gl=KR"
YT_THUMB_URL = "https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
HT_NS = "{https://trends.google.com/trending/rss}"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

# ---------------------------------------------------------------- 필터 사전
# 단순 뉴스·정치·사건사고·시세·스포츠 경기 결과는 밈이 아니다.
NEWS_BLOCK = [
    # 정치·행정·법
    "대통령", "국회", "탄핵", "대법원", "법원", "검찰", "경찰", "선거", "정부", "장관",
    "의원", "여당", "야당", "민주당", "국민의힘", "특검", "소추", "송달", "구속", "기소",
    "재판", "판결", "압수수색", "수사", "청문회", "개각", "임명", "사퇴", "권한대행",
    # 사건·사고·재난
    "사고", "화재", "사망", "숨져", "부상", "지진", "태풍", "폭우", "폭설", "한파",
    "홍수", "실종", "구조", "추락", "충돌", "폭발", "감염", "확진", "마약", "음주운전",
    # 경제·시세·부동산
    "주가", "코스피", "코스닥", "환율", "금리", "비트코인", "이더리움", "ETF", "매수",
    "매도", "종목", "상한가", "하한가", "배당", "증시", "공모주", "청약", "부동산",
    "집값", "전세", "월세", "대출", "세금", "보험", "연금", "지원금", "법안", "개정",
    # 스포츠 경기·이적
    "축구", "야구", "농구", "배구", "골프", "리그", "구단", "감독", "선수", "이적",
    "홈런", "득점", "경기", "승리", "패배", "우승", "준우승", "올림픽", "월드컵",
    # 날씨·환경
    "날씨", "기온", "미세먼지", "황사", "장마", "폭염",
    # 서비스 장애·정보 유출
    "개인정보", "유출", "침해", "해킹", "먹통", "장애", "오류", "서비스 종료",
    # 노동·집회
    "노동조합", "노조", "파업", "시위", "집회",
]

# 이 신호가 키워드 자체에 있어야 문화/밈 후보로 본다.
MEME_SIGNAL = [
    "챌린지", "밈", "짤", "릴스", "숏폼", "쇼츠", "틱톡", "예능", "아이돌", "컴백",
    "신곡", "뮤직비디오", "뮤비", "드라마", "영화", "개봉", "게임", "신조어", "유행어",
    "유행", "댄스", "안무", "패러디", "커버", "커뮤니티", "화제", "난리", "레전드",
    "밈화", "춤", "노래", "OST", "웹툰", "애니", "캐릭터", "역주행", "리메이크",
    "컬래버", "콜라보", "팬미팅", "콘서트", "시상식", "무대", "직캠", "티저", "화보",
]

GRADS = [
    "linear-gradient(155deg, #d35400 0%, #8e2408 55%, #1e1210 100%)",
    "linear-gradient(155deg, #4b2c91 0%, #2a185c 55%, #120d1f 100%)",
    "linear-gradient(155deg, #e0218a 0%, #6d1b6b 55%, #1a0f1f 100%)",
    "linear-gradient(155deg, #ff7ab6 0%, #7b2d8e 55%, #1b1024 100%)",
    "linear-gradient(155deg, #38bdf8 0%, #0e7490 55%, #07131a 100%)",
    "linear-gradient(155deg, #1d4ed8 0%, #1e1b4b 55%, #0a0a14 100%)",
    "linear-gradient(155deg, #7dd3fc 0%, #a78bfa 55%, #141024 100%)",
    "linear-gradient(155deg, #fb923c 0%, #7c2d12 55%, #1a0f0a 100%)",
    "linear-gradient(155deg, #a21caf 0%, #1e3a8a 55%, #0a0714 100%)",
    "linear-gradient(155deg, #3b82f6 0%, #1e40af 55%, #070b18 100%)",
]

MIN_VIEWS = 5000          # 유튜브 조회수 하한 (노이즈 차단)
MAX_AGE_HOURS = 24 * 60   # 업로드 60일 이내 영상만 증거로 인정
CANDIDATE_LIMIT = 3       # 한 번에 살펴보는 후보 수

# 영상 제목에 있으면 밈 후보로 쓰지 않는 말 (앱 화면에 그대로 나가므로 걸러 낸다)
TITLE_BLOCK = [
    "속보", "단독", "인터뷰", "논평", "사설", "성인", "19금", "야동", "섹스",
    "도박", "마약", "음란", "노출", "선정적", "혐오", "패드립",
]


# ---------------------------------------------------------------- HTTP
def http_get(url: str, timeout: int = 25, attempts: int = 3) -> str:
    """공개 페이지를 가져온다. 실패하면 잠깐 쉬고 다시 시도한다."""
    last: Exception | None = None
    headers = {
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "ko-KR,ko;q=0.9,en;q=0.6",
    }
    for n in range(attempts):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
                if r.headers.get("Content-Encoding", "").lower() == "gzip":
                    raw = gzip.decompress(raw)
                if r.status != 200:
                    raise urllib.error.HTTPError(url, r.status, "unexpected status", r.headers, None)
                return raw.decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001 - 어떤 실패든 다음 시도로
            last = e
            if n + 1 < attempts:
                time.sleep(1.5 * (n + 1))
    raise last if last else RuntimeError("http_get failed")


def http_head_ok(url: str, timeout: int = 20) -> tuple[bool, int, str]:
    """썸네일 주소가 실제로 열리는지 확인한다 (HTTP 200 + 이미지 + 최소 크기)."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read()
            ctype = r.headers.get("Content-Type", "")
            ok = r.status == 200 and ctype.startswith("image/") and len(body) > 2000
            return ok, r.status, "%s %dB" % (ctype, len(body))
    except urllib.error.HTTPError as e:
        return False, e.code, str(e)
    except Exception as e:  # noqa: BLE001
        return False, 0, str(e)


def http_put_json(url: str, data: dict, timeout: int = 30) -> tuple[int, str]:
    body = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        method="PUT",
        headers={"Content-Type": "application/json; charset=utf-8", "User-Agent": UA},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read().decode("utf-8", "replace")


# ---------------------------------------------------------------- Google Trends
def parse_traffic(text: str) -> int:
    digits = re.sub(r"[^0-9]", "", text or "")
    return int(digits) if digits else 0


def parse_trends(xml_text: str) -> list[dict]:
    root = ET.fromstring(xml_text)
    out = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        if not title:
            continue
        news = []
        for n in item.findall(HT_NS + "news_item"):
            t = (n.findtext(HT_NS + "news_item_title") or "").strip()
            if t:
                news.append(t)
        out.append(
            {
                "title": clean_keyword(title),
                "traffic": parse_traffic(item.findtext(HT_NS + "approx_traffic") or ""),
                "news": news,
                "pubDate": (item.findtext("pubDate") or "").strip(),
            }
        )
    # 급상승 정도가 큰 것부터
    out.sort(key=lambda t: t["traffic"], reverse=True)
    return out


def clean_keyword(text: str) -> str:
    s = htmllib.unescape(text or "")
    s = s.replace("\u200b", " ").replace("\xa0", " ")
    s = re.sub(r"\s+", " ", s).strip()
    s = s.strip("\"'“”‘’[](){}")
    return s.strip()


def trend_verdict(title: str) -> tuple[bool, str]:
    """키워드 하나가 밈 후보인지 판정한다. (통과여부, 이유)"""
    kw = clean_keyword(title)
    if not (2 <= len(kw) <= 40):
        return False, "길이"
    for word in NEWS_BLOCK:
        if word in kw:
            return False, "뉴스:" + word
    signals = [w for w in MEME_SIGNAL if w in kw]
    if not signals:
        return False, "문화신호 없음"
    return True, "문화신호:" + ",".join(signals)


# ---------------------------------------------------------------- YouTube
def extract_yt_initial(page: str) -> dict | None:
    m = re.search(r"ytInitialData\s*=\s*", page)
    if not m:
        return None
    start = page.find("{", m.end())
    if start < 0:
        return None
    try:
        obj, _ = json.JSONDecoder().raw_decode(page[start:])
        return obj if isinstance(obj, dict) else None
    except json.JSONDecodeError:
        return None


def _walk(obj):
    if isinstance(obj, dict):
        yield obj
        for v in obj.values():
            yield from _walk(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _walk(v)


def _runs_text(node) -> str:
    if not isinstance(node, dict):
        return ""
    if isinstance(node.get("simpleText"), str):
        return node["simpleText"]
    runs = node.get("runs")
    if isinstance(runs, list):
        return "".join(str(r.get("text", "")) for r in runs)
    if isinstance(node.get("content"), str):
        return node["content"]
    return ""


def parse_duration(text: str) -> int:
    """'0:15' / '12:34' / '1:02:03' → 초. 라이브는 -1."""
    t = (text or "").strip()
    if not t:
        return 0
    if not re.fullmatch(r"[\d:]+", t):
        return -1
    parts = [int(p) for p in t.split(":") if p != ""]
    sec = 0
    for p in parts:
        sec = sec * 60 + p
    return sec


def parse_views(text: str) -> int:
    """'조회수 1,234회' / '1.2만회' / '1.2M views' → 정수."""
    t = (text or "").replace(",", "").strip()
    if not t:
        return 0
    m = re.search(r"([\d.]+)\s*(억|만|천|M|K)?", t, re.IGNORECASE)
    if not m:
        return 0
    try:
        num = float(m.group(1))
    except ValueError:
        return 0
    unit = (m.group(2) or "").upper()
    mult = {"억": 100_000_000, "만": 10_000, "천": 1_000, "M": 1_000_000, "K": 1_000}.get(unit, 1)
    return int(num * mult)


def parse_age_hours(text: str) -> float | None:
    """'3시간 전' / '2일 전' / '1주 전' / '1개월 전' → 시간. 모르면 None."""
    t = (text or "").strip()
    if not t:
        return None
    if "방금" in t or "초 전" in t:
        return 0.0
    m = re.search(r"(\d+)\s*(분|시간|일|주|개월|달|년)\s*전", t)
    if not m:
        m = re.search(r"(\d+)\s*(minute|hour|day|week|month|year)s?\s+ago", t)
        if not m:
            return None
        n = int(m.group(1))
        unit = m.group(2)
        mult = {"minute": 1 / 60, "hour": 1, "day": 24, "week": 168,
                "month": 720, "year": 8760}[unit]
        return n * mult
    n = int(m.group(1))
    unit = m.group(2)
    mult = {"분": 1 / 60, "시간": 1, "일": 24, "주": 168, "개월": 720, "달": 720, "년": 8760}[unit]
    return n * mult


def parse_youtube_videos(page: str) -> list[dict]:
    data = extract_yt_initial(page)
    if not data:
        return []
    videos = []
    for node in _walk(data):
        if "videoRenderer" in node and isinstance(node["videoRenderer"], dict):
            v = node["videoRenderer"]
            vid = v.get("videoId")
            if not vid:
                continue
            title = _runs_text(v.get("title"))
            channel = _runs_text(v.get("ownerText")) or _runs_text(v.get("longBylineText"))
            duration = parse_duration(_runs_text(v.get("lengthText")))
            views = parse_views(_runs_text(v.get("viewCountText")))
            age = parse_age_hours(_runs_text(v.get("publishedTimeText")))
            videos.append({
                "id": vid, "title": title, "channel": channel,
                "duration": duration, "views": views, "age_hours": age,
            })
        if "shortsLockupViewModel" in node and isinstance(node["shortsLockupViewModel"], dict):
            v = node["shortsLockupViewModel"]
            ep = (((v.get("onTap") or {}).get("innertubeCommand") or {}).get("reelWatchEndpoint") or {})
            vid = ep.get("videoId")
            if not vid:
                continue
            # 화면 낭독용 문장에 제목·조회수·업로드 시점이 모두 들어 있다
            #   "제목, 조회수 73만회, 3주 전 - Shorts 동영상 재생"
            title, views, age = "", 0, None
            acc = (v.get("accessibilityText") or "").strip()
            if acc:
                rest = []
                for seg in [s.strip() for s in acc.split(",")]:
                    if seg.startswith("조회수"):
                        views = parse_views(seg)
                    elif "동영상 재생" in seg:
                        age = parse_age_hours(seg.replace("Shorts 동영상 재생", "").strip(" -"))
                    elif seg:
                        rest.append(seg)
                title = ", ".join(rest).strip()
            meta = v.get("overlayMetadata") or {}
            if not title:
                title = _runs_text(meta.get("primaryText"))
            if not views:
                views = parse_views(_runs_text(meta.get("secondaryText")))
            videos.append({
                "id": vid, "title": title, "channel": "",
                "duration": 45, "views": views, "age_hours": age, "shorts": True,
            })
    # 같은 영상이 두 형태로 잡히면 조회수·정보가 많은 쪽을 남긴다
    best: dict[str, dict] = {}
    for v in videos:
        cur = best.get(v["id"])
        if cur is None or (v["views"], v["duration"]) > (cur["views"], cur["duration"]):
            best[v["id"]] = v
    return list(best.values())


def search_youtube(keyword: str, max_videos: int = 15) -> list[dict]:
    url = YT_SEARCH_URL.format(q=urllib.parse.quote_plus(keyword))
    page = http_get(url, timeout=25)
    videos = parse_youtube_videos(page)
    return videos[:max_videos]


def title_matches(title: str, keyword: str) -> bool:
    """영상 제목이 그 키워드의 영상인지 — 토큰 절반 이상 또는 전체 포함."""
    nt, nk = norm(title), norm(keyword)
    if not nt or not nk:
        return False
    if nk in nt or (len(nt) >= 3 and nt in nk):
        return True
    toks = [t for t in re.split(r"\s+", keyword.strip()) if len(t) >= 2]
    if not toks:
        return False
    hits = [t for t in toks if norm(t) in nt]
    return len(hits) >= 1 and len(hits) / len(toks) >= 0.5


def pick_evidence(videos: list[dict], keyword: str = "", min_views: int = MIN_VIEWS) -> dict | None:
    """실제로 퍼지고 있는, 그 키워드의 영상 하나를 고른다."""
    scored = []
    for v in videos:
        if not v.get("id") or not v.get("title"):
            continue
        if keyword and not title_matches(v.get("title") or "", keyword):
            continue
        if any(w in (v.get("title") or "") for w in TITLE_BLOCK):
            continue
        views = int(v.get("views") or 0)
        age = v.get("age_hours")
        dur = int(v.get("duration") or 0)
        if views < min_views:
            continue
        if age is not None and age > MAX_AGE_HOURS:
            continue
        if dur == -1:  # 라이브는 증거로 쓰지 않는다
            continue
        if age is None:
            freshness = 0.5   # 올린 시점을 모르면 최신으로 치지 않는다
        else:
            freshness = 1.0 / (1.0 + age / (24 * 7))
        short_bonus = 1.25 if 0 < dur <= 130 else 1.0
        korean_bonus = 1.2 if re.search(r"[가-힣]", v.get("title") or "") else 1.0
        score = views * freshness * short_bonus * korean_bonus
        scored.append((score, v))
    if not scored:
        return None
    scored.sort(key=lambda s: s[0], reverse=True)
    return scored[0][1]


# ---------------------------------------------------------------- 문체
BAD_ENDINGS = ("요", "까", "죠", "네요", "어요", "아요", "습니다", "합니다")


def sentence_ends(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+", (text or "").strip())
    return [p.strip() for p in parts if p.strip()]


def no_yoche(text: str) -> bool:
    """요체(~요/까/죠)로 끝나는 문장이 없는지. 제목·부제 같은 조각에도 쓴다."""
    for s in sentence_ends(text):
        if s.rstrip(".!?").endswith(BAD_ENDINGS):
            return False
    return True


def plain_style_ok(text: str) -> bool:
    """단정형(~다./~중.) 문장인지 확인한다. 요체가 섞이면 False."""
    if not no_yoche(text):
        return False
    for s in sentence_ends(text):
        body = s.rstrip(".!?")
        if not body.endswith(("다", "중", "음", "함", "됨", "임", "것", "듯")):
            return False
    return True


def shorten(text: str, limit: int = 38) -> str:
    t = htmllib.unescape(text or "")
    t = re.sub(r"#\S+", "", t)              # 해시태그 제거
    t = re.sub(r"\([^)]*,[^)]*\)", "", t)    # 이름을 줄줄이 붙인 괄호 목록 제거
    t = re.sub(r"[\[\]【】<>]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    if len(t) <= limit:
        return t
    cut = t[:limit]
    if " " in cut:
        cut = cut[: cut.rfind(" ")]
    return cut.strip() + "…"


def safe_sub(video: dict, keyword: str) -> str:
    """카드 부제 — 영상 제목을 쓰되 요체로 끝나면 명사형으로 바꾼다."""
    cand = shorten(video.get("title") or "")
    if cand and no_yoche(cand):
        return cand
    if cand:
        # 요체로 끝나는 문장은 잘라 내고 남은 앞부분을 쓴다
        chunks = re.split(r"(?<=[.!?])\s+", cand)
        kept = [c for c in chunks if no_yoche(c)]
        if kept:
            return shorten(" ".join(kept))
    return "%s 채널 영상이 급상승" % (video.get("channel") or "유튜브")


def format_views(n: int) -> str:
    if n >= 100_000_000:
        return "%.1f억" % (n / 100_000_000)
    if n >= 10_000:
        return "%s만" % ("%.1f" % (n / 10_000)).rstrip("0").rstrip(".")
    if n >= 1_000:
        return "%s천" % ("%.1f" % (n / 1_000)).rstrip("0").rstrip(".")
    return str(n)


# ---------------------------------------------------------------- 항목 만들기
def build_item(keyword: str, video: dict, slot_img: str = "img_10.jpg") -> dict:
    title = clean_keyword(keyword)
    sub = safe_sub(video, title)
    channel = (video.get("channel") or "").strip()
    views = format_views(int(video.get("views") or 0))
    dur = int(video.get("duration") or 0)
    yt = (
        "https://www.youtube.com/shorts/%s" % video["id"]
        if 0 < dur <= 61
        else "https://www.youtube.com/watch?v=%s" % video["id"]
    )
    tag = urllib.parse.quote(title, safe="")
    if channel:
        where = "%s 채널의" % channel
    elif video.get("shorts"):
        where = "유튜브 숏츠의"
    else:
        where = "유튜브의"
    desc = (
        "구글 트렌드 한국 급상승에 '%s'가 올랐다. %s '%s' 영상이 %s회 재생되며 함께 퍼지는 중."
        % (title, where, shorten(video.get("title") or title, 30), views)
    )
    if not plain_style_ok(desc):
        desc = "구글 트렌드 한국 급상승에 '%s'가 올랐다. 유튜브 영상이 %s회 재생되며 함께 퍼지는 중." % (title, views)
    grad = GRADS[sum(title.encode("utf-8")) % len(GRADS)]
    return {
        "title": title,
        "sub": sub,
        "desc": desc,
        "grad": grad,
        "img": slot_img,
        "imgUrl": YT_THUMB_URL.format(vid=video["id"]),
        "platform": "쇼츠 · 릴스 · 틱톡",
        "yt": yt,
        "ig": "https://www.instagram.com/explore/tags/%s/" % tag,
        "tt": "https://www.tiktok.com/tag/%s" % tag,
        "id": 1,
    }


def norm(text: str) -> str:
    return re.sub(r"[\s\W_]+", "", (text or "").lower(), flags=re.UNICODE)


def similar(a: str, b: str) -> bool:
    na, nb = norm(a), norm(b)
    if not na or not nb:
        return False
    if na == nb or (len(na) >= 3 and na in nb) or (len(nb) >= 3 and nb in na):
        return True
    ta = {t for t in re.split(r"\s+", a.strip()) if t}
    tb = {t for t in re.split(r"\s+", b.strip()) if t}
    if ta and tb:
        overlap = len(ta & tb) / max(1, len(ta | tb))
        if overlap >= 0.6:
            return True
    return False


def is_duplicate(data: dict, title: str) -> bool:
    items = data.get("ITEMS") or data.get("items") or []
    for it in items:
        if similar(title, it.get("title", "")):
            return True
        if len(it.get("sub", "")) > 3 and similar(title, it.get("sub", "")):
            return True
    sync = data.get("SYNC") or {}
    for rec in (sync.get("seen") or []):
        t = rec.get("title") if isinstance(rec, dict) else rec
        if t and similar(title, str(t)):
            return True
    return False


def apply_new_item(data: dict, item: dict) -> dict:
    """items[0] 에 넣고 10개를 유지한다. 기존 항목 순서·내용은 그대로 둔다."""
    key = "ITEMS" if isinstance(data.get("ITEMS"), list) else "items"
    items = data.get(key) or []
    if len(items) >= 10:
        # 마지막(10위) 항목이 쓰던 로컬 썸네일 자리를 새 항목이 물려받는다
        item["img"] = items[9].get("img") or item.get("img") or "img_10.jpg"
    items.insert(0, item)
    del items[10:]
    for i, it in enumerate(items):
        it["id"] = i + 1
    data[key] = items
    now = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    data["updatedAt"] = now
    sync = data.get("SYNC") if isinstance(data.get("SYNC"), dict) else {}
    seen = sync.get("seen") if isinstance(sync.get("seen"), list) else []
    seen.insert(0, {"title": item["title"], "at": now})
    sync["seen"] = seen[:200]
    sync["lastInsert"] = {"title": item["title"], "at": now, "imgUrl": item.get("imgUrl", "")}
    data["SYNC"] = sync
    return data


def validate_before_write(data: dict, item: dict) -> list[str]:
    problems = []
    items = data.get("ITEMS") or data.get("items") or []
    if len(items) != 10:
        problems.append("항목 수 %d" % len(items))
    if items[0].get("title") != item["title"]:
        problems.append("첫 항목이 새 밈이 아님")
    ids = [it.get("id") for it in items]
    if ids != list(range(1, 11)):
        problems.append("id 순번 %s" % ids)
    for field in ("title", "sub", "desc", "grad", "img", "imgUrl", "platform", "yt", "ig", "tt"):
        if not item.get(field):
            problems.append("필드 없음:" + field)
    if not plain_style_ok(item["desc"]):
        problems.append("문체(desc)")
    if not item["imgUrl"].startswith("https://i.ytimg.com/vi/"):
        problems.append("썸네일 주소")
    return problems


# ---------------------------------------------------------------- 실행
def load_fixture(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def short_url_title(video: dict) -> str:
    return "%s(%s)" % (video.get("id"), video.get("title", "")[:40])


def run(args) -> int:
    summary: dict = {"ok": False, "dry_run": args.dry_run, "inserted": None, "reason": ""}
    fixture = load_fixture(args.fixture) if args.fixture else None

    try:
        data = json.loads(http_get(args.db_url, timeout=30))
    except Exception as e:  # noqa: BLE001
        print("DB 읽기 실패: %s" % e)
        summary["reason"] = "db-read-failed"
        print("RESULT " + json.dumps(summary, ensure_ascii=False))
        return 2

    items = data.get("ITEMS") or data.get("items") or []
    print("DB: %d items, updatedAt=%s" % (len(items), data.get("updatedAt", "-")))
    if items:
        print("현재 1위: %s" % items[0].get("title"))

    if fixture and "trends" in fixture:
        trends = [dict(t) for t in fixture["trends"]]
        trend_error = ""
    else:
        try:
            trends = parse_trends(http_get(TRENDS_URL, timeout=25))
            trend_error = ""
        except Exception as e:  # noqa: BLE001
            trends, trend_error = [], str(e)

    # 필터
    candidates = []
    rejected = []
    for t in trends:
        ok, why = trend_verdict(t["title"])
        (candidates if ok else rejected).append((t, why))
    candidates.sort(key=lambda c: c[0].get("traffic", 0), reverse=True)

    print("트렌드 %d개 · 후보 %d개 · 제외 %d개" % (len(trends), len(candidates), len(rejected)))
    for t, why in rejected[:12]:
        print("  · 제외 %-26s %s" % (t["title"][:26], why))
    for t, why in candidates[:8]:
        print("  · 후보 %-26s %s (traffic %s)" % (t["title"][:26], why, t.get("traffic")))

    # 검사용으로 지정한 키워드도 후보에 더한다 (필터는 건너뛰고 증거 검증은 그대로)
    for kw in args.probe or []:
        candidates.append(({"title": clean_keyword(kw), "traffic": 0, "news": []}, "probe"))

    summary["trends"] = len(trends)
    summary["candidates"] = len(candidates)
    summary["trend_error"] = trend_error
    if trend_error and not (fixture and "trends" in fixture):
        summary.update(ok=False, reason="trend-source-failed")
        print("::warning::구글 트렌드 RSS 를 받지 못했다: %s" % trend_error)
        print("RESULT " + json.dumps(summary, ensure_ascii=False))
        return 1

    chosen = None
    checked = 0
    for t, _why in candidates:
        if checked >= args.max_candidates:
            break
        title = t["title"]
        if is_duplicate(data, title):
            print("  = 이미 있음: %s" % title)
            continue
        checked += 1
        print("  → 유튜브 확인: %s" % title)
        try:
            if fixture and "videos" in fixture:
                videos = fixture["videos"].get(title, [])
            else:
                videos = search_youtube(title)
        except Exception as e:  # noqa: BLE001
            print("    유튜브 검색 실패: %s" % e)
            continue
        print("    영상 %d개 수집" % len(videos))
        best = pick_evidence(videos, title, min_views=args.min_views)
        if not best:
            print("    증거 부족(조회수 %d 이상·60일 이내 영상 없음)" % args.min_views)
            continue
        thumb_url = YT_THUMB_URL.format(vid=best["id"])
        ok, code, info = http_head_ok(thumb_url)
        print("    선택 %s | %s | %s회 | 썸네일 %s %s" % (
            best["id"], (best.get("title") or "")[:44], best.get("views"), code, info))
        if not ok:
            print("    썸네일 HTTP 200 실패 → 후보 버림")
            continue
        item = build_item(title, best)
        problems = validate_before_write(apply_new_item(json.loads(json.dumps(data)), item), item)
        if problems:
            print("    검증 실패: %s" % problems)
            continue
        chosen = (title, best, item)
        break

    if not chosen:
        summary.update(ok=True, reason="no new meme")
        print("새 밈 없음 — DB 를 건드리지 않고 종료한다.")
        print("RESULT " + json.dumps(summary, ensure_ascii=False))
        return 0

    title, best, item = chosen
    new_data = apply_new_item(json.loads(json.dumps(data)), item)
    print("새 밈: %s" % title)
    print("  제목/부제: %s / %s" % (item["title"], item["sub"]))
    print("  설명: %s" % item["desc"])
    print("  썸네일: %s" % item["imgUrl"])
    summary["inserted"] = {
        "title": item["title"], "sub": item["sub"], "imgUrl": item["imgUrl"],
        "yt": item["yt"], "video_id": best["id"], "views": best.get("views"),
    }

    if args.dry_run:
        summary.update(ok=True, reason="dry-run: would insert")
        print("DRY-RUN — PUT 하지 않았다. (위 항목이 들어갔을 내용)")
        print("RESULT " + json.dumps(summary, ensure_ascii=False))
        return 0

    problems = validate_before_write(new_data, item)
    if problems:
        summary.update(ok=False, reason="validate:" + ";".join(problems))
        print("쓰기 전 검증 실패: %s" % problems)
        print("RESULT " + json.dumps(summary, ensure_ascii=False))
        return 1

    try:
        code, _body = http_put_json(args.db_url, new_data)
    except Exception as e:  # noqa: BLE001
        summary.update(ok=False, reason="put-failed:" + str(e))
        print("PUT 실패: %s" % e)
        print("RESULT " + json.dumps(summary, ensure_ascii=False))
        return 2
    print("PUT HTTP %d" % code)

    back = json.loads(http_get(args.db_url, timeout=30, attempts=2))
    back_items = back.get("ITEMS") or back.get("items") or []
    if back_items and back_items[0].get("title") == item["title"] and len(back_items) == 10:
        summary.update(ok=True, reason="inserted")
        print("확인 완료: 1위 = %s (10개 유지, updatedAt=%s)" % (
            back_items[0].get("title"), back.get("updatedAt")))
    else:
        summary.update(ok=False, reason="verify-failed")
        print("확인 실패: 되받은 1위 = %s" % (back_items[0].get("title") if back_items else None))
    print("RESULT " + json.dumps(summary, ensure_ascii=False))
    return 0 if summary["ok"] else 1


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="밈패스 자동 밈 수집기 (공개 소스, API 키 불필요)")
    p.add_argument("--dry-run", action="store_true", help="DB 에 쓰지 않고 수집·검증만")
    p.add_argument("--db-url", default=DB_URL, help="Firebase RTDB data.json 주소")
    p.add_argument("--probe", action="append", help="지정한 키워드도 후보로 검사 (반복 가능)")
    p.add_argument("--max-candidates", type=int, default=CANDIDATE_LIMIT)
    p.add_argument("--min-views", type=int, default=MIN_VIEWS)
    p.add_argument("--fixture", help="테스트용 입력 JSON (trends / videos)")
    args = p.parse_args(argv)
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
