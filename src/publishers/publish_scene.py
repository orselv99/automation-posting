"""
[단편 소설 자동 포스팅 오케스트레이터 (publish_scene.py)]

주니어 개발자를 위한 파이프라인 및 아키텍처 안내:
1. 마크다운 정제 (Markdown Stripping)가 필요한 이유:
   - 네이버 블로그 스마트에디터 ONE은 벨로그나 티스토리와 달리 마크다운 렌더링을 지원하지 않습니다.
   - LLM이 작성한 마크다운 원고를 그대로 복사하면 `**볼드**`, `### 제목`, `> 인용`, `---` 기호가
     문자 그대로 노출되어 독자의 몰입을 방해하고 가독성을 심각하게 해칩니다.
   - 따라서 정규식(Regex)을 이용해 문법 기호만 깔끔하게 제거하고 순수 줄글로 변환합니다.

2. 서사 흐름에 따른 삽화 위치 분할 ([삽화 삽입 위치]):
   - 단순 기계적인 50:50 중앙 배치는 소설의 기승전결과 어긋나 지루함을 유발합니다.
   - LLM이 원고 작성 시 결정적인 미스터리나 장면이 밝혀지는 순간에 `[삽화 삽입 위치]` 마커를 삽입하고,
     스크립트는 이 마커를 기점으로 본문을 1부와 2부로 자동 분할하여 삽화를 자연스럽게 배치합니다.

3. 발행 후 자동 연계 작업 (Post-Publish Pipelines):
   - 블로그 발행 성공 시:
     1) Google Drive에 구글 문서와 이미지로 백업 (`gdrive_archiver.py`)
     2) 월별 분할 히스토리(`history/{yyyy-mm}.json`)에 발행 이력 실시간 영속화
   - 3회 연속 실패 시: 관리자에게 상세 트레이스백과 함께 실패 알림 이메일 즉시 전송 (`email_notifier.py`)
"""
import re
import sys
import time
import argparse
from pathlib import Path

_ROOT = str(Path(__file__).resolve().parents[2])
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from src.core.email_notifier import send_failure_email
from src.publishers.common import (
    configure_utf8_stdout,
    extract_quote_block,
    clean_markdown_for_naver,
    run_publish_with_retry,
)
from src.publishers.tag_utils import BASE_TAGS, generate_specific_tags

configure_utf8_stdout()

DEFAULT_SCENE_CATEGORY = "Quatsch"
DEFAULT_SCENE_GDRIVE_FOLDER = "__generated__/gemini-hobby-fantasy-scene"

def apply_indent_to_narrative(text: str) -> str:
    """
    화자의 대화문(큰따옴표)과 장면 서술문(지문)을 구분하여,
    서술문 문단의 첫머리에 전각 공백(U+3000, 　) 1칸을 자동으로 적용합니다.
    """
    paragraphs = []
    for p in text.split("\n\n"):
        p_strip = p.strip(" \t\r\n")
        if not p_strip:
            continue
        # 서술문(따옴표로 시작하지 않는 문단)인 경우
        if not p_strip.startswith('"') and not p_strip.startswith('“') and not p_strip.startswith('「') and not p_strip.startswith('『'):
            # 이미 전각 공백이나 들여쓰기가 없는 경우 전각 공백 1칸 삽입
            if not p_strip.startswith('\u3000') and not p_strip.startswith('  '):
                p_strip = '\u3000' + p_strip
        paragraphs.append(p_strip)
    return "\n\n".join(paragraphs)

def format_dialogue_newlines(text: str) -> str:
    """
    화자의 대사(따옴표)와 장면 서술문이 한 줄에 붙어 있는 경우,
    가독성을 위해 독립된 문단으로 안전하게 줄바꿈을 분리합니다.
    - 서술문 끝(.!?) 뒤에 바로 시작 따옴표(")가 이어지는 경우 줄바꿈 분리
    - 닫는 따옴표(") 뒤에 바로 한글/영문 서술문이 이어지는 경우 줄바꿈 분리
    """
    # 1. 서술문 뒤에 바로 따옴표 대사가 붙은 경우: 예) ...했다. "대사..." -> 줄바꿈
    text = re.sub(r'([.!?])\s+(")', r'\1\n\n\2', text)
    # 2. 따옴표 대사 뒤에 바로 서술문이 붙은 경우: 예) "대사..." 그는 말했다. -> 줄바꿈
    text = re.sub(r'(")\s+([가-힣A-Za-z0-9])', r'\1\n\n\2', text)
    return text

