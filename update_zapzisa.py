import json
import os
import re
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta

API_KEY = os.environ.get("YT_API_KEY", "").strip()
CHANNELS_PATH = "channels.json"
ANALYTICS_PATH = "analytics.json"
KST = timezone(timedelta(hours=9))

SHORTS_RE = re.compile(r"(#shorts|쇼츠|숏츠|teaser|티저|예고편)", re.IGNORECASE)

KOREAN_SURNAMES = set(
    "김이박최정강조윤장임한오서신권황안송전홍류유고문양손배백허남심노하곽성차주우구민진나지엄채원천방공현함변염여추도소석선설마길연위표명기반라왕금옥육인맹제모탁국어은편용예경봉사부가복태목형계피두감음빈동온호범좌팽승간상시갈단견당화창"
)

EXPERT_ROLES = (
    r"교수|박사|작가|연구원|연구위원|선임연구원|책임연구원|소장|부소장|원장|부원장|관장|부관장|"
    r"과학자|물리학자|천문학자|생물학자|뇌과학자|역사학자|인문학자|고고학자|경제학자|사회학자|철학자|심리학자|수학자|화학자|"
    r"건축가|변호사|의사|전문의|한의사|약사|수의사|큐레이터|평론가|칼럼니스트|기자|편집장|대표|위원장|위원|강사|감독|PD|피디|선생님|선생"
)

NAME_ROLE_RE = re.compile(
    rf"(?<![가-힣])([가-힣]{{2,4}})(?:\s+(?:전|현|前|現))?(?:\s+[가-힣A-Za-z0-9·]+){{0,3}}?\s+(?:{EXPERT_ROLES})(?![가-힣])"
)
NAME_DIRECT_ROLE_RE = re.compile(
    rf"(?<![가-힣])([가-힣]{{2,4}})\s*(?:{EXPERT_ROLES})(?![가-힣])"
)

KNOWN_EXPERTS = {
    "궤도", "김상욱", "곽재식", "이정모", "박문호", "김범준", "이명현", "심채경", "장동선", "정재승",
    "유현준", "임용한", "썬킴", "심용환", "이익주", "신병주", "박현도", "김지윤", "조승연", "최재천",
    "김경일", "오은영", "이호선", "정희원", "남궁인", "김태훈", "이동진", "김영하", "유시민", "김누리",
    "한문철", "이수정", "표창원", "권일용", "박지선", "김복준", "이독실", "항성", "약", "김응빈", "이대한",
    "송기원", "장대익", "황농문", "박정호", "김광석", "오건영", "슈카", "전병서", "성태윤", "김태유",
}

HOST_AND_NOISE_NAMES = {
    "이강민", "한석준", "데프콘", "이대호", "정영진", "김정훈",
    "우리", "모두", "한국", "미국", "중국", "일본", "세계", "지구", "우주", "인류", "인간", "역사", "과학",
    "교양", "지식", "특집", "오늘", "내일", "어제", "이번", "지난", "최근", "현재", "사람", "여러분", "구독자",
    "시청자", "청취자", "진행자", "제작진", "편집자", "작가님", "선생님", "교수님", "박사님", "전문가",
    "연구진", "과학계", "학계", "인류사", "세계사", "한국사", "현대사", "고대사", "조선사", "중세사",
    "물리학", "천문학", "생물학", "뇌과학", "인문학", "심리학", "경제학", "철학자", "과학자", "역사학",
    "잡지사", "보다", "세바시", "안될과학", "과학드림", "사물궁이", "지식한입", "교양만두", "셜록현준",
}

NON_NAME_SUFFIXES = (
    "학", "사", "론", "법", "권", "당", "대", "부", "청", "원", "위", "국", "실", "회", "단", "팀", "소", "관",
    "계", "층", "형", "식", "성", "력", "률", "도", "시", "군", "구", "동", "면", "읍", "국", "주", "산", "강",
    "일보", "신문", "방송", "뉴스", "라디오", "유튜브", "채널", "TV", "tv", "스튜디오", "시리즈", "특집",
)

GENERIC_TAGS = {
    "구독", "좋아요", "알림설정", "풀영상", "풀버전", "라이브", "생방송", "다시보기", "하이라이트", "클립",
    "유튜브", "라디오", "시사", "뉴스", "교양", "지식", "인문", "과학", "역사", "다큐", "다큐멘터리", "인터뷰",
    "토크", "강연", "강의", "특강", "해설", "요약", "정리", "추천", "공부", "상식", "잡학", "흥미", "재미",
    "이강민의잡지사", "잡지사", "zapzisa", "cbszapzisa", "이강민", "cbs", "cbs라디오", "표준fm", "ebs", "ebs교양", "취미는과학",
    "보다", "boda", "지식인사이드", "세바시", "세바시강연", "sebasi", "이과학저과학", "안될과학", "궤도",
    "과학드림", "1분과학", "역사를보다", "썬킴", "썬킴의거침없는세계사", "교양만두", "셜록현준", "유현준",
    "김지윤", "김지윤의지식play", "사물궁이", "사물궁이잡학지식", "지식한입", "달리", "dali",
    "shorts", "쇼츠", "숏츠", "youtube", "korean", "korea", "한국", "대한민국", "세계", "인류", "사람", "이유", "비밀", "진실",
    "충격", "놀라운", "미스터리", "스토리", "이야기", "알고보면", "진짜", "정말", "최초", "최고", "역대급", "레전드",
    "1부", "2부", "3부", "ep", "full", "live", "am", "fm", "radio", "98.1", "95.9", "97.3",
}

TOPIC_STOPWORDS = GENERIC_TAGS | {
    "어떻게", "무엇", "왜", "언제", "어디", "누구", "얼마나", "때문", "대한", "관련", "통해", "위해", "따른",
    "있는", "없는", "하는", "되는", "했다", "한다", "모든", "가장", "제일", "바로", "지금", "오늘", "최근",
    "우리", "인간", "세상", "지구", "미래", "과거", "현재", "시대", "시간", "공간", "방법", "원리", "구조",
    "차이", "비교", "분석", "설명", "공개", "발견", "등장", "시작", "끝", "변화", "문제", "해결", "정체",
    "교수", "박사", "작가", "연구원", "소장", "전문가", "선생님", "강연", "인터뷰", "토론", "대담", "출연",
    "영상", "시청", "구독자", "댓글", "질문", "답변", "편", "회", "화", "총정리", "모음", "합본", "몰아보기",
}

PARTICLE_RE = re.compile(r"(으로|에서|에게|한테|까지|부터|보다|처럼|마저|조차|이나|이라|에는|에도|과는|와는|은|는|이|가|을|를|의|에|로|과|와|도|만)$")
CHANNEL_SUFFIX_RE = re.compile(r"(라디오|radio|표준fm|방송국|tv$|채널$|공식$|official$|잡지사$|강연$)", re.IGNORECASE)
QUESTION_COMMENT_RE = re.compile(
    r"(다뤄\s*주|다루어\s*주|알려\s*주|설명해\s*주|궁금합|궁금해|궁금한데|궁금해요|궁금합니다|"
    r"다음엔|다음에는|다음\s*편|후속\s*편|2탄|특집으로|주제로|소재로|섭외해|초대해|모셔\s*주|"
    r"어떻게\s*되|왜\s*그런|무슨\s*이유|\?)",
    re.IGNORECASE,
)
SPAM_COMMENT_RE = re.compile(r"(https?://|www\.|카톡|오픈채팅|리딩방|무료\s*상담|투자\s*추천|수익률|텔레그램)", re.IGNORECASE)

