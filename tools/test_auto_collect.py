#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""auto_collect_memes.py 자체 점검 (네트워크 없이 돈다).

    python3 tools/test_auto_collect.py
"""

import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import auto_collect_memes as ac  # noqa: E402

TRENDS_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<rss xmlns:atom="http://www.w3.org/2005/Atom" xmlns:ht="https://trends.google.com/trending/rss" version="2.0">
<channel><title>Daily Search Trends</title>
<item><title>대구 한국가스공사 대 원주 db</title><ht:approx_traffic>1000+</ht:approx_traffic></item>
<item><title>조희대</title><ht:approx_traffic>10000+</ht:approx_traffic>
  <ht:news_item><ht:news_item_title>조희대 대법원장 탄핵 소추의결서 송달</ht:news_item_title></ht:news_item></item>
<item><title>니콜 키드먼 챌린지</title><ht:approx_traffic>2000+</ht:approx_traffic></item>
<item><title>주가 급락</title><ht:approx_traffic>500+</ht:approx_traffic></item>
<item><title>박진영 배우</title><ht:approx_traffic>200+</ht:approx_traffic></item>
</channel></rss>"""

YT_DATA = {
    "contents": {
        "videoRenderer": {
            "videoId": "abc123",
            "title": {"runs": [{"text": "럭키비키 챌린지 모음"}]},
            "ownerText": {"runs": [{"text": "밈수집가"}]},
            "lengthText": {"simpleText": "0:21"},
            "viewCountText": {"simpleText": "조회수 12만회"},
            "publishedTimeText": {"simpleText": "2일 전"},
        },
        "child": [
            {"videoRenderer": {
                "videoId": "old999",
                "title": {"runs": [{"text": "작년 영상"}]},
                "ownerText": {"runs": [{"text": "채널"}]},
                "lengthText": {"simpleText": "10:00"},
                "viewCountText": {"simpleText": "조회수 900회"},
                "publishedTimeText": {"simpleText": "1년 전"},
            }},
            {"shortsLockupViewModel": {
                "accessibilityText": "숏폼 럭키비키, 조회수 3.4만회, 2주 전 - Shorts 동영상 재생",
                "onTap": {"innertubeCommand": {"reelWatchEndpoint": {"videoId": "shorts77"}}},
                "overlayMetadata": {
                    "primaryText": {"content": "숏폼 럭키비키"},
                    "secondaryText": {"content": "조회수 3.4만회"},
                },
            }},
        ],
    }
}


def sample_data():
    items = []
    for i in range(10):
        items.append({
            "id": i + 1, "title": "기존밈%d" % (i + 1), "sub": "부제%d" % (i + 1),
            "desc": "설명이다.", "grad": ac.GRADS[i % len(ac.GRADS)],
            "img": "img_%02d.jpg" % (i + 1), "imgUrl": "https://i.ytimg.com/vi/x%d/hqdefault.jpg" % i,
            "platform": "쇼츠 · 릴스 · 틱톡",
            "yt": "https://www.youtube.com/shorts/x", "ig": "https://www.instagram.com/explore/tags/x/",
            "tt": "https://www.tiktok.com/tag/x",
        })
    return {"ITEMS": items, "WORDS": [{"w": "테스트"}], "ARCHIVE": [{"label": "12월 2주", "live": True}]}