def parse_story_markdown(file_path: Path):
    """
    작성된 소설 마크다운 파일에서 제목, 태그, 본문(삽화 기준 전/후반부)을 파싱하여 정제합니다.
    """
    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read()

    # 1. 제목(Title) 추출
    title = "오늘의 환상 단편"
    title_match = re.search(r"-\s*\*?제목:?\*?\s*(.+)", content)
    if title_match:
        title = title_match.group(1).strip()
    else:
        header_match = re.search(r"^#+\s*(.+)", content, re.MULTILINE)
        if header_match:
            title = header_match.group(1).strip()
    title = clean_markdown_for_naver(title)

    # 2. 태그(Tags) 추출 및 규격화
    extracted_tags = []
    tag_match = re.search(r"\*?태그:?\*?\s*(.+)", content)
    if tag_match:
        raw_tags = tag_match.group(1)
        for t in raw_tags.split():
            clean_t = t.strip().replace(",", "")
            if clean_t.startswith("#"):
                extracted_tags.append(clean_t)
            elif clean_t:
                extracted_tags.append(f"#{clean_t}")

    # 공통 고정 태그와 특정 맞춤 태그 분리
    specific_tags = [t for t in extracted_tags if t not in BASE_TAGS and t not in ["#Quatsch", "#웹소설", "#소설연재"]]
    if not specific_tags:
        final_tags = generate_specific_tags(title)
    else:
        # 기본 태그 3종 + 고유 태그 2~3종 결합
        final_tags = list(BASE_TAGS)
        for stag in specific_tags[:3]:
            if stag not in final_tags:
                final_tags.append(stag)

    # 3. 소설 본문 영역 분리
    story_section = content
    if "### 2." in content:
        story_section = content.split("### 2.")[1]
    elif "### 2" in content:
        story_section = content.split("### 2")[1]

    # '마스터피스 단편 소설' 헤더 텍스트 라인 제거
    story_section = re.sub(r"^\s*마스터피스\s*단편\s*소설[^\n]*\n+", "", story_section)

    # 본문 끝에 붙은 구분선 및 태그 영역 제거
    if "---" in story_section:
        story_section = story_section.split("---")[0]
    if "태그:" in story_section:
        story_section = story_section.split("태그:")[0]

    # [인용구] 블록 추출 및 본문에서 분리
    quote, story_section = extract_quote_block(story_section)

    # [삽화 삽입 위치] 마커를 기준으로 본문을 전반부와 후반부로 분할
    parts = re.split(r"\[(?:삽화 삽입 위치|삽화 위치|삽화|ILLUSTRATION_HERE)\]", story_section, flags=re.IGNORECASE)
    if len(parts) >= 2:
        raw_part1 = parts[0].strip(" \t\r\n")
        raw_part2 = parts[1].strip(" \t\r\n")
    else:
        # 마커가 누락된 경우 문단 단위로 절반 위치를 계산하여 분할
        paragraphs = [p for p in story_section.strip(" \t\r\n").split("\n\n") if p.strip(" \t\r\n")]
        mid = len(paragraphs) // 2
        raw_part1 = "\n\n".join(paragraphs[:mid])
        raw_part2 = "\n\n".join(paragraphs[mid:])

    # 화자 대화문(따옴표)과 서술문 간 줄바꿈 자동 정규화
    raw_part1 = format_dialogue_newlines(raw_part1)
    raw_part2 = format_dialogue_newlines(raw_part2)

    # 각 파트별 마크다운 기호 최종 제거
    part1 = clean_markdown_for_naver(raw_part1)
    part2 = clean_markdown_for_naver(raw_part2)

    # 서술문 문단 첫 줄 전각 공백(U+3000) 들여쓰기 자동 적용
    part1 = apply_indent_to_narrative(part1)
    part2 = apply_indent_to_narrative(part2)

    return title, quote, part1, part2, final_tags

