import json
import math
import os
import re
import urllib.parse
import urllib.error
import urllib.request
from datetime import datetime, timezone, timedelta

API_KEY = os.environ.get("YT_API_KEY", "").strip()
CHANNELS_PATH = "channels.json"
ANALYTICS_PATH = "analytics.json"
GUESTS_PATH = "zapzisa_guests.json"
KST = timezone(timedelta(hours=9))

MIN_VERIFIED_SUBS = 1000
MIN_VERIFIED_VIDEOS = 3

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
    "한문철", "이수정", "표창원", "권일용", "박지선", "김복준", "이독실", "항성", "김응빈", "이대한",
    "송기원", "장대익", "황농문", "박정호", "김광석", "오건영", "슈카", "전병서", "성태윤", "김태유",
    "지웅배", "이효종", "최태성", "김찬호", "김헌", "강원국", "채사장", "조천호", "이정동", "김대식",
    "이진우", "박종훈", "우석훈", "최준영", "김덕진", "하정우", "이경전", "김재인", "김성근", "박상영",
    "갈로아", "강대진", "고규홍", "곽민수", "구본진", "권성욱", "김갑진", "김봉중", "민유기", "박광일",
    "박진영", "배상훈", "백승만", "신의철", "신혜우", "오영욱", "우주먼지", "이낙준", "이용재", "이인아",
    "이호", "장이권", "장준우", "정명섭", "정민재", "정재민", "조영남", "최고민수", "최민석", "최현우",
    "한창완", "황선도", "애굽민수", "박민수", "한산이가",
}

HOST_AND_NOISE_NAMES = {
    "이강민", "한석준", "데프콘", "이대호", "정영진", "김정훈", "이효종",
    "우리", "모두", "한국", "미국", "중국", "일본", "세계", "지구", "우주", "인류", "인간", "역사", "과학",
    "교양", "지식", "특집", "오늘", "내일", "어제", "이번", "지난", "최근", "현재", "사람", "여러분", "구독자",
    "시청자", "청취자", "진행자", "제작진", "편집자", "작가님", "선생님", "교수님", "박사님", "전문가",
    "연구진", "과학계", "학계", "인류사", "세계사", "한국사", "현대사", "고대사", "조선사", "중세사",
    "물리학", "천문학", "생물학", "뇌과학", "인문학", "심리학", "경제학", "철학자", "과학자", "역사학",
    "잡지사", "보다", "세바시", "안될과학", "과학드림", "사물궁이", "지식한입", "교양만두", "셜록현준",
}

NON_NAME_SUFFIXES = (
    "학", "사", "론", "법", "권", "당", "대", "부", "청", "원", "위", "국", "실", "회", "단", "팀", "소", "관",
    "계", "층", "형", "식", "성", "력", "률", "도", "시", "군", "구", "동", "면", "읍", "주", "산", "강",
    "일보", "신문", "방송", "뉴스", "라디오", "유튜브", "채널", "TV", "tv", "스튜디오", "시리즈", "특집",
)

