"""
[단편 소설 태그 추출 유틸리티 (tag_utils.py)]

publish_scene.py와 migrate_tags.py가 공유하는 기본 태그 및 제목 기반 고유 명사 태그 추출 로직입니다.
"""
import re

BASE_TAGS = ["#판타지소설", "#단편소설", "#환상문학"]

VERB_STRIP_REGEX = (
    r'^.*?(?:거래하는|빚는|벼리는|감정하는|잇는|담는|짜\s*넣는|타는|열리는|쓰는|곱씹는|치는|'
    r'고쳐\s*쓰는|파는|고치는|증류하는|다림질하는|뛰는|청소하는|낚는|먹는|울리는|다듬는|'
    r'깁는|삼는|지키는|떠난|수확하는|덜어내는|움직이는|자라는|지어지지\s*않은|걸어야만\s*열리는|'
    r'몰고\s*다니는|몰고다니는|떨어지는|찾아서)\s+'
)

ADJ_STRIP_REGEX = (
    r'^(?:아직|이미|스스로|뒤로|잠든|밤마다|매일|내려가기만\s*하는|3초\s*먼저|'
    r'오만한|시끄러운|낭패\s*본|말\s*많은|늙은|굴러떨어진|삼천\s*살의|비뚤어진|구운|'
    r'구겨진|뚱뚱한|잃어버린|차가운|노래하는|공중에\s*뜬|도망친|결백한|멈춰\s*선|'
    r'가짜|고집불통|허공에\s*뜬|구부러진|뒤늦은|말문\s*막힌|노인|엎질러진|은빛|저주받은|완벽한|가장\s*무거운)\s+'
)

DISCARD_WORDS = {
    '비밀', '참사', '신청', '접수', '불합격', '적발', '감사', '불량', '의무화', '분쟁',
    '청구서', '비극', '한마디', '상담', '조절', '정기', '명령', '규제', '착용', '보안경',
    '마력의', '4항의', '3장', '제3장', '5G', '일흔일곱', '번의', '경고', '잉여', '완벽한'
}


def clean_chunk(text: str) -> str:
    """제목 구절에서 동사/형용사/조사를 제거해 핵심 고유 명사만 남깁니다."""
    text = re.sub(VERB_STRIP_REGEX, '', text)
    text = re.sub(ADJ_STRIP_REGEX, '', text)
    text = re.sub(r'(?<=[가-힣])(?:을|를|과|와|에|로)$', '', text)
    clean = re.sub(r'[^\w가-힣]', '', text)
    if len(clean) > 8:
        m = re.search(r'의([가-힣]{2,6})$', clean)
        if m:
            clean = m.group(1)
        elif len(clean) > 8:
            clean = clean[-6:]
    return clean


def generate_specific_tags(title: str) -> list[str]:
    """단편 소설 제목에서 고유 명사 2종을 추출해 기본 태그 3종과 결합합니다."""
    clean_title = re.sub(r'\(.*?\)', '', title).strip()
    parts = re.split(r'(?:와|과)\s+', clean_title, maxsplit=1)
    specific_tags = []

    if len(parts) == 2:
        for part in parts:
            noun = clean_chunk(part)
            if noun and len(noun) >= 2 and noun not in DISCARD_WORDS and f"#{noun}" not in specific_tags:
                specific_tags.append(f"#{noun}")

    if len(specific_tags) < 2:
        for w in clean_title.split():
            w = re.sub(r'^[^\w가-힣]+|[^\w가-힣]+$', '', w)
            w = re.sub(r'(?:의|은|는|이|가|을|를|과|와|에|로|에서)$', '', w)
            if len(w) >= 2 and w not in DISCARD_WORDS and f"#{w}" not in specific_tags:
                specific_tags.append(f"#{w}")
                if len(specific_tags) >= 2:
                    break

    tags = list(BASE_TAGS)
    for stag in specific_tags[:2]:
        if stag not in tags:
            tags.append(stag)
    return tags