# 12개월 한국 지식·교양 시의성 기획 달력 (잡지사 재가공 매칭 + 기획 캘린더 공용)
EDITORIAL_CALENDAR = [
    {"id": "cal-0101", "mmdd": "01-01", "title": "새해 · 신년 & 시간/달력의 역사", "cat": "시즌·인문", "keywords": ["새해", "신년", "달력", "시간", "역법", "나이", "목표", "습관", "루틴", "뇌과학"]},
    {"id": "cal-0105", "mmdd": "01-05", "title": "소한 · 대한 (혹한기·겨울 과학·기후)", "cat": "절기·과학", "keywords": ["겨울", "추위", "한파", "빙하기", "눈", "얼음", "남극", "북극", "기후", "온돌", "난방"]},
    {"id": "cal-0120", "mmdd": "01-20", "title": "설날 · 명절 (가족·음식사·전통 풍속)", "cat": "명절·역사", "keywords": ["설날", "명절", "떡국", "차례", "가족", "성씨", "족보", "한복", "세배", "음력", "전통"]},
    {"id": "cal-0204", "mmdd": "02-04", "title": "입춘 · 정월대보름 (달·천문·세시풍속)", "cat": "절기·우주", "keywords": ["입춘", "보름달", "달", "달탐사", "아르테미스", "천문", "조수", "밀물", "풍속", "민속"]},
    {"id": "cal-0214", "mmdd": "02-14", "title": "발렌타인 · 사랑과 도파민 (심리·뇌과학)", "cat": "문화·심리", "keywords": ["사랑", "연애", "초콜릿", "도파민", "호르몬", "뇌", "심리", "관계", "결혼", "감정"]},
    {"id": "cal-0301", "mmdd": "03-01", "title": "3·1절 (독립운동·근현대사)", "cat": "역사·기념일", "keywords": ["삼일절", "독립", "독립운동", "일제", "광복", "근현대사", "대한민국", "임시정부", "안중근", "유관순"]},
    {"id": "cal-0314", "mmdd": "03-14", "title": "파이데이(3.14) · 아인슈타인 탄생일 (수학·물리)", "cat": "과학·수학", "keywords": ["파이", "수학", "아인슈타인", "상대성", "물리", "양자", "우주", "공식", "숫자", "확률"]},
    {"id": "cal-0320", "mmdd": "03-20", "title": "춘분 · 봄·꽃가루·생태 (생물·식물)", "cat": "절기·생물", "keywords": ["봄", "춘분", "벚꽃", "식물", "꽃", "알레르기", "미세먼지", "황사", "곤충", "꿀벌", "생태"]},
    {"id": "cal-0405", "mmdd": "04-05", "title": "식목일 · 지구의 날(4.22) (환경·기후·숲)", "cat": "환경·과학", "keywords": ["나무", "숲", "식물", "지구", "기후변화", "온난화", "탄소", "에너지", "환경", "멸종"]},
    {"id": "cal-0421", "mmdd": "04-21", "title": "과학의 날 · 누리호/우주 개발", "cat": "과학·우주", "keywords": ["과학", "우주", "로켓", "인공위성", "화성", "블랙홀", "외계인", "AI", "인공지능", "반도체", "로봇"]},
    {"id": "cal-0505", "mmdd": "05-05", "title": "가정의 달 (어린이·교육·세대·뇌발달)", "cat": "사회·인문", "keywords": ["어린이", "교육", "부모", "세대", "MZ", "가족", "출산", "인구", "저출산", "초고령", "수명", "노화"]},
    {"id": "cal-0515", "mmdd": "05-15", "title": "세종대왕 나신 날 · 스승의 날 (한글·조선사)", "cat": "역사·인문", "keywords": ["세종", "한글", "조선", "왕", "역사", "훈민정음", "언어", "문자", "도서관", "책"]},
    {"id": "cal-0606", "mmdd": "06-06", "title": "현충일 · 6·25 (전쟁사·밀리터리·지정학)", "cat": "역사·지정학", "keywords": ["전쟁", "한국전쟁", "세계대전", "군사", "무기", "지정학", "냉전", "미국", "중국", "러시아", "안보"]},
    {"id": "cal-0621", "mmdd": "06-21", "title": "하지 · 장마철 (기상·태풍·전염병·건강)", "cat": "절기·과학", "keywords": ["여름", "장마", "태풍", "폭염", "날씨", "기상", "모기", "바이러스", "전염병", "수면", "땀"]},
    {"id": "cal-0720", "mmdd": "07-20", "title": "아폴로 11호 달 착륙 기념일 · 휴가철 여행사", "cat": "우주·문화", "keywords": ["달착륙", "아폴로", "우주", "NASA", "항공", "비행기", "여행", "바다", "심해", "상어", "해양"]},
    {"id": "cal-0815", "mmdd": "08-15", "title": "광복절 · 납량/미스터리 시즌", "cat": "역사·미스터리", "keywords": ["광복", "현대사", "미스터리", "공포", "귀신", "심령", "뇌착각", "착시", "범죄", "프로파일링", "법의학"]},
    {"id": "cal-0922", "mmdd": "09-22", "title": "추분 · 추석 시즌 (음식 인문학·고전)", "cat": "명절·문화", "keywords": ["추석", "가을", "음식", "요리", "발효", "술", "와인", "커피", "차", "식량", "농업"]},
    {"id": "cal-1003", "mmdd": "10-03", "title": "개천절 · 한글날 (고대사·신화·언어학)", "cat": "역사·언어", "keywords": ["고조선", "신화", "고대사", "삼국시대", "고구려", "백제", "신라", "한글", "언어", "고고학", "유물"]},
    {"id": "cal-1010", "mmdd": "10-10", "title": "노벨상 발표 주간 (물리·화학·생리의학·문학)", "cat": "과학·문학", "keywords": ["노벨상", "물리학", "화학", "유전자", "DNA", "의학", "암", "치료", "문학", "소설", "경제학"]},
    {"id": "cal-1114", "mmdd": "11-14", "title": "수능 · 시험과 기억의 뇌과학 (공부·집중력)", "cat": "심리·교육", "keywords": ["수능", "시험", "기억", "공부", "집중력", "도파민", "중독", "스마트폰", "알고리즘", "ADHD", "독서"]},
    {"id": "cal-1221", "mmdd": "12-21", "title": "동지 · 연말 결산 & 크리스마스 (종교·미술·내년 전망)", "cat": "절기·문화", "keywords": ["동지", "크리스마스", "연말", "결산", "전망", "2027", "트렌드", "미술", "음악", "영화", "종교", "성탄"]},
]


