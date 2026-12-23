#!/usr/bin/env python3
"""
이강민의 잡지사 역대 방송 매일 증분 업데이트 스크립트
- 재생목록 최상단 20개만 조회 (일일 YouTube API 소모량 약 2~3유닛)
- 기존 episodes.json에 없는 신규 본편만 추출 (쇼츠 자동 제외)
- 정규식 1차 파싱 + 누락 필드만 Gemini 모델 자동 감지 후 분류
- 최근 30일 영상 조회수 갱신 (신규 본편 추가 시 또는 --refresh-views 옵션)
- data/overrides.json 수동 보정 병합 후 변경 사항이 있을 때만 저장
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import requests

# ============================================================
# 설정
# ============================================================
PLAYLIST_ID = "PLvwYNeKycHjX7tuaLf6MtBB2_aqBeHa2w"
TOP_CHECK_COUNT = 20
SHORTS_MAX_SEC = 180
RECENT_VIEW_REFRESH_DAYS = 30

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
EPISODES_PATH = DATA_DIR / "episodes.json"
OVERRIDES_PATH = DATA_DIR / "overrides.json"

PREFERRED_GEMINI_MODEL = os.getenv("GEMINI_MODEL", "").strip()
KST = timezone(timedelta(hours=9))

CATEGORIES = [
    "한국사",
    "세계사",
    "과학·우주",
    "음식·문화",
    "경제·브랜드",
    "스포츠",
    "의학·건강",
    "사회·심리",
    "기타",
]

KNOWN_GUESTS = [
    "박광일", "썬킴", "곽재식", "이정모", "지웅배", "이용재", "이정우",
    "안주현", "우수", "이성원", "임용한", "심용환", "유승민", "김지윤",
    "전우용", "최태성", "김상욱", "이독실", "조천호", "서민", "박정호",
    "김경일", "정재승", "궤도", "윤성철", "이명현", "김범준", "장동선",
    "박문호", "남궁인", "우정민", "한명기", "신병주", "이익주", "김태훈",
    "캡틴따거", "조승연", "박종인", "김응교", "강유정", "주영하", "박찬일",
]

CATEGORY_RULES: dict[str, list[str]] = {
    "한국사": ["한국사", "조선", "고려", "삼국시대", "신라", "백제", "고구려", "대한제국", "일제강점기", "근현대사", "박광일", "한명기", "신병주"],
    "세계사": ["세계사", "중국사", "일본사", "유럽사", "미국사", "로마", "중세", "세계대전", "제국", "전쟁사", "썬킴", "임용한", "이성원"],
    "과학·우주": ["과학", "우주", "천문", "물리", "화학", "생물", "공룡", "진화", "기후", "지구", "AI", "기술", "곽재식", "이정모", "지웅배", "안주현"],
    "음식·문화": ["음식", "요리", "미식", "커피", "술", "와인", "영화", "음악", "미술", "예술", "문학", "건축", "여행", "이용재", "주영하", "박찬일"],
    "경제·브랜드": ["경제", "금융", "주식", "기업", "브랜드", "마케팅", "부동산", "산업", "경영", "투자", "박정호"],
    "스포츠": ["스포츠", "축구", "야구", "농구", "올림픽", "월드컵", "F1", "격투기", "이정우"],
    "의학·건강": ["의학", "건강", "질병", "영양", "다이어트", "운동", "수면", "뇌과학", "병원", "우수", "남궁인"],
    "사회·심리": ["심리", "사회", "범죄", "법", "정치", "국제", "언어", "철학", "미디어", "김지윤", "김경일"],
}

STOP_TAGS = {
    "잡지사", "이강민", "이강민의잡지사", "이강민의잡다한지식사전",
    "잡다한지식사전", "CBS", "cbs", "CBS라디오", "라디오", "지식",
    "교양", "역사", "인문학", "스토리텔링", "스토리", "다시듣기",
}


# ============================================================
# 유틸리티
# ============================================================
def sanitize_text(text: str | None) -> str:
    if not text:
        return ""
    cleaned = text.encode("utf-8", "ignore").decode("utf-8")
    return cleaned.replace("\r\n", "\n").replace("\r", "\n").strip()


def parse_iso8601_duration(duration: str) -> int:
    match = re.match(r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$", duration or "")
    if not match:
        return 0
    hours = int(match.group(1) or 0)
    minutes = int(match.group(2) or 0)
    seconds = int(match.group(3) or 0)
    return hours * 3600 + minutes * 60 + seconds


def utc_iso_to_kst_date(iso_str: str) -> str:
    if not iso_str:
        return ""
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        return dt.astimezone(KST).strftime("%Y-%m-%d")
    except ValueError:
        return iso_str[:10]


def infer_year_for_month_day(base_date_str: str, month: int, day: int) -> str | None:
    try:
        base = datetime.strptime(base_date_str, "%Y-%m-%d")
    except ValueError:
        return None
    year = base.year
    if base.month == 12 and month == 1:
        year += 1
    elif base.month == 1 and month == 12:
        year -= 1
    try:
        return datetime(year, month, day).strftime("%Y-%m-%d")
    except ValueError:
        return None


def safe_json_dump(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


# ============================================================
# YouTube 조회
# ============================================================
def fetch_top_playlist_ids(playlist_id: str, api_key: str, max_results: int = TOP_CHECK_COUNT) -> list[str]:
    resp = requests.get(
        "https://www.googleapis.com/youtube/v3/playlistItems",
        params={
            "part": "contentDetails",
            "playlistId": playlist_id,
            "maxResults": min(50, max_results),
            "key": api_key,
        },
        timeout=20,
    )
    resp.raise_for_status()
    ids: list[str] = []
    for item in resp.json().get("items", []):
        vid = item.get("contentDetails", {}).get("videoId")
        if vid and vid not in ids:
            ids.append(vid)
    return ids


def fetch_videos_detail(video_ids: list[str], api_key: str) -> list[dict[str, Any]]:
    if not video_ids:
        return []
    details: list[dict[str, Any]] = []
    for i in range(0, len(video_ids), 50):
        batch = video_ids[i : i + 50]
        resp = requests.get(
            "https://www.googleapis.com/youtube/v3/videos",
            params={
                "part": "snippet,contentDetails,statistics",
                "id": ",".join(batch),
                "key": api_key,
            },
            timeout=20,
        )
        resp.raise_for_status()
        by_id = {it["id"]: it for it in resp.json().get("items", [])}
        for vid in batch:
            it = by_id.get(vid)
            if not it:
                continue
            snippet = it.get("snippet", {})
            stats = it.get("statistics", {})
            details.append(
                {
                    "video_id": vid,
                    "title": sanitize_text(snippet.get("title", "")),
                    "description": sanitize_text(snippet.get("description", "")),
                    "published_at": utc_iso_to_kst_date(snippet.get("publishedAt", "")),
                    "duration_sec": parse_iso8601_duration(
                        it.get("contentDetails", {}).get("duration", "")
                    ),
                    "view_count": int(stats.get("viewCount", 0)) if stats.get("viewCount") else 0,
                    "url": f"https://www.youtube.com/watch?v={vid}",
                }
            )
    return details


def refresh_recent_views(episodes: list[dict[str, Any]], api_key: str, days: int = RECENT_VIEW_REFRESH_DAYS) -> int:
    """최근 N일 내 방송분의 조회수만 1회 API 호출로 최신화."""
    cutoff = (datetime.now(KST) - timedelta(days=days)).strftime("%Y-%m-%d")
    recent_eps = [ep for ep in episodes if (ep.get("broadcast_date") or "") >= cutoff][:50]
    if not recent_eps:
        return 0

    ids = [ep["video_id"] for ep in recent_eps]
    resp = requests.get(
        "https://www.googleapis.com/youtube/v3/videos",
        params={
            "part": "statistics",
            "id": ",".join(ids),
            "key": api_key,
        },
        timeout=20,
    )
    resp.raise_for_status()
    stats_map = {
        it["id"]: int(it.get("statistics", {}).get("viewCount", 0))
        for it in resp.json().get("items", [])
        if it.get("statistics", {}).get("viewCount") is not None
    }

    updated = 0
    for ep in recent_eps:
        new_views = stats_map.get(ep["video_id"])
        if new_views is not None and new_views != ep.get("view_count"):
            ep["view_count"] = new_views
            updated += 1
    return updated


# ============================================================
# 정규식 1차 파싱
# ============================================================
def parse_youtube_regex(video: dict[str, Any]) -> dict[str, Any]:
    title = video["title"]
    desc = video["description"]
    published_at = video["published_at"]
    lines = [ln.strip() for ln in desc.split("\n") if ln.strip()]

    episode_no: int | None = None
    topic: str | None = None

    for line in lines[:6]:
        m_ep = re.match(r"^(?:00:00(?::00)?\s*)?(\d{1,4})\s*화[.\s:\-–—]+(.+)$", line)
        if m_ep:
            episode_no = int(m_ep.group(1))
            topic = sanitize_text(m_ep.group(2))
            break
        m_sp = re.match(r"^(?:00:00(?::00)?\s*)?\[특집\]\s*(.+)$", line)
        if m_sp:
            topic = sanitize_text(m_sp.group(1))
            break

    if episode_no is None:
        m_ep_any = re.search(r"(?<!\d)(\d{1,4})\s*화(?:\b|[.\s:\-])", f"{title}\n" + "\n".join(lines[:5]))
        if m_ep_any:
            num = int(m_ep_any.group(1))
            if 1 <= num <= 3000:
                episode_no = num

    broadcast_date = published_at
    m_bdate = re.search(
        r"※\s*(20\d{2})[년.\s/-]+(\d{1,2})[월./\s-]+(\d{1,2})",
        desc,
    )
    if m_bdate:
        try:
            broadcast_date = datetime(
                int(m_bdate.group(1)), int(m_bdate.group(2)), int(m_bdate.group(3))
            ).strftime("%Y-%m-%d")
        except ValueError:
            pass
    else:
        m_title_md = re.search(r"\[(\d{1,2})/(\d{1,2})\s*\([월화수목금토일]\)\]", title)
        if m_title_md and published_at:
            inferred = infer_year_for_month_day(
                published_at, int(m_title_md.group(1)), int(m_title_md.group(2))
            )
            if inferred:
                broadcast_date = inferred

    raw_hashtags = re.findall(r"#([^\s#.,!?/()\[\]]+)", desc)
    hashtags: list[str] = []
    for tag in raw_hashtags:
        t = sanitize_text(tag)
        if t and t not in hashtags:
            hashtags.append(t)

    guest: str | None = None
    for g in KNOWN_GUESTS:
        if g in hashtags:
            guest = g
            break
    if guest is None:
        search_area = f"{title}\n" + "\n".join(lines[-8:])
        for g in KNOWN_GUESTS:
            if g in search_area:
                guest = g
                break

    category = "기타"
    tag_and_guest_text = " ".join(hashtags + ([guest] if guest else []) + ([topic] if topic else []))
    best_cat = "기타"
    best_hits = 0
    for cat, triggers in CATEGORY_RULES.items():
        hits = sum(1 for kw in triggers if kw in tag_and_guest_text)
        if hits > best_hits:
            best_hits = hits
            best_cat = cat
    if best_hits > 0:
        category = best_cat

    exclude_set = set(STOP_TAGS) | set(CATEGORIES)
    if guest:
        exclude_set.add(guest)
    keywords = [tag for tag in hashtags if tag not in exclude_set][:8]

    return {
        "video_id": video["video_id"],
        "episode_no": episode_no,
        "broadcast_date": broadcast_date,
        "published_at": published_at,
        "topic": topic,
        "category": category,
        "guest": guest,
        "keywords": keywords,
        "title": title,
        "duration_sec": video["duration_sec"],
        "view_count": video["view_count"],
        "cbs_title": None,
        "cbs_matched": False,
        "url": video["url"],
        "_hashtags": hashtags,
        "_desc_head": "\n".join(lines[:10])[:600],
    }


# ============================================================
# Gemini 모델 자동 감지 & 예외 보정
# ============================================================
def resolve_gemini_model(api_key: str, preferred: str = "") -> str | None:
    try:
        resp = requests.get(
            "https://generativelanguage.googleapis.com/v1beta/models",
            params={"key": api_key, "pageSize": 100},
            timeout=20,
        )
        if not resp.ok:
            print(f"  ! Gemini 모델 목록 조회 실패 (HTTP {resp.status_code})")
            return None
        models = resp.json().get("models", [])
    except Exception as exc:
        print(f"  ! Gemini 모델 목록 조회 오류: {exc}")
        return None

    usable = [
        m.get("name", "").replace("models/", "").strip()
        for m in models
        if "generateContent" in m.get("supportedGenerationMethods", [])
    ]
    usable = [u for u in usable if u]
    if not usable:
        return None
    if preferred and preferred in usable:
        return preferred

    excluded = ("image", "tts", "audio", "live", "embedding", "robotics", "computer-use", "deep-research")
    candidates = [
        name for name in usable
        if "gemini" in name.lower() and not any(w in name.lower() for w in excluded)
    ]

    def score_model(name: str) -> tuple[int, int, int, str]:
        low = name.lower()
        is_flash = 1 if "flash" in low else 0
        is_stable = 1 if ("preview" not in low and "exp" not in low and "latest" not in low) else 0
        is_non_lite = 1 if "lite" not in low else 0
        ver_match = re.search(r"gemini-(\d+)(?:\.(\d+))?", low)
        ver_num = int(ver_match.group(1)) * 10 + int(ver_match.group(2) or 0) if ver_match else 0
        return (is_flash, is_stable, ver_num * 2 + is_non_lite, name)

    if candidates:
        candidates.sort(key=score_model, reverse=True)
        return candidates[0]
    return usable[0]


def enrich_new_with_gemini(new_episodes: list[dict[str, Any]], api_key: str | None) -> int:
    targets = [
        ep for ep in new_episodes
        if (not ep["topic"]) or (ep["category"] == "기타") or (not ep["guest"])
    ]
    if not targets or not api_key:
        return 0

    model = resolve_gemini_model(api_key, PREFERRED_GEMINI_MODEL)
    if not model:
        return 0

    print(f"  - 신규 본편 중 {len(targets)}건 Gemini 보정 실행 (모델: {model})...")
    payload = [
        {
            "video_id": ep["video_id"],
            "title": ep["title"],
            "hashtags": ep["_hashtags"],
            "desc_head": ep["_desc_head"],
            "current_topic": ep["topic"],
            "current_guest": ep["guest"],
        }
        for ep in targets
    ]

    prompt = (
        "너는 CBS 라디오 '이강민의 잡지사' 아카이브 편집자야.\n"
        "아래 신규 유튜브 방송 목록을 보고 각 영상마다 다음 JSON 배열을 정확히 반환해.\n"
        "규칙:\n"
        "1. topic: 간결한 핵심 주제명 (3~18자 내외).\n"
        f"2. category: 다음 9개 중 하나만 선택: {', '.join(CATEGORIES)}.\n"
        "3. guest: 출연진 이름. 확실치 않으면 null.\n"
        "4. keywords: 검색용 핵심 키워드 3~5개 배열 (출연진 이름·프로그램명 제외).\n"
        "5. 입력에 있는 video_id를 그대로 유지해.\n\n"
        "입력 데이터:\n"
        + json.dumps(payload, ensure_ascii=False)
    )

    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.1,
            "responseMimeType": "application/json",
            "responseSchema": {
                "type": "ARRAY",
                "items": {
                    "type": "OBJECT",
                    "properties": {
                        "video_id": {"type": "STRING"},
                        "topic": {"type": "STRING"},
                        "category": {"type": "STRING", "enum": CATEGORIES},
                        "guest": {"type": "STRING", "nullable": True},
                        "keywords": {"type": "ARRAY", "items": {"type": "STRING"}},
                    },
                    "required": ["video_id", "topic", "category", "keywords"],
                },
            },
        },
    }

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    for attempt in range(1, 4):
        try:
            resp = requests.post(url, params={"key": api_key}, json=body, timeout=60)
            if resp.status_code in (400, 401, 403, 404):
                print(f"  ! Gemini API 오류 (HTTP {resp.status_code}) -> 정규식 결과만 사용합니다.")
                return 0
            if resp.status_code in (429, 500, 503):
                time.sleep(5 * attempt)
                continue
            resp.raise_for_status()
            text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
            results = json.loads(text)
            if not isinstance(results, list):
                return 0

            ep_map = {ep["video_id"]: ep for ep in new_episodes}
            updated = 0
            for res in results:
                vid = res.get("video_id")
                if vid not in ep_map:
                    continue
                ep = ep_map[vid]
                if not ep["topic"] and res.get("topic"):
                    ep["topic"] = sanitize_text(res["topic"])
                if ep["category"] == "기타" and res.get("category") in CATEGORIES:
                    ep["category"] = res["category"]
                if not ep["guest"] and res.get("guest"):
                    ep["guest"] = sanitize_text(res["guest"])
                if len(ep["keywords"]) < 2 and res.get("keywords"):
                    merged = list(dict.fromkeys(ep["keywords"] + [sanitize_text(k) for k in res["keywords"] if k]))
                    ep["keywords"] = merged[:8]
                updated += 1
            return updated
        except Exception as exc:
            print(f"  ! Gemini 호출 오류({attempt}/3): {exc}")
            time.sleep(4 * attempt)
    return 0


# ============================================================
# 수동 보정(overrides.json) 병합
# ============================================================
def apply_overrides(episodes: list[dict[str, Any]]) -> int:
    if not OVERRIDES_PATH.exists():
        return 0
    try:
        with OVERRIDES_PATH.open("r", encoding="utf-8") as f:
            overrides = json.load(f)
    except Exception as exc:
        print(f"  ! overrides.json 읽기 오류: {exc}")
        return 0
    if not isinstance(overrides, dict):
        return 0

    changed = 0
    for ep in episodes:
        patch = overrides.get(ep["video_id"])
        if isinstance(patch, dict):
            for k, v in patch.items():
                if ep.get(k) != v:
                    ep[k] = v
                    changed += 1
    return changed


# ============================================================
# 메인 실행
# ============================================================
def main() -> None:
    parser = argparse.ArgumentParser(description="이강민의 잡지사 신규 본편 증분 동기화")
    parser.add_argument("--refresh-views", action="store_true", help="신규 영상이 없어도 최근 30일 조회수 갱신")
    parser.add_argument("--force", action="store_true", help="변경 사항이 없어도 updated_at 갱신 후 저장")
    args = parser.parse_args()

    youtube_api_key = os.getenv("YOUTUBE_API_KEY", "").strip()
    gemini_api_key = os.getenv("GEMINI_API_KEY", "").strip() or None

    if not youtube_api_key:
        print("오류: YOUTUBE_API_KEY 환경변수가 설정되지 않았습니다.", file=sys.stderr)
        sys.exit(1)

    if not EPISODES_PATH.exists():
        print(f"오류: 기존 {EPISODES_PATH} 파일이 없습니다. 먼저 build_archive.py로 초기 데이터를 생성해 주세요.", file=sys.stderr)
        sys.exit(1)

    with EPISODES_PATH.open("r", encoding="utf-8") as f:
        master = json.load(f)

    episodes: list[dict[str, Any]] = master.get("episodes", [])
    before_snapshot = json.dumps(episodes, ensure_ascii=False, sort_keys=True)
    existing_ids = {ep["video_id"] for ep in episodes if ep.get("video_id")}

    print(f"[1/4] 기존 아카이브 로드 완료: {len(episodes)}편")

    top_ids = fetch_top_playlist_ids(PLAYLIST_ID, youtube_api_key, TOP_CHECK_COUNT)
    candidate_ids = [vid for vid in top_ids if vid not in existing_ids]
    print(f"[2/4] 최상단 {len(top_ids)}개 중 미등록 영상 {len(candidate_ids)}개 발견")

    added_episodes: list[dict[str, Any]] = []
    skipped_shorts = 0

    if candidate_ids:
        raw_details = fetch_videos_detail(candidate_ids, youtube_api_key)
        for v in raw_details:
            combined_lower = f"{v['title']} {v['description']}".lower()
            if v["duration_sec"] <= SHORTS_MAX_SEC or "#shorts" in combined_lower or "#쇼츠" in combined_lower:
                skipped_shorts += 1
                continue
            added_episodes.append(parse_youtube_regex(v))

        if added_episodes:
            enrich_new_with_gemini(added_episodes, gemini_api_key)
            for ep in added_episodes:
                ep.pop("_hashtags", None)
                ep.pop("_desc_head", None)
                if not ep["topic"]:
                    ep["topic"] = re.sub(r"^\[[^\]]+\]\s*", "", ep["title"])[:35].strip()
                print(f"  + 신규 추가: [{ep['broadcast_date']}] {ep['episode_no'] or '-'}화 | {ep['topic']} ({ep['guest'] or '미상'} / {ep['category']})")
            episodes = added_episodes + episodes

    views_updated = 0
    if added_episodes or args.refresh_views:
        print(f"[3/4] 최근 {RECENT_VIEW_REFRESH_DAYS}일 방송분 조회수 최신화 중...")
        views_updated = refresh_recent_views(episodes, youtube_api_key, RECENT_VIEW_REFRESH_DAYS)
    else:
        print("[3/4] 신규 본편 없음 -> 조회수 갱신 생략 (불필요한 커밋 방지)")

    override_changes = apply_overrides(episodes)

    episodes.sort(
        key=lambda x: (x.get("broadcast_date") or "", x.get("episode_no") or 0),
        reverse=True,
    )

    after_snapshot = json.dumps(episodes, ensure_ascii=False, sort_keys=True)
    has_changes = (before_snapshot != after_snapshot) or args.force

    if not has_changes:
        print("[4/4] 변경 사항이 없어 episodes.json을 그대로 유지합니다.")
        return

    output = {
        "updated_at": datetime.now(KST).isoformat(timespec="seconds"),
        "total_count": len(episodes),
        "episodes": episodes,
    }
    safe_json_dump(EPISODES_PATH, output)
    print(f"[4/4] 저장 완료! (신규 {len(added_episodes)}편 추가, 쇼츠 제외 {skipped_shorts}편, 조회수 갱신 {views_updated}편, 수동 보정 {override_changes}건)")


if __name__ == "__main__":
    main()