class CollectTests(unittest.TestCase):
    def test_parse_trends_and_filter(self):
        trends = ac.parse_trends(TRENDS_XML)
        self.assertEqual(len(trends), 5)
        self.assertEqual(trends[0]["title"], "조희대")  # traffic 순
        verdicts = {t["title"]: ac.trend_verdict(t["title"])[0] for t in trends}
        self.assertTrue(verdicts["니콜 키드먼 챌린지"])
        self.assertFalse(verdicts["조희대"])
        self.assertFalse(verdicts["주가 급락"])
        self.assertFalse(verdicts["박진영 배우"])  # 문화 신호 없음
        self.assertFalse(verdicts["대구 한국가스공사 대 원주 db"])

    def test_youtube_parse(self):
        videos = ac.parse_youtube_videos("<script>var ytInitialData = %s;</script>" % json.dumps(YT_DATA))
        by_id = {v["id"]: v for v in videos}
        self.assertEqual(set(by_id), {"abc123", "old999", "shorts77"})
        self.assertEqual(by_id["abc123"]["views"], 120000)
        self.assertEqual(by_id["abc123"]["duration"], 21)
        self.assertAlmostEqual(by_id["abc123"]["age_hours"], 48)
        self.assertEqual(by_id["shorts77"]["views"], 34000)
        self.assertAlmostEqual(by_id["shorts77"]["age_hours"], 336)
        self.assertEqual(by_id["shorts77"]["title"], "숏폼 럭키비키")
        best = ac.pick_evidence(videos)
        self.assertEqual(best["id"], "abc123")
        # 키워드가 제목에 있는 영상만 증거로 쓴다
        self.assertTrue(ac.title_matches("숏폼 럭키비키", "럭키비키"))
        self.assertFalse(ac.title_matches("Nicole Kidman", "니콜 키드먼 챌린지"))
        self.assertEqual(ac.pick_evidence(videos, "숏폼")["id"], "shorts77")

    def test_number_parsing(self):
        self.assertEqual(ac.parse_views("조회수 1,234회"), 1234)
        self.assertEqual(ac.parse_views("1.2만회"), 12000)
        self.assertEqual(ac.parse_views("1.5M views"), 1500000)
        self.assertAlmostEqual(ac.parse_age_hours("3시간 전"), 3)
        self.assertAlmostEqual(ac.parse_age_hours("1주 전"), 168)
        self.assertEqual(ac.parse_duration("1:02:03"), 3723)
        self.assertEqual(ac.parse_duration("LIVE"), -1)

    def test_build_item_style(self):
        video = {"id": "abc123", "title": "럭키비키 챌린지 모음", "channel": "밈수집가",
                 "duration": 21, "views": 120000, "age_hours": 48}
        item = ac.build_item("럭키비키 챌린지", video, "img_10.jpg")
        self.assertEqual(item["imgUrl"], "https://i.ytimg.com/vi/abc123/hqdefault.jpg")
        self.assertTrue(item["yt"].startswith("https://www.youtube.com/shorts/abc123"))
        self.assertIn("/tag/", item["tt"])
        self.assertTrue(ac.plain_style_ok(item["desc"]))
        self.assertTrue(ac.no_yoche(item["sub"]))
        self.assertFalse(ac.plain_style_ok("오늘 밈 떴어요."))
        self.assertFalse(ac.no_yoche("이거 봤어요?"))

    def test_insert_keeps_ten_and_dedupes(self):
        data = sample_data()
        self.assertTrue(ac.is_duplicate(data, "기존밈3"))
        self.assertFalse(ac.is_duplicate(data, "럭키비키 챌린지"))
        video = {"id": "abc123", "title": "럭키비키 챌린지 모음", "channel": "밈수집가",
                 "duration": 21, "views": 120000, "age_hours": 48}
        item = ac.build_item("럭키비키 챌린지", video)
        new = ac.apply_new_item(data, item)
        self.assertEqual(len(new["ITEMS"]), 10)
        self.assertEqual(new["ITEMS"][0]["title"], "럭키비키 챌린지")
        self.assertEqual(new["ITEMS"][0]["img"], "img_10.jpg")  # 10위가 쓰던 자리
        self.assertEqual([it["id"] for it in new["ITEMS"]], list(range(1, 11)))
        self.assertEqual(new["WORDS"], data["WORDS"])  # 다른 키는 그대로
        self.assertEqual(new["SYNC"]["seen"][0]["title"], "럭키비키 챌린지")
        self.assertEqual(ac.validate_before_write(new, new["ITEMS"][0]), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