def api_get(url):
    with urllib.request.urlopen(url, timeout=20) as res:
        return json.loads(res.read().decode("utf-8"))


def sanitize_utf8(obj):
    if isinstance(obj, str):
        return obj.encode("utf-8", "replace").decode("utf-8")
    if isinstance(obj, list):
        return [sanitize_utf8(x) for x in obj]
    if isinstance(obj, dict):
        return {k: sanitize_utf8(v) for k, v in obj.items()}
    return obj


def parse_iso_duration_sec(iso):
    if not iso or iso in ("P0D", "PT0S"):
        return 0
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso)
    if not m:
        return 0
    return int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + int(m.group(3) or 0)


def format_duration(sec):
    if sec <= 0:
        return "0:00"
    h = sec // 3600
    m = (sec % 3600) // 60
    s = sec % 60
    return f"{h}:{m:02d}:{s:02d}" if h > 0 else f"{m}:{s:02d}"


def get_video_kst_date(v):
    iso = (v.get("snippet") or {}).get("publishedAt") or ""
    if not iso:
        return datetime.now(KST).strftime("%Y-%m-%d")
    dt = datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(KST)
    return dt.strftime("%Y-%m-%d")


def is_noise_term(raw):
    compact = re.sub(r"\s+", "", str(raw or "")).lower()
    if not compact or len(compact) < 2:
        return True
    if re.fullmatch(r"[\d.]+(?:mhz|khz|fm|am|부|화|회|탄|년|월|일|위|명|만|억|%)?", compact):
        return True
    if compact in GENERIC_TAGS or compact in TOPIC_STOPWORDS:
        return True
    if CHANNEL_SUFFIX_RE.search(compact):
        return True
    return False


def extract_guests(title, desc, host="", channel_name=""):
    host_names = set(HOST_AND_NOISE_NAMES)
    if host:
        clean_host = re.sub(r"\([^)]*\)", "", host).strip()
        if clean_host:
            host_names.add(clean_host)
    m_ch = re.match(r"^([가-힣]{2,4})의\s+", channel_name or "")
    if m_ch:
        host_names.add(m_ch.group(1))

    full_text = f"{title or ''}\n{(desc or '')[:1200]}"
    found = []
    seen = set()

    def is_valid_guest(tok, allow_two=False):
        t = tok.strip()
        if not t or t in host_names or t in seen:
            return False
        if t in KNOWN_EXPERTS:
            return True
        if not re.fullmatch(r"[가-힣]{2,4}", t):
            return False
        if len(t) == 2 and not allow_two:
            return False
        if t in TOPIC_STOPWORDS or t in GENERIC_TAGS:
            return False
        if len(t) >= 3 and any(t.endswith(suf) for suf in NON_NAME_SUFFIXES):
            return False
        if t[0] not in KOREAN_SURNAMES:
            return False
        return True

    def add_guest(n, allow_two=False):
        if is_valid_guest(n, allow_two=allow_two):
            seen.add(n)
            found.append(n)

    # 1) Known expert direct hits in title/description
    for exp in KNOWN_EXPERTS:
        if exp not in host_names and exp in full_text:
            add_guest(exp, allow_two=True)

    # 2) Name + Role patterns (e.g., 김상욱 경희대 물리학과 교수, 곽재식 작가)
    for m in NAME_ROLE_RE.finditer(full_text):
        add_guest(m.group(1), allow_two=False)
    for m in NAME_DIRECT_ROLE_RE.finditer(full_text):
        add_guest(m.group(1), allow_two=False)

    # 3) Parenthesized/bracketed cast like (김상욱·곽재식) or [출연: 유현준]
    for grp in re.findall(r"[\(\[]([^()\[\]]{2,50})[\)\]]", title or ""):
        if re.search(r"\d{1,2}:\d{2}", grp):
            continue
        for part in re.split(r"[·•ㆍ,&/|]|(?<=[가-힣])\s*[Xx×]\s*(?=[가-힣])", grp):
            p = part.strip()
            m_plain = re.fullmatch(r"([가-힣]{3})", p)
            if m_plain:
                add_guest(m_plain.group(1), allow_two=False)

    for line in (desc or "").splitlines()[:25]:
        m_lbl = re.search(r"(?:출연진?|게스트|초대석|강연자|연사|패널|인터뷰이)\s*[:：\-]\s*(.+)$", line)
        if m_lbl:
            for part in re.split(r"[·•ㆍ,&/]", m_lbl.group(1)):
                p = re.sub(r"\([^)]*\)", "", part).strip()
                tok = p.split()[0] if p.split() else ""
                add_guest(tok, allow_two=False)

    return found[:8]


def extract_hashtags_and_tags(title, desc, api_tags=None, channel_name=""):
    ch_compact = re.sub(r"\s+", "", channel_name or "").lower()
    hashtags = []
    seen_h = set()
    for m in re.findall(r"#([가-힣A-Za-z0-9_]{2,20})", f"{desc or ''}\n{title or ''}"):
        t = m.strip()
        tl = t.lower()
        if tl == ch_compact or is_noise_term(t) or tl in seen_h:
            continue
        seen_h.add(tl)
        hashtags.append(t)
        if len(hashtags) >= 8:
            break

    yt_tags = []
    seen_y = set()
    for raw in (api_tags or []):
        t = re.sub(r"^#+", "", str(raw or "").strip())
        t = re.sub(r"\s+", " ", t).strip()
        if not t or len(t) < 2 or len(t) > 22:
            continue
        compact = re.sub(r"\s+", "", t).lower()
        if compact == ch_compact or is_noise_term(t) or compact in seen_y:
            continue
        seen_y.add(compact)
        yt_tags.append(t)
        if len(yt_tags) >= 12:
            break

    return hashtags, yt_tags


def extract_topic_keywords(title, hashtags, yt_tags, guests=None, channel_name=""):
    guest_set = set(guests or [])
    ch_compact = re.sub(r"\s+", "", channel_name or "").lower()
    out = []
    seen = set()

    def add_kw(raw):
        w = re.sub(r"^#+", "", str(raw or "").strip())
        w = re.sub(r"[^가-힣A-Za-z0-9]", "", w)
        if len(w) < 2 or len(w) > 14:
            return
        if len(w) >= 3 and re.fullmatch(r"[가-힣]+", w):
            st = PARTICLE_RE.sub("", w)
            if len(st) >= 2:
                w = st
        wl = w.lower()
        if w in guest_set or wl == ch_compact or is_noise_term(w):
            return
        if ch_compact and len(wl) >= 3 and wl in ch_compact:
            return
        if wl not in seen:
            seen.add(wl)
            out.append(w)

    # 1) Title first (strip brackets)
    clean_t = re.sub(r"\([^)]{1,45}\)", " ", title or "")
    clean_t = re.sub(r"\[[^\]]{1,35}\]", " ", clean_t)
    for tok in re.findall(r"[가-힣]{2,10}|[A-Za-z]{2,8}\d*", clean_t):
        add_kw(tok)

    # 2) Hashtags & YT tags
    for h in (hashtags or []):
        add_kw(h)
    for y in (yt_tags or []):
        if len(re.sub(r"\s+", "", str(y))) <= 12:
            add_kw(y)

    return out[:14]