def main():
    """
    CLI 진입점: 인자 파싱 및 3회 재시도 발행 루프 실행
    """
    parser = argparse.ArgumentParser(description="생성된 소설 마크다운과 삽화를 네이버 블로그에 3회 재시도 발행합니다.")
    parser.add_argument("--story", required=True, help="소설 마크다운(.md) 파일 경로")
    parser.add_argument("--image", required=True, help="삽화 이미지(.png) 파일 경로")
    parser.add_argument("--category", default=DEFAULT_SCENE_CATEGORY, help=f"네이버 블로그 카테고리명 (기본: {DEFAULT_SCENE_CATEGORY})")
    parser.add_argument("--gdrive-folder", default=DEFAULT_SCENE_GDRIVE_FOLDER, help=f"Google Drive 아카이빙 폴더 경로 (기본: {DEFAULT_SCENE_GDRIVE_FOLDER})")
    parser.add_argument("--headless", action="store_true", help="브라우저 창을 띄우지 않고 백그라운드에서 실행")
    parser.add_argument("--update-log-no", default=None, help="기존 발행 글 번호(logNo)를 지정하면 새 글 대신 해당 글을 수정 재발행")
    args = parser.parse_args()

    story_path = Path(args.story)
    image_path = Path(args.image)

    # 원고 파일 존재 여부 방어 검사
    if not story_path.exists():
        err_msg = f"소설 원고 파일을 찾을 수 없습니다: {story_path}"
        print(f"Error: {err_msg}")
        send_failure_email(
            schedule_title="Daily Naver Blog Fantasy Scene",
            error_message=err_msg
        )
        sys.exit(1)

    title, quote, part1, part2, tags = parse_story_markdown(story_path)

    # [전처리] 삽화 배경색 #ece0c6 정밀 보정 (블로그 스킨 이음새 제거)
    if image_path.exists():
        try:
            from src.media.image_bg_normalizer import normalize_background
            normalize_background(image_path)
        except Exception as berr:
            print(f"[-] 배경색 보정 알림 (원본 유지): {berr}")
    print(f"[*] 파싱 및 정제된 제목: {title}")
    if quote:
        print(f"[*] 감지된 인용구: '{quote.get('text')}' (출처: {quote.get('source')})")
    else:
        print("[*] 인용구 없음 (인메디아스 레스 / 본문 직결형 서두)")
    print(f"[*] 본문 1부 길이: {len(part1)}자 (서술문 들여쓰기 및 줄바꿈 완료)")
    print(f"[*] 본문 2부 길이: {len(part2)}자 (서술문 들여쓰기 및 줄바꿈 완료)")
    print(f"[*] 규격화된 태그 목록 (기본 3종 + 특정 2~3종): {tags}")

    quote_header = f"[{quote['text']}\n{quote['source']}]\n\n" if quote else ""
    full_content = f"{quote_header}{part1}\n\n[삽화]\n\n{part2}\n\n태그: {' '.join(tags)}"

    run_publish_with_retry(
        label="단편 소설",
        publish_kwargs={
            "title": title,
            "body_part1": part1,
            "image_path": str(image_path),
            "body_part2": part2,
            "tags": tags,
            "quote": quote,
            "category_name": args.category,
            "headless": args.headless,
            "update_log_no": args.update_log_no,
        },
        archive_kwargs={
            "title": title,
            "story_content": full_content,
            "image_path": str(image_path),
            "folder_path": args.gdrive_folder,
            "subfolder_per_post": True,
            "schedule_title": "Google Drive Archiving - Daily Fantasy Scene",
        },
        history_record={
            "date": time.strftime("%Y-%m-%d"),
            "title": title,
            "tags": tags,
            "story_file": str(story_path),
            "image_file": str(image_path),
            "published_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        },
        history_subdir="fantasy_scene",
        failure_schedule_title="Daily Naver Blog Fantasy Scene",
    )

if __name__ == "__main__":
    main()