GENERIC_TAGS = {
    "구독", "좋아요", "알림설정", "풀영상", "풀버전", "라이브", "생방송", "다시보기", "하이라이트", "클립",
    "유튜브", "라디오", "시사", "뉴스", "교양", "지식", "인문", "과학", "역사", "다큐", "다큐멘터리", "인터뷰",
    "토크", "강연", "강의", "특강", "해설", "요약", "정리", "추천", "공부", "상식", "잡학", "흥미", "재미",
    "이강민의잡지사", "잡지사", "zapzisa", "cbszapzisa", "이강민", "cbs", "cbs라디오", "표준fm", "ebs", "ebs교양", "취미는과학",
    "보다", "boda", "지식인사이드", "세바시", "세바시강연", "sebasi", "이과학저과학", "안될과학", "궤도",
    "과학드림", "1분과학", "과학쿠키", "우주먼지", "리뷰엉이", "에스오디", "최재천의아마존", "사피엔스스튜디오",
    "역사를보다", "썬킴", "썬킴의거침없는세계사", "교양만두", "셜록현준", "유현준", "지식해적단", "널위한문화예술",
    "최태성", "책그림", "민음사tv", "조승연의탐구생활", "언더스탠딩", "슈카월드", "14f", "일사에프", "파이아키아",
    "김지윤", "김지윤의지식play", "사물궁이", "사물궁이잡학지식", "지식한입", "달리", "dali", "닥터프렌즈",
    "뇌부자들", "크랩", "스브스뉴스", "1분미만", "저속노화", "지식채널e",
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

SPAM_COMMENT_RE = re.compile(r"(https?://|www\.|카톡|오픈채팅|리딩방|무료\s*상담|투자\s*추천|수익률|텔레그램|구독\s*누르고|맞구독)", re.IGNORECASE)
GUEST_REQ_RE = re.compile(r"(섭외해|초대해|모셔\s*주|모시고|나와\s*주셨으면|불러\s*주|게스트로)", re.IGNORECASE)
TOPIC_REQ_RE = re.compile(r"(다뤄\s*주|다루어\s*주|알려\s*주|설명해\s*주|소개해\s*주|다음엔|다음에는|다음\s*편|후속\s*편|2탄|특집으로|주제로|소재로|편도\s*부탁|만들어\s*주)", re.IGNORECASE)
CURIOSITY_Q_RE = re.compile(r"(궁금합|궁금해|궁금한데|궁금해요|궁금합니다|원리가\s*뭐|차이가\s*뭐|왜\s*그런지|어떻게\s*되는지|맞나요\?|인가요\?|일까요\?|할까요\?)", re.IGNORECASE)
RHETORICAL_NOISE_RE = re.compile(r"(ㅋㅋ|ㅎㅎ|ㅠㅠ|ㅜㅜ|진짜\s*미쳤|이게\s*나라냐|정신\s*차려|광고\s*많|편집자|썸네일\s*어그로|목소리\s*좋)", re.IGNORECASE)

# 〈이강민의 잡지사〉 지적·교양 톤에 맞게 엄선한 시의성 기획 달력
# - 가벼운 상업 기념일(발렌타인 등) 및 억지 매칭 유발 단순 절기(입춘·소한·대한·춘분·하지 등) 완전 제외
# - 모든 strictKeywords는 2~6음절 구체 개념어로만 구성 (1글자 단어 금지!)
EDITORIAL_CALENDAR = [
    {"id": "cal-0127", "mmdd": "01-27", "q": "q1", "title": "아우슈비츠 해방 · 홀로코스트 추모일", "cat": "현대사·심리", "strictKeywords": ["아우슈비츠", "홀로코스트", "나치", "히틀러", "전체주의", "집단심리", "제노사이드", "유대인"]},
    {"id": "cal-0212", "mmdd": "02-12", "q": "q1", "title": "찰스 다윈 탄생일 · 진화론과 자연사", "cat": "생물·과학사", "strictKeywords": ["다윈", "진화론", "자연선택", "진화생물학", "종의기원", "갈라파고스", "화석", "공룡", "대멸종"]},
    {"id": "cal-0301", "mmdd": "03-01", "q": "q1", "title": "3·1절 · 독립운동과 근현대사", "cat": "한국사·근현대", "strictKeywords": ["삼일절", "3.1운동", "독립운동", "임시정부", "일제강점기", "안중근", "윤봉길", "유관순", "항일"]},
    {"id": "cal-0314", "mmdd": "03-14", "q": "q1", "title": "파이데이(3.14) · 아인슈타인 탄생일", "cat": "물리·수학", "strictKeywords": ["아인슈타인", "상대성이론", "원주율", "파이데이", "양자역학", "중력파", "블랙홀", "특수상대성", "수학사"]},
    {"id": "cal-0412", "mmdd": "04-12", "q": "q2", "title": "세계 우주비행의 날 · 인류 우주 탐사사", "cat": "우주·공학", "strictKeywords": ["유리가가린", "우주비행", "우주탐사", "로켓공학", "화성탐사", "보이저", "제임스웹", "스페이스X", "아르테미스"]},
    {"id": "cal-0421", "mmdd": "04-21", "q": "q2", "title": "과학의 날 · 첨단 과학·AI·반도체", "cat": "과학·기술", "strictKeywords": ["인공지능", "반도체", "양자컴퓨터", "핵융합", "초전도체", "유전자가위", "휴머노이드", "뇌공학"]},
    {"id": "cal-0423", "mmdd": "04-23", "q": "q2", "title": "세계 책과 저작권의 날 · 출판과 지성사", "cat": "문학·인문", "strictKeywords": ["셰익스피어", "세르반테스", "구텐베르크", "인쇄술", "도서관", "금서", "저작권", "고전문학", "독서"]},
    {"id": "cal-0515", "mmdd": "05-15", "q": "q2", "title": "세종대왕 탄신일 · 조선 지성사와 한글", "cat": "조선사·언어", "strictKeywords": ["세종대왕", "훈민정음", "집현전", "조선왕조실록", "한글창제", "장영실", "조선과학", "언어학"]},
    {"id": "cal-0606", "mmdd": "06-06", "q": "q2", "title": "현충일 · 6·25 전쟁과 냉전 지정학", "cat": "전쟁사·지정학", "strictKeywords": ["한국전쟁", "6.25", "인천상륙작전", "장진호", "냉전", "분단", "정전협정", "맥아더", "전쟁사"]},
    {"id": "cal-0628", "mmdd": "06-28", "q": "q2", "title": "사라예보 사건 · 제1차 세계대전 발발", "cat": "세계사·유럽", "strictKeywords": ["사라예보", "1차세계대전", "제1차세계대전", "오스만제국", "합스부르크", "베르사유", "유럽사", "제국주의"]},
    {"id": "cal-0714", "mmdd": "07-14", "q": "q3", "title": "프랑스 대혁명 기념일 · 시민혁명과 근대", "cat": "세계사·철학", "strictKeywords": ["프랑스혁명", "바스티유", "나폴레옹", "로베스피에르", "마리앙투아네트", "계몽주의", "시민혁명", "인권선언"]},
    {"id": "cal-0720", "mmdd": "07-20", "q": "q3", "title": "아폴로 11호 달 착륙 기념일", "cat": "우주·현대사", "strictKeywords": ["아폴로11호", "달착륙", "닐암스트롱", "우주경쟁", "NASA", "새턴5", "달탐사"]},
    {"id": "cal-0806", "mmdd": "08-06", "q": "q3", "title": "히로시마 원폭 · 오펜하이머와 핵의 시대", "cat": "핵물리·현대사", "strictKeywords": ["오펜하이머", "맨해튼프로젝트", "원자폭탄", "핵무기", "히로시마", "핵물리", "핵확산", "방사능"]},
    {"id": "cal-0815", "mmdd": "08-15", "q": "q3", "title": "광복절 · 해방 공간과 현대사 분기점", "cat": "한국현대사", "strictKeywords": ["광복절", "해방정국", "신탁통치", "김구", "여운형", "대한민국정부수립", "친일청산", "현대사"]},
    {"id": "cal-0901", "mmdd": "09-01", "q": "q3", "title": "제2차 세계대전 발발 · 국제질서의 재편", "cat": "세계대전·지정학", "strictKeywords": ["2차세계대전", "제2차세계대전", "노르망디", "스탈린그라드", "진주만", "처칠", "루스벨트", "얄타회담"]},
    {"id": "cal-1003", "mmdd": "10-03", "q": "q4", "title": "개천절 · 한글날 (고대사·고고학·신화)", "cat": "고대사·고고학", "strictKeywords": ["고조선", "단군신화", "고구려", "백제", "신라", "가야", "고고학", "발굴", "유물", "고대사"]},
    {"id": "cal-1010", "mmdd": "10-10", "q": "q4", "title": "노벨상 발표 주간 · 올해의 과학·문학", "cat": "노벨상·과학", "strictKeywords": ["노벨상", "노벨물리학상", "노벨화학상", "노벨생리의학상", "노벨문학상", "노벨경제학상", "알프레드노벨"]},
    {"id": "cal-1109", "mmdd": "11-09", "q": "q4", "title": "베를린 장벽 붕괴 · 냉전 해체와 유럽", "cat": "현대사·지정학", "strictKeywords": ["베를린장벽", "독일통일", "소련붕괴", "고르바초프", "동유럽", "탈냉전", "유럽연합"]},
    {"id": "cal-1114", "mmdd": "11-14", "q": "q4", "title": "수능 시즌 · 기억·학습·집중력의 뇌과학", "cat": "뇌과학·심리", "strictKeywords": ["뇌과학", "해마", "기억력", "도파민", "집중력", "수면과학", "ADHD", "알고리즘중독", "인지심리"]},
    {"id": "cal-1210", "mmdd": "12-10", "q": "q4", "title": "세계 인권선언 기념일 & 노벨상 시상식", "cat": "법철학·지성사", "strictKeywords": ["세계인권선언", "유엔", "법철학", "민주주의", "헌법", "사법제도", "지성사"]},
]


class QuotaExceededError(RuntimeError):
    pass


def log(msg):
    print(f"[zapzisa] {msg}", flush=True)


def api_get(url):
    try:
        with urllib.request.urlopen(url, timeout=10) as res:
            return json.loads(res.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = ""
        try:
            body = e.read().decode("utf-8", "ignore")
        except Exception:
            pass
        if e.code == 403 and ("quotaExceeded" in body or "quota" in body.lower()):
            raise QuotaExceededError("YouTube API 일일 할당량 초과 (HTTP 403)") from e
        raise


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


def is_verified_real_channel(meta):
    """구독자 0명/소수 짝퉁 채널 판별 필터"""
    if not meta:
        return False
    st = meta.get("statistics") or {}
    hidden = bool(st.get("hiddenSubscriberCount"))
    subs = int(st.get("subscriberCount") or 0)
    vids = int(st.get("videoCount") or 0)
    if vids < MIN_VERIFIED_VIDEOS:
        return False
    if not hidden and subs < MIN_VERIFIED_SUBS:
        return False
    if hidden and vids < 10:
        return False
    return True


def score_channel_candidate(meta, target_name, search_query=""):
    """후보 채널 목록에서 이름 유사도 + 구독자수 + 영상수로 진짜 공식 채널 점수 계산"""
    if not is_verified_real_channel(meta):
        return -1.0
    sn = meta.get("snippet") or {}
    st = meta.get("statistics") or {}
    title = (sn.get("title") or "").strip()
    subs = int(st.get("subscriberCount") or 0)
    vids = int(st.get("videoCount") or 0)

    t_norm = re.sub(r"[^가-힣a-z0-9]", "", title.lower())
    n_norm = re.sub(r"[^가-힣a-z0-9]", "", (target_name or "").lower())
    q_tokens = [re.sub(r"[^가-힣a-z0-9]", "", tok.lower()) for tok in (search_query or target_name or "").split()]
    q_tokens = [tok for tok in q_tokens if len(tok) >= 2]

    sim = 0.0
    if t_norm == n_norm:
        sim += 50.0
    elif n_norm and (n_norm in t_norm or t_norm in n_norm):
        sim += 32.0
    else:
        hit_tok = sum(1 for tok in q_tokens if tok in t_norm)
        if q_tokens:
            sim += (hit_tok / len(q_tokens)) * 25.0

    # 구독자수 로그 가중치 (구독자 100만 = 60점, 10만 = 50점, 1만 = 40점, 1천 = 30점)
    sub_score = math.log10(max(subs, 1000)) * 10.0
    vid_score = min(math.log10(max(vids, 1)) * 4.0, 12.0)
    return sim + sub_score + vid_score


def load_known_own_guests():
    """zapzisa_guests.json에서 기출연 게스트 명단 로드"""
    names = set()
    if os.path.exists(GUESTS_PATH):
        try:
            with open(GUESTS_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list):
                raw_list = data
            elif isinstance(data, dict):
                raw_list = data.get("guests") or []
            else:
                raw_list = []
            for item in raw_list:
                n = re.sub(r"\([^)]*\)", "", str(item or "")).strip()
                if n:
                    names.add(n)
            if isinstance(data, dict) and isinstance(data.get("aliases"), dict):
                for k, v in data["aliases"].items():
                    if k:
                        names.add(str(k).strip())
                    if v:
                        names.add(str(v).strip())
        except Exception:
            pass
    return names


def extract_guests(title, desc, host="", channel_name=""):
    host_names = set(HOST_AND_NOISE_NAMES)
    if host:
        clean_host = re.sub(r"\([^)]*\)", "", host).strip()
        if clean_host:
            host_names.add(clean_host)
    m_ch = re.match(r"^([가-힣]{2,4})의\s+", channel_name or "")
    if m_ch:
        host_names.add(m_ch.group(1))

    full_text = f"{title or ''}\n{(desc or '')[:1500]}"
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

    for exp in KNOWN_EXPERTS:
        if exp not in host_names and exp in full_text:
            add_guest(exp, allow_two=True)

    for m in NAME_ROLE_RE.finditer(full_text):
        add_guest(m.group(1), allow_two=False)
    for m in NAME_DIRECT_ROLE_RE.finditer(full_text):
        add_guest(m.group(1), allow_two=False)

    for grp in re.findall(r"[\(\[]([^()\[\]]{2,50})[\)\]]", title or ""):
        if re.search(r"\d{1,2}:\d{2}", grp):
            continue
        for part in re.split(r"[·•ㆍ,&/|]|(?<=[가-힣])\s*[Xx×]\s*(?=[가-힣])", grp):
            p = part.strip()
            m_plain = re.fullmatch(r"([가-힣]{3})", p)
            if m_plain:
                add_guest(m_plain.group(1), allow_two=False)

    for line in (desc or "").splitlines()[:30]:
        m_lbl = re.search(r"(?:출연진?|게스트|초대석|강연자|연사|패널|인터뷰이|함께한\s*분)\s*[:：\-]\s*(.+)$", line)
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

    clean_t = re.sub(r"\([^)]{1,45}\)", " ", title or "")
    clean_t = re.sub(r"\[[^\]]{1,35}\]", " ", clean_t)
    for tok in re.findall(r"[가-힣]{2,10}|[A-Za-z]{2,8}\d*", clean_t):
        add_kw(tok)

    for h in (hashtags or []):
        add_kw(h)
    for y in (yt_tags or []):
        if len(re.sub(r"\s+", "", str(y))) <= 12:
            add_kw(y)

    return out[:14]


def resolve_channel_ids(channels):
    """짝퉁(구독자 0명/소수) 채널을 원천 차단하고, 공식 채널 ID만 검증·갱신"""
    # 1단계: 기존 등록된 channelId들의 구독자수/영상수 일괄 확인 -> 짝퉁이면 ID 비워서 재탐색!
    existing_cids = list(dict.fromkeys([c["channelId"] for c in channels if str(c.get("channelId") or "").startswith("UC")]))
    existing_meta = {}
    for start in range(0, len(existing_cids), 50):
        batch = existing_cids[start:start + 50]
        try:
            cq = urllib.parse.urlencode({"part": "snippet,statistics", "id": ",".join(batch), "key": API_KEY})
            cdata = api_get(f"https://www.googleapis.com/youtube/v3/channels?{cq}")
            for it in cdata.get("items") or []:
                existing_meta[it["id"]] = it
        except Exception:
            pass

    for ch in channels:
        cid = (ch.get("channelId") or "").strip()
        if cid.startswith("UC"):
            meta = existing_meta.get(cid)
            if meta and not is_verified_real_channel(meta):
                # 구독자 0명 등 짝퉁 채널이 들어가 있으면 강제 초기화 후 재탐색!
                ch["channelId"] = ""
                ch["subscriberCount"] = 0
                ch["latestVideo"] = None
                ch["bestRecentVideo"] = None
                ch["recentVideos"] = []

    # 2단계: channelId가 비어 있는 채널들 검증 탐색 (search.list는 런당 최대 30회 제한으로 할당량 보호)
    search_budget = 20
    missing_cnt = sum(1 for c in channels if not str(c.get("channelId") or "").startswith("UC"))
    log(f"1단계: 채널 ID 검증 시작 (전체 {len(channels)}개 중 미연동 {missing_cnt}개)")
    resolved_now = 0
    for idx_ch, ch in enumerate(channels, 1):
        cid = (ch.get("channelId") or "").strip()
        if cid.startswith("UC"):
            continue
        log(f"  - 채널 탐색 중 ({idx_ch}/{len(channels)}): {ch.get('name')}")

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
                items = data.get("items") or []
                if items and is_verified_real_channel(items[0]):
                    resolved = items[0]
                    break
            except QuotaExceededError:
                raise
            except Exception:
                pass

        if not resolved and search_budget > 0:
            q_str = (ch.get("searchQuery") or ch.get("name") or "").strip()
            if q_str:
                search_budget -= 1
                try:
                    sq = urllib.parse.urlencode({
                        "part": "snippet",
                        "type": "channel",
                        "maxResults": 10,
                        "q": q_str,
                        "regionCode": "KR",
                        "relevanceLanguage": "ko",
                        "key": API_KEY,
                    })
                    sdata = api_get(f"https://www.googleapis.com/youtube/v3/search?{sq}")
                    cand_ids = list(dict.fromkeys([
                        (it.get("id") or {}).get("channelId")
                        for it in (sdata.get("items") or [])
                        if (it.get("id") or {}).get("channelId")
                    ]))
                    if cand_ids:
                        cq = urllib.parse.urlencode({"part": "snippet,statistics", "id": ",".join(cand_ids[:15]), "key": API_KEY})
                        cdata = api_get(f"https://www.googleapis.com/youtube/v3/channels?{cq}")
                        scored = []
                        for meta in (cdata.get("items") or []):
                            sc = score_channel_candidate(meta, ch.get("name") or "", q_str)
                            if sc > 0:
                                scored.append((sc, meta))
                        if scored:
                            scored.sort(key=lambda x: x[0], reverse=True)
                            resolved = scored[0][1]
                except Exception:
                    pass

        if resolved and is_verified_real_channel(resolved):
            ch["channelId"] = resolved["id"]
            existing_meta[resolved["id"]] = resolved

    # 3단계: 모든 검증 채널의 최신 썸네일·구독자수 반영
    all_cids = list(dict.fromkeys([c["channelId"] for c in channels if str(c.get("channelId") or "").startswith("UC")]))
    need_fetch = [c for c in all_cids if c not in existing_meta]
    for start in range(0, len(need_fetch), 50):
        batch = need_fetch[start:start + 50]
        try:
            cq = urllib.parse.urlencode({"part": "snippet,statistics", "id": ",".join(batch), "key": API_KEY})
            cdata = api_get(f"https://www.googleapis.com/youtube/v3/channels?{cq}")
            for it in cdata.get("items") or []:
                existing_meta[it["id"]] = it
        except Exception:
            pass

    for ch in channels:
        meta = existing_meta.get(ch.get("channelId"))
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
            except QuotaExceededError:
                raise
            except Exception:
                pass
        ch["channelUrl"] = f"https://www.youtube.com/channel/{meta['id']}"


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


def classify_viewer_question(text):
    """시청자 댓글이 진짜 기획 가치가 있는 질문/요청인지 판별하고 유형 분류"""
    if not text or SPAM_COMMENT_RE.search(text) or RHETORICAL_NOISE_RE.search(text):
        return None
    if GUEST_REQ_RE.search(text):
        return "guest_req"
    if TOPIC_REQ_RE.search(text):
        return "request"
    if CURIOSITY_Q_RE.search(text):
        return "curiosity"
    # 단순 '?' 댓글 중에서도 20자 이상이며 실질 질문을 담은 경우만 채택
    if "?" in text and len(text) >= 22 and not re.search(r"(아닌가요\?|아닐까요\?|맞죠\?|그렇죠\?|뭐죠\?$)", text):
        return "curiosity"
    return None


def extract_question_keyword(text, fallback_keywords=None):
    clean = re.sub(r"[^가-힣A-Za-z0-9\s]", " ", text or "")
    for tok in re.findall(r"[가-힣]{2,10}|[A-Za-z]{2,8}", clean):
        w = PARTICLE_RE.sub("", tok) if len(tok) >= 3 and re.fullmatch(r"[가-힣]+", tok) else tok
        if len(w) >= 2 and not is_noise_term(w) and w not in ("다뤄", "부탁", "궁금", "다음", "설명", "교수님", "박사님", "작가님"):
            return w
    for fb in (fallback_keywords or []):
        if not is_noise_term(fb):
            return fb
    return ""


def fetch_question_comments(video_id, fallback_keywords=None, max_items=3):
    if not video_id:
        return []
    q = urllib.parse.urlencode({
        "part": "snippet",
        "videoId": video_id,
        "order": "relevance",
        "maxResults": 30,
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
        if not raw:
            continue
        clean = re.sub(r"\s+", " ", raw).strip()
        if len(clean) < 14 or len(clean) > 240:
            continue
        qtype = classify_viewer_question(clean)
        if not qtype:
            continue
        key = clean[:32]
        if key in seen:
            continue
        seen.add(key)
        author = (top.get("authorDisplayName") or "시청자").lstrip("@").strip()[:18]
        likes = int(top.get("likeCount") or 0)
        kw = extract_question_keyword(clean, fallback_keywords=fallback_keywords)
        questions.append({
            "type": qtype,
            "author": author,
            "text": clean[:160] + ("…" if len(clean) > 160 else ""),
            "likes": likes,
            "suggestedKeyword": kw,
        })
        if len(questions) >= max_items:
            break
    return questions


def compute_trimmed_baseline(view_counts):
    vals = sorted([int(v) for v in view_counts if int(v) > 0])
    if not vals:
        return 0
    if len(vals) >= 6:
        cut = max(1, int(len(vals) * 0.15))
        trimmed = vals[:-cut]
        return int(sum(trimmed) / len(trimmed))
    return int(sum(vals) / len(vals))


def get_upcoming_calendar_events(now_dt, min_days_ahead=7, max_days_ahead=56):
    """최소 1주 뒤(D+7) ~ 8주 뒤(D+56) 기획 가능 일정만 선별"""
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
        for d in candidates:
            diff = (d - today_date).days
            if min_days_ahead <= diff <= max_days_ahead:
                upcoming.append({
                    **ev,
                    "date": d.strftime("%Y-%m-%d"),
                    "daysUntil": diff,
                })
                break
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
        if sec < 240:
            continue
        vc = int((v.get("statistics") or {}).get("viewCount") or 0)
        if vc < 15000:
            continue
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
        # 짝퉁/유령 채널 완전 배제 (구독자 5,000명 미만 또는 영상 5개 미만 제외)
        mst = meta.get("statistics") or {}
        subs = int(mst.get("subscriberCount") or 0)
        vids_cnt = int(mst.get("videoCount") or 0)
        hidden = bool(mst.get("hiddenSubscriberCount"))
        if vids_cnt < 5 or (not hidden and subs < 5000):
            continue
        msn = meta.get("snippet") or {}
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
    known_own_guests=None,
    rising_channels=None,
    last_discovery_at="",
    last_backfill_date="",
):
    d_week = (now_dt - timedelta(days=7)).strftime("%Y-%m-%d")
    d_month = (now_dt - timedelta(days=30)).strftime("%Y-%m-%d")
    d_quarter = (now_dt - timedelta(days=90)).strftime("%Y-%m-%d")
    d_year = (now_dt - timedelta(days=365)).strftime("%Y-%m-%d")
    d_keep_comp = (now_dt - timedelta(days=185)).strftime("%Y-%m-%d")

    kept_comp = {
        vid: rec for vid, rec in archive_map.items()
        if (rec.get("publishedDate") or "") >= d_keep_comp
    }
    own_sorted = sorted(
        own_archive_map.values(),
        key=lambda x: x.get("publishedDate") or "",
        reverse=True,
    )[:600]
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

    # 2) Breakout Top 16 (체급 보정 대박 영상 — 최근 30일 경쟁 채널)
    comp_30 = [r for r in comp_recs if (r.get("publishedDate") or "") >= d_month and int(r.get("viewCount") or 0) >= 15000]
    breakout_top = sorted(
        comp_30,
        key=lambda x: (float(x.get("breakoutRatio") or 0), int(x.get("viewCount") or 0)),
        reverse=True,
    )[:16]

    # 3) View TOP 10 (Weekly / Monthly / Quarterly)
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

    # 4) Guest Radar: 잡지사 아카이브(600편) + zapzisa_guests.json 합쳐서 기출연 정확 판별!
    own_guests_set = set(known_own_guests or set())
    for r in own_recs:
        for g in (r.get("guests") or []):
            own_guests_set.add(g)

    # 또한 잡지사 전체 영상 제목/설명글에 실명이 직접 언급된 경우도 기출연으로 간주
    own_full_corpus = "\n".join(f"{r.get('title') or ''} {(r.get('rawDescription') or '')[:400]}" for r in own_recs)

    guest_buckets = {}
    for r in comp_quarter:
        vc = int(r.get("viewCount") or 0)
        br = float(r.get("breakoutRatio") or 1.0)
        ck = r.get("channelKey") or ""
        cname = r.get("channelName") or ""
        cat = r.get("category") or "talk"
        for g in (r.get("guests") or []):
            b = guest_buckets.setdefault(g, {
                "name": g,
                "channels": set(),
                "channelNames": set(),
                "categories": {},
                "topics": {},
                "videos": [],
                "views": [],
                "breakouts": [],
                "latestDate": "",
            })
            b["channels"].add(ck)
            b["channelNames"].add(cname)
            b["categories"][cat] = b["categories"].get(cat, 0) + 1
            for kw in (r.get("keywords") or [])[:4]:
                if not is_noise_term(kw) and kw != g:
                    b["topics"][kw] = b["topics"].get(kw, 0) + 1
            if (r.get("publishedDate") or "") > b["latestDate"]:
                b["latestDate"] = r.get("publishedDate") or ""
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
        main_cat = max(b["categories"].items(), key=lambda x: x[1])[0] if b["categories"] else "talk"
        top_topics = [k for k, _ in sorted(b["topics"].items(), key=lambda x: x[1], reverse=True)[:3]]
        in_own = (b["name"] in own_guests_set) or (len(b["name"]) >= 3 and b["name"] in own_full_corpus)
        guest_rows.append({
            "name": b["name"],
            "category": main_cat,
            "channelCount": len(b["channels"]),
            "channelNames": sorted(list(b["channelNames"]))[:4],
            "videoCount": len(b["videos"]),
            "avgViews": avg_v,
            "avgBreakout": avg_br,
            "recentTopics": top_topics,
            "latestDate": b["latestDate"],
            "inJabjisa": in_own,
            "bestVideo": best_vid,
        })

    untapped_guests = sorted(
        [g for g in guest_rows if not g["inJabjisa"] and g["avgViews"] >= 20000],
        key=lambda x: (x["avgBreakout"] >= 1.5, x["channelCount"], x["avgBreakout"], x["avgViews"]),
        reverse=True,
    )[:14]

    trending_guests = sorted(
        [g for g in guest_rows if g["channelCount"] >= 2 or g["videoCount"] >= 2],
        key=lambda x: (x["channelCount"], x["videoCount"], x["avgBreakout"]),
        reverse=True,
    )[:14]

    # 5) High-Performing Topics + Fresh Topics Discovery Engine (신선한 주제 발굴!)
    kw_ch_freq = {}
    for r in comp_month:
        ck = r.get("channelKey") or ""
        for k in set(r.get("keywords") or []):
            if not is_noise_term(k):
                kw_ch_freq.setdefault(k.lower(), set()).add(ck)

    own_titles_lower = "\n".join((r.get("title") or "").lower() for r in own_recs)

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
        b = primary_buckets.setdefault(pl, {
            "label": pt, "channels": set(), "videos": [], "views": [], "breakouts": [], "bestRec": None, "category": r.get("category") or "talk"
        })
        b["channels"].add(r.get("channelKey") or "")
        b["videos"].append(r["videoId"])
        b["views"].append(int(r.get("viewCount") or 0))
        b["breakouts"].append(float(r.get("breakoutRatio") or 1.0))
        if not b["bestRec"] or (float(r.get("breakoutRatio") or 0), int(r.get("viewCount") or 0)) > (float(b["bestRec"].get("breakoutRatio") or 0), int(b["bestRec"].get("viewCount") or 0)):
            b["bestRec"] = r

    topic_rows = []
    for b in primary_buckets.values():
        avg_v = int(sum(b["views"]) / len(b["views"])) if b["views"] else 0
        avg_br = round(sum(b["breakouts"]) / len(b["breakouts"]), 2) if b["breakouts"] else 1.0
        topic_rows.append({
            "label": b["label"],
            "category": b["category"],
            "channelCount": len(b["channels"]),
            "videoCount": len(b["videos"]),
            "avgViews": avg_v,
            "avgBreakout": avg_br,
            "bestRec": b["bestRec"],
            "_channels": b["channels"],
        })

    # 신선한 주제 발굴 (경쟁 1~2곳에서만 터진 1.5배+ & 잡지사 미다룸 소재!)
    fresh_topics = []
    seen_fresh_vids = set()
    fresh_cands = sorted(
        [
            t for t in topic_rows
            if 1 <= t["channelCount"] <= 2
            and t["avgBreakout"] >= 1.45
            and t["avgViews"] >= 25000
            and t["label"].lower() not in own_titles_lower
        ],
        key=lambda x: (x["avgBreakout"], x["avgViews"]),
        reverse=True,
    )
    for t in fresh_cands:
        br = t["bestRec"]
        if not br or br["videoId"] in seen_fresh_vids:
            continue
        seen_fresh_vids.add(br["videoId"])
        fresh_topics.append({
            "label": t["label"],
            "category": t["category"],
            "channelCount": t["channelCount"],
            "avgBreakout": t["avgBreakout"],
            "avgViews": t["avgViews"],
            "reason": f"{br['channelName']}에서 평소 대비 {br['breakoutRatio']:.1f}배 · 잡지사 미방송 블루오션",
            "sampleVideo": {
                "videoId": br["videoId"],
                "channelName": br["channelName"],
                "title": br["title"],
                "viewCount": int(br.get("viewCount") or 0),
                "breakoutRatio": float(br.get("breakoutRatio") or 1.0),
                "publishedDate": br["publishedDate"],
            },
        })
        if len(fresh_topics) >= 10:
            break

    multi_topics = sorted(
        [t for t in topic_rows if t["channelCount"] >= 2],
        key=lambda x: (x["avgBreakout"], x["channelCount"], x["avgViews"]),
        reverse=True,
    )
    high_topics = [{k: v for k, v in t.items() if k not in ("_channels", "bestRec")} for t in multi_topics[:8]]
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
            high_topics.append({k: v for k, v in t.items() if k not in ("_channels", "bestRec")})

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

    # 6) 시의성 일정 (최소 1주 뒤 D+7 ~ D+56) + 최근 1년 내 기방송 여부 태깅
    upcoming_events = get_upcoming_calendar_events(now_dt, min_days_ahead=7, max_days_ahead=56)
    own_last_year = [r for r in own_recs if (r.get("publishedDate") or "") >= d_year]
    for ev in upcoming_events:
        recent_hit = None
        for r in own_last_year:
            t_low = (r.get("title") or "").lower()
            if any(kw.lower() in t_low for kw in ev["strictKeywords"]):
                recent_hit = {"videoId": r["videoId"], "title": r["title"], "publishedDate": r["publishedDate"]}
                break
        ev["alreadyCoveredRecently"] = bool(recent_hit)
        ev["recentOwnVideo"] = recent_hit

    # 7) 구작 재가공 추천 (억지 매칭 ZERO: 제목 직접 일치 또는 2개+ 전문 키워드 동시 일치만 허용!)
    hot_multi_kws = [t["label"] for t in multi_topics if t["avgBreakout"] >= 1.45][:8]
    repackage_list = []

    for r in own_recs:
        pdate = r.get("publishedDate") or ""
        try:
            age_days = (now_dt.date() - datetime.strptime(pdate, "%Y-%m-%d").date()).days
        except Exception:
            age_days = 0
        if age_days < 45:
            continue

        title_low = (r.get("title") or "").lower()
        kw_pool_low = f"{title_low} {' '.join(r.get('keywords') or []).lower()} {' '.join(r.get('hashtags') or []).lower()}"
        reasons = []
        score = 0.0

        # (A) D+7 ~ D+56 다가오는 일정과 엄격 매칭
        for ev in upcoming_events[:6]:
            title_hits = [kw for kw in ev["strictKeywords"] if len(kw) >= 2 and kw.lower() in title_low]
            pool_hits = [kw for kw in ev["strictKeywords"] if len(kw) >= 2 and kw.lower() in kw_pool_low]
            if title_hits or len(pool_hits) >= 2:
                matched = title_hits if title_hits else pool_hits[:2]
                urgency = 1.5 if ev["daysUntil"] <= 21 else 1.2
                score += (35 if title_hits else 24) * urgency
                reasons.append(f"📅 D-{ev['daysUntil']} '{ev['title'].split('·')[0].strip()}' ({', '.join(matched[:2])})")

        # (B) 경쟁 채널 다수에서 1.45배+ 터진 핵심 소재가 잡지사 구작 '제목'에 직접 등장할 때만
        hot_title_hits = [kw for kw in hot_multi_kws if len(kw) >= 2 and kw.lower() in title_low]
        if hot_title_hits:
            score += len(hot_title_hits) * 32
            reasons.append(f"🔥 경쟁작 급상승 소재 ({', '.join(hot_title_hits[:2])})")

        if reasons:
            vc = int(r.get("viewCount") or 0)
            br = float(r.get("breakoutRatio") or 1.0)
            score += min(br, 3.5) * 10 + min(vc / 50000.0, 18.0)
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

    # 8) Viewer Questions / Topic Requests (분류 태그 + 추천 키워드 포함)
    viewer_questions = []
    seen_q = set()
    for r in sorted(comp_month + own_recs[:30], key=lambda x: x.get("publishedDate") or "", reverse=True):
        for q_obj in (r.get("questionComments") or []):
            qt = q_obj.get("text") or ""
            if not qt or qt[:28] in seen_q:
                continue
            seen_q.add(qt[:28])
            qtype = q_obj.get("type") or classify_viewer_question(qt) or "curiosity"
            viewer_questions.append({
                "type": qtype,
                "videoId": r["videoId"],
                "channelName": r["channelName"],
                "category": r.get("category") or "talk",
                "videoTitle": r["title"][:60],
                "publishedDate": r["publishedDate"],
                "author": q_obj.get("author") or "시청자",
                "text": qt,
                "likes": int(q_obj.get("likes") or 0),
                "suggestedKeyword": q_obj.get("suggestedKeyword") or extract_question_keyword(qt, r.get("keywords")),
            })
    viewer_questions.sort(key=lambda x: (1 if x["type"] in ("request", "guest_req") else 0, x["likes"], x["publishedDate"]), reverse=True)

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
            "knownOwnGuestsCount": len(own_guests_set),
        },
        "knownOwnGuests": sorted(list(own_guests_set)),
        "breakoutTop": [to_compact(r) for r in breakout_top],
        "freshTopics": fresh_topics,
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
        "viewerQuestions": viewer_questions[:36],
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

    known_own_guests = load_known_own_guests()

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

    # 1) 짝퉁 채널(구독자 0명 등) 강제 재검증 + 미등록 채널 ID 자동 탐색
    quota_hit = False
    try:
        resolve_channel_ids(channels)
    except QuotaExceededError as qe:
        quota_hit = True
        log(f"⚠️ {qe} — 지금까지 찾은 채널과 데이터만 안전하게 저장합니다.")

    vid_cache = {}
    pl_cache = {}
    need_deep_backfill = (last_backfill_date != today_kst) or (len(archive_map) < 200) or (len(own_archive_map) < 150)

    # 2) 검증된 채널들의 업로드 목록 수집 (잡지사는 최대 600편 백필, 경쟁 채널은 50~100편)
    log(f"2단계: 영상 수집 시작 (백필={need_deep_backfill}, 할당량초과={quota_hit})")
    for idx_u, ch in enumerate(channels, 1):
        if quota_hit:
            break
        cid = (ch.get("channelId") or "").strip()
        if not cid.startswith("UC"):
            continue
        is_own = bool(ch.get("isOwnChannel")) or ch.get("category") == "own"
        max_pages = (12 if need_deep_backfill else 1) if is_own else (2 if need_deep_backfill else 1)
        try:
            items = fetch_uploads_videos(cid, vid_cache, pl_cache, max_pages=max_pages)
            log(f"  - [{idx_u}/{len(channels)}] {ch.get('name')}: {len(items)}편 확인")
        except QuotaExceededError as qe:
            quota_hit = True
            log(f"⚠️ {qe} — 영상 수집 중단 후 현재까지 데이터 저장")
            break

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
            if sec < 120:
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

    # 3) 시청자 질문·소재 요청 댓글 확대 수집 (상위 25편, 12시간 쿨다운 = ~25유닛)
    d_month = (now_dt - timedelta(days=30)).strftime("%Y-%m-%d")
    comment_cands = [
        r for r in list(archive_map.values()) + list(own_archive_map.values())
        if (r.get("publishedDate") or "") >= d_month
    ]
    comment_cands.sort(key=lambda x: int(x.get("viewCount") or 0), reverse=True)
    fetched_c = 0
    log("3단계: 시청자 질문·요청 댓글 수집")
    for rec in ([] if quota_hit else comment_cands[:45]):
        if fetched_c >= 25:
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
            rec["questionComments"] = fetch_question_comments(rec["videoId"], fallback_keywords=rec.get("keywords"), max_items=3)
            rec["commentsCheckedAt"] = now_iso
            fetched_c += 1

    # 4) 하루 1회 미등록 급상승 지식·교양 채널 탐색 (24시간 쿨다운)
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
    if need_disc and not quota_hit:
        log("4단계: 미등록 급상승 채널 탐색")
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
            known_own_guests=known_own_guests,
            rising_channels=rising_channels,
            last_discovery_at=last_discovery_at,
            last_backfill_date=last_backfill_date,
        )
    )

    safe_channels = sanitize_utf8(channels)
    with open(CHANNELS_PATH, "w", encoding="utf-8") as f:
        json.dump(safe_channels, f, ensure_ascii=False, indent=2)

    log(f"5단계: 저장 완료 (채널 {len(channels)}개, 경쟁영상 {len(analytics_data.get('archive', {}))}편, 잡지사 {len(analytics_data.get('ownArchive', {}))}편)")
    with open(ANALYTICS_PATH, "w", encoding="utf-8") as af:
        json.dump(analytics_data, af, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