def resolve_channel_ids(channels):
    """Resolve missing UC... channelIds once (1 unit via forHandle, fallback to search.list),
    and batch-refresh thumbnails & subscriber counts for all channels (1 unit total).
    """
    for ch in channels:
        cid = (ch.get("channelId") or "").strip()
        if cid.startswith("UC"):
            continue

        resolved = None
        handles_to_try = []
        primary_handle = (ch.get("handle") or "").strip().lstrip("@")
        if primary_handle:
            handles_to_try.append(primary_handle)
        for fh in (ch.get("fallbackHandles") or []):
            fh_clean = str(fh or "").strip().lstrip("@")
            if fh_clean and fh_clean not in handles_to_try:
                handles_to_try.append(fh_clean)
        for handle in handles_to_try:
            try:
                q = urllib.parse.urlencode({"part": "snippet,statistics", "forHandle": handle, "key": API_KEY})
                data = api_get(f"https://www.googleapis.com/youtube/v3/channels?{q}")
                if data.get("items"):
                    resolved = data["items"][0]
                    break
            except Exception:
                pass

        if not resolved:
            q_str = (ch.get("searchQuery") or ch.get("name") or "").strip()
            if q_str:
                try:
                    sq = urllib.parse.urlencode({
                        "part": "snippet",
                        "type": "channel",
                        "maxResults": 3,
                        "q": q_str,
                        "regionCode": "KR",
                        "relevanceLanguage": "ko",
                        "key": API_KEY,
                    })
                    sdata = api_get(f"https://www.googleapis.com/youtube/v3/search?{sq}")
                    s_items = sdata.get("items") or []
                    if s_items:
                        best_cid = (s_items[0].get("id") or {}).get("channelId")
                        if best_cid:
                            cq = urllib.parse.urlencode({"part": "snippet,statistics", "id": best_cid, "key": API_KEY})
                            cdata = api_get(f"https://www.googleapis.com/youtube/v3/channels?{cq}")
                            if cdata.get("items"):
                                resolved = cdata["items"][0]
                except Exception:
                    pass

        if resolved:
            ch["channelId"] = resolved["id"]
            sn = resolved.get("snippet") or {}
            st = resolved.get("statistics") or {}
            ch["channelUrl"] = f"https://www.youtube.com/channel/{resolved['id']}"
            thumb = ((sn.get("thumbnails") or {}).get("medium") or (sn.get("thumbnails") or {}).get("default") or {}).get("url") or ""
            if thumb:
                ch["thumbnail"] = thumb
            if not st.get("hiddenSubscriberCount"):
                try:
                    ch["subscriberCount"] = int(st.get("subscriberCount") or 0)
                except Exception:
                    pass

    # Batch refresh metadata (thumbnail & subscriberCount) for all resolved channels in 1 unit
    all_cids = list(dict.fromkeys([c["channelId"] for c in channels if str(c.get("channelId") or "").startswith("UC")]))
    for start in range(0, len(all_cids), 50):
        batch = all_cids[start:start + 50]
        try:
            cq = urllib.parse.urlencode({"part": "snippet,statistics", "id": ",".join(batch), "key": API_KEY})
            cdata = api_get(f"https://www.googleapis.com/youtube/v3/channels?{cq}")
            cmap = {it["id"]: it for it in (cdata.get("items") or [])}
            for ch in channels:
                meta = cmap.get(ch.get("channelId"))
                if not meta:
                    continue
                sn = meta.get("snippet") or {}
                st = meta.get("statistics") or {}
                thumb = ((sn.get("thumbnails") or {}).get("medium") or (sn.get("thumbnails") or {}).get("default") or {}).get("url") or ""
                if thumb:
                    ch["thumbnail"] = thumb
                if not st.get("hiddenSubscriberCount"):
                    try:
                        ch["subscriberCount"] = int(st.get("subscriberCount") or 0)
                    except Exception:
                        pass
                if not ch.get("channelUrl"):
                    ch["channelUrl"] = f"https://www.youtube.com/channel/{meta['id']}"
        except Exception:
            pass


def fetch_videos_by_ids(video_ids, cache_by_id):
    need = [vid for vid in dict.fromkeys(video_ids) if vid and vid not in cache_by_id]
    for start in range(0, len(need), 50):
        batch = need[start:start + 50]
        vq = urllib.parse.urlencode({
            "part": "snippet,contentDetails,statistics",
            "id": ",".join(batch),
            "key": API_KEY,
        })
        try:
            v_data = api_get(f"https://www.googleapis.com/youtube/v3/videos?{vq}")
            for item in v_data.get("items") or []:
                cache_by_id[item["id"]] = item
        except Exception:
            pass
    return {vid: cache_by_id[vid] for vid in video_ids if vid in cache_by_id}


def fetch_uploads_videos(channel_id, vid_cache, pl_cache, max_pages=1):
    if not channel_id or not channel_id.startswith("UC"):
        return []
    pid = "UU" + channel_id[2:]
    cache_key = (pid, max_pages)
    if cache_key in pl_cache:
        return pl_cache[cache_key]

    vids = []
    page_token = ""
    for _ in range(max_pages):
        params = {
            "part": "contentDetails",
            "maxResults": 50,
            "playlistId": pid,
            "key": API_KEY,
        }
        if page_token:
            params["pageToken"] = page_token
        q = urllib.parse.urlencode(params)
        try:
            pl_data = api_get(f"https://www.googleapis.com/youtube/v3/playlistItems?{q}")
        except Exception:
            break
        for it in pl_data.get("items") or []:
            vid = (it.get("contentDetails") or {}).get("videoId")
            if vid and vid not in vids:
                vids.append(vid)
        page_token = pl_data.get("nextPageToken") or ""
        if not page_token:
            break

    if not vids:
        pl_cache[cache_key] = []
        return []

    vmap = fetch_videos_by_ids(vids, vid_cache)
    items = sorted(
        vmap.values(),
        key=lambda v: (v.get("snippet") or {}).get("publishedAt") or "",
        reverse=True,
    )
    pl_cache[cache_key] = items
    return items


def fetch_question_comments(video_id, max_items=3):
    if not video_id:
        return []
    q = urllib.parse.urlencode({
        "part": "snippet",
        "videoId": video_id,
        "order": "relevance",
        "maxResults": 20,
        "textFormat": "plainText",
        "key": API_KEY,
    })
    try:
        data = api_get(f"https://www.googleapis.com/youtube/v3/commentThreads?{q}")
    except Exception:
        return []

    questions = []
    seen = set()
    for item in data.get("items") or []:
        top = ((item.get("snippet") or {}).get("topLevelComment") or {}).get("snippet") or {}
        raw = (top.get("textDisplay") or "").strip()
        if not raw or SPAM_COMMENT_RE.search(raw):
            continue
        clean = re.sub(r"\s+", " ", raw).strip()
        if len(clean) < 12 or len(clean) > 220:
            continue
        if not QUESTION_COMMENT_RE.search(clean):
            continue
        key = clean[:32]
        if key in seen:
            continue
        seen.add(key)
        author = (top.get("authorDisplayName") or "시청자").lstrip("@").strip()[:18]
        likes = int(top.get("likeCount") or 0)
        questions.append({
            "author": author,
            "text": clean[:140] + ("…" if len(clean) > 140 else ""),
            "likes": likes,
        })
        if len(questions) >= max_items:
            break
    return questions


def compute_trimmed_baseline(view_counts):
    vals = sorted([int(v) for v in view_counts if int(v) > 0])
    if not vals:
        return 0
    if len(vals) >= 6:
        # Remove top 15% outliers so viral mega-hits don't inflate channel baseline
        cut = max(1, int(len(vals) * 0.15))
        trimmed = vals[:-cut]
        return int(sum(trimmed) / len(trimmed))
    return int(sum(vals) / len(vals))


def get_upcoming_calendar_events(now_dt, days_ahead=45):
    upcoming = []
    year = now_dt.year
    today_date = now_dt.date()
    for ev in EDITORIAL_CALENDAR:
        mm, dd = [int(x) for x in ev["mmdd"].split("-")]
        candidates = []
        for y in (year, year + 1):
            try:
                candidates.append(datetime(y, mm, dd, tzinfo=KST).date())
            except ValueError:
                pass
        best = None
        for d in candidates:
            diff = (d - today_date).days
            if -5 <= diff <= days_ahead:
                best = (diff, d)
                break
        if best is not None:
            diff, d = best
            upcoming.append({
                **ev,
                "date": d.strftime("%Y-%m-%d"),
                "daysUntil": diff,
            })
    upcoming.sort(key=lambda x: x["daysUntil"])
    return upcoming


def discover_rising_knowledge_channels(existing_channels, vid_cache):
    existing_cids = {c.get("channelId") for c in existing_channels if c.get("channelId")}
    existing_names = {re.sub(r"\s+", "", c.get("name") or "").lower() for c in existing_channels}
    published_after = (datetime.now(timezone.utc) - timedelta(days=14)).strftime("%Y-%m-%dT%H:%M:%SZ")

    queries = [
        "과학 역사 지식 교양 인터뷰 OR 해설",
        "우주 뇌과학 세계사 인문 다큐",
    ]
    cand_vids = []
    seen_vids = set()
    for q_text in queries:
        q = urllib.parse.urlencode({
            "part": "snippet",
            "type": "video",
            "q": q_text,
            "order": "viewCount",
            "publishedAfter": published_after,
            "videoDuration": "medium",
            "regionCode": "KR",
            "relevanceLanguage": "ko",
            "maxResults": 25,
            "key": API_KEY,
        })
        try:
            res = api_get(f"https://www.googleapis.com/youtube/v3/search?{q}")
            for it in res.get("items") or []:
                vid = (it.get("id") or {}).get("videoId")
                sn = it.get("snippet") or {}
                cid = sn.get("channelId") or ""
                ctitle = re.sub(r"\s+", "", sn.get("channelTitle") or "").lower()
                if not vid or not cid or vid in seen_vids:
                    continue
                if cid in existing_cids or ctitle in existing_names:
                    continue
                seen_vids.add(vid)
                cand_vids.append(vid)
        except Exception:
            continue

    if not cand_vids:
        return []

    vmap = fetch_videos_by_ids(cand_vids[:50], vid_cache)
    by_ch = {}
    for vid, v in vmap.items():
        sn = v.get("snippet") or {}
        cid = sn.get("channelId") or ""
        if not cid or cid in existing_cids:
            continue
        title = sn.get("title") or ""
        if SHORTS_RE.search(title):
            continue
        sec = parse_iso_duration_sec((v.get("contentDetails") or {}).get("duration"))
        if sec < 180:
            continue
        vc = int((v.get("statistics") or {}).get("viewCount") or 0)
        prev = by_ch.get(cid)
        if not prev or vc > prev["recentVideoViews"]:
            by_ch[cid] = {
                "channelId": cid,
                "channelName": sn.get("channelTitle") or "",
                "recentVideoId": vid,
                "recentVideoTitle": title[:120],
                "recentVideoViews": vc,
                "duration": format_duration(sec),
                "publishedDate": get_video_kst_date(v),
            }

    if not by_ch:
        return []

    cids = list(by_ch.keys())[:50]
    ch_meta = {}
    try:
        cq = urllib.parse.urlencode({"part": "snippet,statistics", "id": ",".join(cids), "key": API_KEY})
        cdata = api_get(f"https://www.googleapis.com/youtube/v3/channels?{cq}")
        for it in cdata.get("items") or []:
            ch_meta[it["id"]] = it
    except Exception:
        pass

    results = []
    for cid, info in by_ch.items():
        meta = ch_meta.get(cid) or {}
        msn = meta.get("snippet") or {}
        mst = meta.get("statistics") or {}
        subs = int(mst.get("subscriberCount") or 0)
        hidden = bool(mst.get("hiddenSubscriberCount"))
        thumb = ((msn.get("thumbnails") or {}).get("medium") or (msn.get("thumbnails") or {}).get("default") or {}).get("url") or ""
        breakout = info["recentVideoViews"] / max(subs, 10000) if subs > 0 else 1.0
        rank_score = info["recentVideoViews"] * (1.0 + min(breakout, 4.0) * 0.4)
        results.append({
            "channelId": cid,
            "channelName": msn.get("title") or info["channelName"],
            "thumbnail": thumb,
            "subscriberCount": 0 if hidden else subs,
            "recentVideoId": info["recentVideoId"],
            "recentVideoTitle": info["recentVideoTitle"],
            "recentVideoViews": info["recentVideoViews"],
            "duration": info["duration"],
            "publishedDate": info["publishedDate"],
            "isBreakout": breakout >= 0.6 and subs > 0,
            "_rankScore": rank_score,
        })
    results.sort(key=lambda x: x["_rankScore"], reverse=True)
    for r in results:
        r.pop("_rankScore", None)
    return results[:6]


def build_analytics(
    archive_map,
    own_archive_map,
    channels,
    now_dt,
    now_iso,
    rising_channels=None,
    last_discovery_at="",
    last_backfill_date="",
):
    d_week = (now_dt - timedelta(days=7)).strftime("%Y-%m-%d")
    d_month = (now_dt - timedelta(days=30)).strftime("%Y-%m-%d")
    d_quarter = (now_dt - timedelta(days=90)).strftime("%Y-%m-%d")
    d_keep_comp = (now_dt - timedelta(days=185)).strftime("%Y-%m-%d")

    # Prune competitor archive to 6 months; keep full own (잡지사) archive up to 300 videos
    kept_comp = {
        vid: rec for vid, rec in archive_map.items()
        if (rec.get("publishedDate") or "") >= d_keep_comp
    }
    own_sorted = sorted(
        own_archive_map.values(),
        key=lambda x: x.get("publishedDate") or "",
        reverse=True,
    )[:300]
    kept_own = {r["videoId"]: r for r in own_sorted if r.get("videoId")}

    comp_recs = list(kept_comp.values())
    own_recs = list(kept_own.values())

    # 1) Channel baselines & Breakout Ratio calculation
    by_ch_views = {}
    for r in comp_recs + own_recs:
        if (r.get("publishedDate") or "") >= d_quarter and int(r.get("viewCount") or 0) > 0:
            by_ch_views.setdefault(r.get("channelKey") or "", []).append(int(r["viewCount"]))

    baselines = {ck: compute_trimmed_baseline(vs) for ck, vs in by_ch_views.items()}
    for r in comp_recs + own_recs:
        base = baselines.get(r.get("channelKey") or "") or 0
        vc = int(r.get("viewCount") or 0)
        r["breakoutRatio"] = round(vc / base, 2) if (base > 0 and vc > 0) else 1.0

    # Sync channel baselines and recentVideos summary onto channels list
    for ch in channels:
        ck = ch.get("id") or ""
        ch["baselineViews"] = baselines.get(ck) or 0
        pool = [r for r in (own_recs if ch.get("isOwnChannel") else comp_recs) if r.get("channelKey") == ck]
        pool.sort(key=lambda x: x.get("publishedDate") or "", reverse=True)
        ch["videoCount"] = len(pool)
        if pool:
            ch["latestVideo"] = pool[0]
            recent_30 = [r for r in pool if (r.get("publishedDate") or "") >= d_month] or pool[:10]
            best_v = max(recent_30, key=lambda x: (float(x.get("breakoutRatio") or 0), int(x.get("viewCount") or 0)))
            ch["bestRecentVideo"] = best_v
            ch["recentVideos"] = [{
                "videoId": r["videoId"],
                "title": r["title"],
                "publishedDate": r["publishedDate"],
                "duration": r["duration"],
                "viewCount": r["viewCount"],
                "breakoutRatio": r["breakoutRatio"],
                "guests": r.get("guests") or [],
            } for r in pool[:8]]

    # 2) Breakout Top 12 (체급 보정 대박 영상 — 최근 30일 경쟁 채널)
    comp_30 = [r for r in comp_recs if (r.get("publishedDate") or "") >= d_month and int(r.get("viewCount") or 0) >= 10000]
    breakout_top = sorted(
        comp_30,
        key=lambda x: (float(x.get("breakoutRatio") or 0), int(x.get("viewCount") or 0)),
        reverse=True,
    )[:12]

    # 3) View TOP 10 (Weekly / Monthly / Quarterly across competitors)
    def make_top10(recs):
        return [{
            "videoId": r["videoId"],
            "channelKey": r["channelKey"],
            "channelName": r["channelName"],
            "category": r.get("category") or "",
            "title": r["title"],
            "publishedDate": r["publishedDate"],
            "duration": r["duration"],
            "viewCount": int(r.get("viewCount") or 0),
            "breakoutRatio": float(r.get("breakoutRatio") or 1.0),
            "guests": r.get("guests") or [],
        } for r in sorted(recs, key=lambda x: int(x.get("viewCount") or 0), reverse=True)[:10]]

    comp_week = [r for r in comp_recs if (r.get("publishedDate") or "") >= d_week]
    comp_month = [r for r in comp_recs if (r.get("publishedDate") or "") >= d_month]
    comp_quarter = [r for r in comp_recs if (r.get("publishedDate") or "") >= d_quarter]

    # 4) Guest Radar (Untapped in 잡지사 vs Trending across competitors)
    own_guests_set = set()
    for r in own_recs:
        for g in (r.get("guests") or []):
            own_guests_set.add(g)

    guest_buckets = {}
    for r in comp_quarter:
        vc = int(r.get("viewCount") or 0)
        br = float(r.get("breakoutRatio") or 1.0)
        ck = r.get("channelKey") or ""
        cname = r.get("channelName") or ""
        for g in (r.get("guests") or []):
            b = guest_buckets.setdefault(g, {
                "name": g,
                "channels": set(),
                "channelNames": set(),
                "videos": [],
                "views": [],
                "breakouts": [],
            })
            b["channels"].add(ck)
            b["channelNames"].add(cname)
            b["videos"].append({
                "videoId": r["videoId"],
                "channelName": cname,
                "title": r["title"],
                "viewCount": vc,
                "breakoutRatio": br,
                "publishedDate": r["publishedDate"],
            })
            if vc > 0:
                b["views"].append(vc)
            b["breakouts"].append(br)

    guest_rows = []
    for b in guest_buckets.values():
        avg_v = int(sum(b["views"]) / len(b["views"])) if b["views"] else 0
        avg_br = round(sum(b["breakouts"]) / len(b["breakouts"]), 2) if b["breakouts"] else 1.0
        best_vid = max(b["videos"], key=lambda x: (x["breakoutRatio"], x["viewCount"]))
        guest_rows.append({
            "name": b["name"],
            "channelCount": len(b["channels"]),
            "channelNames": sorted(list(b["channelNames"]))[:4],
            "videoCount": len(b["videos"]),
            "avgViews": avg_v,
            "avgBreakout": avg_br,
            "inJabjisa": b["name"] in own_guests_set,
            "bestVideo": best_vid,
        })

    untapped_guests = sorted(
        [g for g in guest_rows if not g["inJabjisa"] and g["avgViews"] >= 20000],
        key=lambda x: (x["avgBreakout"] >= 1.5, x["channelCount"], x["avgBreakout"], x["avgViews"]),
        reverse=True,
    )[:10]

    trending_guests = sorted(
        [g for g in guest_rows if g["channelCount"] >= 2 or g["videoCount"] >= 2],
        key=lambda x: (x["channelCount"], x["videoCount"], x["avgBreakout"]),
        reverse=True,
    )[:10]

    # 5) High-Performing Topics (1 primary topic per video, cross-channel priority, breakout-weighted)
    kw_ch_freq = {}
    for r in comp_month:
        ck = r.get("channelKey") or ""
        for k in set(r.get("keywords") or []):
            if not is_noise_term(k):
                kw_ch_freq.setdefault(k.lower(), set()).add(ck)

    primary_buckets = {}
    for r in comp_month:
        clean_t = re.sub(r"\([^)]{1,45}\)", " ", r.get("title") or "")
        clean_t = re.sub(r"\[[^\]]{1,35}\]", " ", clean_t)
        cands = []
        for idx_k, k in enumerate(r.get("keywords") or []):
            if is_noise_term(k):
                continue
            in_t = 1 if k in clean_t else 0
            ch_c = len(kw_ch_freq.get(k.lower()) or set())
            cands.append((in_t, 1 if ch_c >= 2 else 0, ch_c, -idx_k, k))
        if not cands:
            continue
        cands.sort(reverse=True)
        pt = cands[0][4]
        pl = pt.lower()
        b = primary_buckets.setdefault(pl, {"label": pt, "channels": set(), "videos": [], "views": [], "breakouts": []})
        b["channels"].add(r.get("channelKey") or "")
        b["videos"].append(r["videoId"])
        b["views"].append(int(r.get("viewCount") or 0))
        b["breakouts"].append(float(r.get("breakoutRatio") or 1.0))

    topic_rows = []
    for b in primary_buckets.values():
        avg_v = int(sum(b["views"]) / len(b["views"])) if b["views"] else 0
        avg_br = round(sum(b["breakouts"]) / len(b["breakouts"]), 2) if b["breakouts"] else 1.0
        topic_rows.append({
            "label": b["label"],
            "channelCount": len(b["channels"]),
            "videoCount": len(b["videos"]),
            "avgViews": avg_v,
            "avgBreakout": avg_br,
            "_channels": b["channels"],
        })

    multi_topics = sorted(
        [t for t in topic_rows if t["channelCount"] >= 2],
        key=lambda x: (x["avgBreakout"], x["channelCount"], x["avgViews"]),
        reverse=True,
    )
    high_topics = [{k: v for k, v in t.items() if not k.startswith("_")} for t in multi_topics[:8]]
    if len(high_topics) < 8:
        used_l = {t["label"] for t in high_topics}
        used_c = set()
        for t in sorted(topic_rows, key=lambda x: (x["avgBreakout"], x["avgViews"]), reverse=True):
            if len(high_topics) >= 8:
                break
            if t["label"] in used_l:
                continue
            cid = next(iter(t["_channels"]), "")
            if cid in used_c:
                continue
            used_c.add(cid)
            high_topics.append({k: v for k, v in t.items() if not k.startswith("_")})

    # Hashtags & YouTube hidden tags
    def agg_tags(recs, field_name, limit=12):
        bks = {}
        for r in recs:
            ck = r.get("channelKey") or ""
            for raw in set(r.get(field_name) or []):
                if is_noise_term(raw):
                    continue
                kl = re.sub(r"\s+", "", raw).lower()
                b = bks.setdefault(kl, {"label": raw, "channels": set(), "videos": set()})
                b["channels"].add(ck)
                b["videos"].add(r["videoId"])
        rows = [{"label": b["label"], "channelCount": len(b["channels"]), "videoCount": len(b["videos"])} for b in bks.values()]
        rows.sort(key=lambda x: (x["channelCount"], x["videoCount"]), reverse=True)
        return rows[:limit]

    top_hashtags = agg_tags(comp_month or comp_recs, "hashtags", 14)
    top_yt_tags = agg_tags(comp_month or comp_recs, "ytTags", 15)

    # 6) Editorial Calendar Upcoming Events + 잡지사 Archive Re-packaging Recommendations!
    upcoming_events = get_upcoming_calendar_events(now_dt, days_ahead=50)
    hot_kw_labels = [t["label"] for t in high_topics[:10]]
    repackage_list = []

    for r in own_recs:
        pdate = r.get("publishedDate") or ""
        try:
            age_days = (now_dt.date() - datetime.strptime(pdate, "%Y-%m-%d").date()).days
        except Exception:
            age_days = 0
        # Re-packaging targets older evergreen archive videos (>= 30 days old)
        if age_days < 30:
            continue

        hay = f"{r.get('title') or ''} {' '.join(r.get('keywords') or [])} {' '.join(r.get('hashtags') or [])} {' '.join(r.get('ytTags') or [])}".lower()
        reasons = []
        score = 0.0

        # Match against upcoming calendar events
        for ev in upcoming_events[:5]:
            hit_kws = [kw for kw in ev["keywords"] if kw.lower() in hay]
            if hit_kws:
                urgency = 1.6 if ev["daysUntil"] <= 14 else 1.2
                score += len(hit_kws) * 28 * urgency
                reasons.append(f"📅 '{ev['title'].split('(')[0].strip()}' 시의성 ({', '.join(hit_kws[:2])})")

        # Match against hot competitor topics
        hot_hits = [kw for kw in hot_kw_labels if kw.lower() in hay]
        if hot_hits:
            score += len(hot_hits) * 24
            reasons.append(f"🔥 경쟁 채널 급상승 소재 ({', '.join(hot_hits[:2])})")

        # Evergreen high-performer bonus
        vc = int(r.get("viewCount") or 0)
        br = float(r.get("breakoutRatio") or 1.0)
        if reasons:
            score += min(br, 4.0) * 10 + min(vc / 50000.0, 20.0)
            repackage_list.append({
                "videoId": r["videoId"],
                "title": r["title"],
                "publishedDate": pdate,
                "ageDays": age_days,
                "duration": r.get("duration") or "",
                "viewCount": vc,
                "breakoutRatio": br,
                "guests": r.get("guests") or [],
                "reasons": reasons[:2],
                "_score": score,
            })

    repackage_list.sort(key=lambda x: x["_score"], reverse=True)
    for item in repackage_list:
        item.pop("_score", None)

    # 7) Viewer Questions / Topic Requests aggregated across videos
    viewer_questions = []
    seen_q = set()
    for r in sorted(comp_month + own_recs[:20], key=lambda x: x.get("publishedDate") or "", reverse=True):
        for q_obj in (r.get("questionComments") or []):
            qt = q_obj.get("text") or ""
            if not qt or qt[:28] in seen_q:
                continue
            seen_q.add(qt[:28])
            viewer_questions.append({
                "videoId": r["videoId"],
                "channelName": r["channelName"],
                "videoTitle": r["title"][:60],
                "publishedDate": r["publishedDate"],
                "author": q_obj.get("author") or "시청자",
                "text": qt,
                "likes": int(q_obj.get("likes") or 0),
            })
    viewer_questions.sort(key=lambda x: (x["likes"], x["publishedDate"]), reverse=True)

    # Compact archive list for instant client-side Duplicate & Blue Ocean checking!
    def to_compact(r):
        return {
            "videoId": r["videoId"],
            "channelKey": r["channelKey"],
            "channelName": r["channelName"],
            "category": r.get("category") or "",
            "isOwn": bool(r.get("isOwn")),
            "title": r["title"],
            "publishedDate": r["publishedDate"],
            "duration": r["duration"],
            "viewCount": int(r.get("viewCount") or 0),
            "breakoutRatio": float(r.get("breakoutRatio") or 1.0),
            "guests": r.get("guests") or [],
            "keywords": (r.get("keywords") or [])[:10],
            "hashtags": (r.get("hashtags") or [])[:6],
            "ytTags": (r.get("ytTags") or [])[:6],
        }

    return {
        "updatedAt": now_iso,
        "lastDiscoveryAt": last_discovery_at,
        "lastBackfillDate": last_backfill_date,
        "stats": {
            "competitorVideos": len(kept_comp),
            "ownArchiveVideos": len(kept_own),
            "channelsCount": len(channels),
        },
        "breakoutTop": [to_compact(r) for r in breakout_top],
        "top10": {
            "weekly": make_top10(comp_week),
            "monthly": make_top10(comp_month),
            "quarterly": make_top10(comp_quarter),
        },
        "guestRadar": {
            "untapped": untapped_guests,
            "trending": trending_guests,
        },
        "repackageRecommendations": repackage_list[:15],
        "viewerQuestions": viewer_questions[:20],
        "upcomingEvents": upcoming_events,
        "trends": {
            "highTopics": high_topics,
            "topHashtags": top_hashtags,
            "topYtTags": top_yt_tags,
            "risingChannels": rising_channels or [],
        },
        "searchIndex": [to_compact(r) for r in sorted(comp_recs + own_recs, key=lambda x: x.get("publishedDate") or "", reverse=True)],
        "archive": kept_comp,
        "ownArchive": kept_own,
    }


def main():
    if not API_KEY:
        raise RuntimeError("YT_API_KEY 환경변수가 설정되지 않았습니다.")

    with open(CHANNELS_PATH, "r", encoding="utf-8") as f:
        channels = json.load(f)

    archive_map = {}
    own_archive_map = {}
    prev_rising = []
    last_discovery_at = ""
    last_backfill_date = ""

    if os.path.exists(ANALYTICS_PATH):
        try:
            with open(ANALYTICS_PATH, "r", encoding="utf-8") as af:
                prev = json.load(af)
                if isinstance(prev, dict):
                    if isinstance(prev.get("archive"), dict):
                        archive_map = prev["archive"]
                    if isinstance(prev.get("ownArchive"), dict):
                        own_archive_map = prev["ownArchive"]
                    prev_rising = ((prev.get("trends") or {}).get("risingChannels")) or []
                    last_discovery_at = prev.get("lastDiscoveryAt") or ""
                    last_backfill_date = prev.get("lastBackfillDate") or ""
        except Exception:
            pass

    now_dt = datetime.now(KST)
    today_kst = now_dt.strftime("%Y-%m-%d")
    now_iso = now_dt.isoformat()

    # 1) Resolve any missing UC... channelIds (1-time) & refresh subscriber counts
    resolve_channel_ids(channels)

    vid_cache = {}
    pl_cache = {}
    need_deep_backfill = (last_backfill_date != today_kst) or (len(archive_map) < 120) or (len(own_archive_map) < 100)

    # 2) Fetch videos from each channel's UU uploads playlist
    for ch in channels:
        cid = (ch.get("channelId") or "").strip()
        if not cid.startswith("UC"):
            continue
        is_own = bool(ch.get("isOwnChannel")) or ch.get("category") == "own"
        max_pages = (6 if need_deep_backfill else 1) if is_own else (2 if need_deep_backfill else 1)
        items = fetch_uploads_videos(cid, vid_cache, pl_cache, max_pages=max_pages)

        match_kws = ch.get("matchKeywords") or []
        target_map = own_archive_map if is_own else archive_map

        for v in items:
            sn = v.get("snippet") or {}
            title = sn.get("title") or ""
            if SHORTS_RE.search(title):
                continue
            if match_kws and not any(mk in title for mk in match_kws):
                continue
            sec = parse_iso_duration_sec((v.get("contentDetails") or {}).get("duration"))
            if sec < 120:  # 2분 미만 쇼츠·티저 제외
                continue

            vid = v["id"]
            desc = sn.get("description") or ""
            api_tags = sn.get("tags") or []
            guests = extract_guests(title, desc, host=ch.get("host") or "", channel_name=ch.get("name") or "")
            hashtags, yt_tags = extract_hashtags_and_tags(title, desc, api_tags=api_tags, channel_name=ch.get("name") or "")
            keywords = extract_topic_keywords(title, hashtags, yt_tags, guests=guests, channel_name=ch.get("name") or "")
            vc = int((v.get("statistics") or {}).get("viewCount") or 0)
            pdate = get_video_kst_date(v)

            prev_rec = target_map.get(vid) or {}
            target_map[vid] = {
                "videoId": vid,
                "channelKey": ch.get("id") or "",
                "channelName": ch.get("name") or "",
                "category": ch.get("category") or "talk",
                "isOwn": is_own,
                "title": title[:160],
                "publishedDate": pdate,
                "duration": format_duration(sec),
                "durationSec": sec,
                "viewCount": vc,
                "guests": guests,
                "hashtags": hashtags,
                "ytTags": yt_tags,
                "keywords": keywords,
                "rawDescription": desc.strip()[:2200],
                "questionComments": prev_rec.get("questionComments") or [],
                "commentsCheckedAt": prev_rec.get("commentsCheckedAt") or "",
            }

    # 3) Mine viewer question/request comments on top 12 recent/high-view videos (12h cooldown -> ~10 units/run)
    d_month = (now_dt - timedelta(days=30)).strftime("%Y-%m-%d")
    comment_cands = [
        r for r in list(archive_map.values()) + list(own_archive_map.values())
        if (r.get("publishedDate") or "") >= d_month
    ]
    comment_cands.sort(key=lambda x: int(x.get("viewCount") or 0), reverse=True)
    fetched_c = 0
    for rec in comment_cands[:25]:
        if fetched_c >= 10:
            break
        last_c = rec.get("commentsCheckedAt") or ""
        need_c = not last_c
        if last_c:
            try:
                if (now_dt - datetime.fromisoformat(last_c.replace("Z", "+00:00"))).total_seconds() >= 12 * 3600:
                    need_c = True
            except Exception:
                need_c = True
        if need_c:
            rec["questionComments"] = fetch_question_comments(rec["videoId"], max_items=3)
            rec["commentsCheckedAt"] = now_iso
            fetched_c += 1

    # 4) Daily rising knowledge channel discovery (24h cooldown -> ~202 units/day)
    need_disc = not prev_rising
    if not need_disc and last_discovery_at:
        try:
            if (now_dt - datetime.fromisoformat(last_discovery_at.replace("Z", "+00:00"))).total_seconds() >= 24 * 3600:
                need_disc = True
        except Exception:
            need_disc = True
    elif not last_discovery_at:
        need_disc = True

    rising_channels = prev_rising
    if need_disc:
        found_rising = discover_rising_knowledge_channels(channels, vid_cache)
        if found_rising:
            rising_channels = found_rising
        last_discovery_at = now_iso

    if need_deep_backfill:
        last_backfill_date = today_kst

    analytics_data = sanitize_utf8(
        build_analytics(
            archive_map,
            own_archive_map,
            channels,
            now_dt,
            now_iso,
            rising_channels=rising_channels,
            last_discovery_at=last_discovery_at,
            last_backfill_date=last_backfill_date,
        )
    )

    safe_channels = sanitize_utf8(channels)
    with open(CHANNELS_PATH, "w", encoding="utf-8") as f:
        json.dump(safe_channels, f, ensure_ascii=False, indent=2)

    with open(ANALYTICS_PATH, "w", encoding="utf-8") as af:
        json.dump(analytics_data, af, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
