"""
[해외 AI 기술 해설(Klartext) 자동 포스팅 오케스트레이터 (publish_ai_tech.py)]

주요 역할:
1. 로컬 저장 규격:
   - 경로: ./generated/ai_tech/{yyyy-mm}/{dd}/
   - 파일: {dd}-{title}.md, 선택적 이미지 {dd}-{title}-{index}.(png|jpg|jpeg|webp)
2. 유연한 이미지 지원 (0~N장):
   - 본문 내 `[이미지:1]`, `[이미지:2]` 마커가 있으면 텍스트/이미지 세그먼트로 분할하고,
     이미지가 필요 없는 글은 텍스트 단독으로 깔끔하게 발행합니다.
   - 원문 이미지를 보존하기 위해 배경색 보정(`--normalize-bg`)은 AI 생성 삽화에만 선택 적용합니다.
3. 발행 및 연계 파이프라인:
   - 네이버 블로그 `Klartext` 카테고리 발행 (`naver_publisher.py`)
   - Google Drive `__generated__/gemini-hobby-ai-tech/{yyyy-mm-dd} - {title}/` 아카이빙 (`gdrive_archiver.py`)
   - 월별 발행 기록(`history/ai_tech/{yyyy-mm}.json`) 저장 (`history_manager.py`)
   - 3회 연속 실패 시 이메일 알림 발송 (`email_notifier.py`)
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
    SECTION_HEADING_STYLE,
    SUBHEADING_STYLE,
    configure_utf8_stdout,
    extract_quote_block,
    clean_markdown_for_naver,
    discover_numbered_images,
    format_section_headings,
    run_publish_with_retry,
)

configure_utf8_stdout()

DEFAULT_AI_TECH_CATEGORY = "Klartext"
DEFAULT_AI_TECH_GDRIVE_FOLDER = "__generated__/gemini-hobby-ai-tech"
MAX_TAGS = 10
HEADING_PREFIX = "▎"

HEADING_PATTERN = re.compile(
    r"^[ \t]*\[(한눈에[ \t]*보기|배경과[ \t]*문제|핵심[ \t]*원리[ \t]*쉽게[ \t]*풀기|실전[ \t]*활용과[ \t]*의미|원문[ \t]*출처)\][ \t]*$",
    flags=re.MULTILINE,
)
POINT_PATTERN = re.compile(r"^[ \t]*(POINT[ \t]+\d+\..+?)[ \t]*$", flags=re.MULTILINE)


def format_ai_tech_headings(text: str) -> tuple[str, list[str], list[str]]:
    return format_section_headings(text, HEADING_PATTERN, POINT_PATTERN, prefix=HEADING_PREFIX)


def discover_post_images(post_path: Path, explicit_images: list[str] = None) -> dict[int, Path]:
    return discover_numbered_images(post_path, explicit_images)


def parse_ai_tech_markdown(file_path: Path, image_map: dict[int, Path]):
    """AI 기술 해설 마크다운 파일을 파싱하여 제목, 원문 URL, 인용구, 세그먼트, 태그 등을 반환합니다."""
    content = file_path.read_text(encoding="utf-8")

    title = "오늘의 AI 기술 해설"
    title_match = re.search(r"-\s*\*?제목:?\*?\s*(.+)", content)
    if title_match:
        title = title_match.group(1).strip()
    else:
        header_match = re.search(r"^#+\s*(.+)", content, re.MULTILINE)
        if header_match:
            title = header_match.group(1).strip()
    title = clean_markdown_for_naver(title)

    source_url = ""
    url_match = re.search(r"(?:원문\s*URL|링크)\s*:\s*(https?://\S+)", content)
    if url_match:
        source_url = url_match.group(1).strip()

    source_date = ""
    date_match = re.search(r"(?:원문\s*발행일|발행일)\s*:\s*(\d{4}-\d{2}-\d{2})", content)
    if date_match:
        source_date = date_match.group(1).strip()

    topic_area = ""
    area_match = re.search(r"-\s*\*?주제\s*영역:?\*?\s*(.+)", content)
    if area_match:
        topic_area = clean_markdown_for_naver(area_match.group(1).strip())

    # 100% 본문 맞춤 태그 (고정 태그 없음, 최대 10개, 순서 유지 중복 제거)
    final_tags = []
    tag_match = re.search(r"\*?태그:?\*?\s*(.+)", content)
    if tag_match:
        for t in tag_match.group(1).split():
            clean_t = t.strip().replace(",", "")
            if not clean_t:
                continue
            tag_val = clean_t if clean_t.startswith("#") else f"#{clean_t}"
            if tag_val not in final_tags:
                final_tags.append(tag_val)
            if len(final_tags) >= MAX_TAGS:
                break

    body_section = content
    if "### 2." in content:
        body_section = content.split("### 2.", 1)[1]
    elif "### 2" in content:
        body_section = content.split("### 2", 1)[1]

    body_section = re.sub(r"^\s*AI\s*기술\s*해설\s*본문[^\n]*\n+", "", body_section)

    if "태그:" in body_section:
        body_section = body_section.split("태그:", 1)[0]

    # Klartext는 인용구 블록을 사용하지 않음 (실수로 포함된 경우 안전 제거)
    _, body_section = extract_quote_block(body_section)
    quote = None
    body_section, detected_headings, detected_points = format_ai_tech_headings(body_section)

    marker_pattern = re.compile(r"\[이미지\s*:\s*(\d+)(?:\s*[:,\s]\s*(대표|thumbnail))?\]", flags=re.IGNORECASE)
    segments = []
    archive_lines = []
    if quote:
        q_src = f"\n{quote['source']}" if quote.get("source") else ""
        archive_lines.append(f"[{quote['text']}{q_src}]")

    pos = 0
    used_image_paths = []
    rep_image_pos = None
    for m in marker_pattern.finditer(body_section):
        text_chunk = body_section[pos:m.start()].strip(" \t\r\n")
        if text_chunk:
            cleaned_chunk = clean_markdown_for_naver(text_chunk)
            if cleaned_chunk:
                segments.append({"type": "text", "content": cleaned_chunk})
                archive_lines.append(cleaned_chunk)

        img_idx = int(m.group(1))
        is_rep = bool(m.group(2))
        img_path = image_map.get(img_idx)
        if img_path and img_path.exists():
            segments.append({"type": "image", "path": str(img_path), "index": img_idx, "is_rep": is_rep})
            used_image_paths.append(str(img_path))
            if is_rep:
                rep_image_pos = len(used_image_paths)
            rep_tag = " [대표]" if is_rep else ""
            archive_lines.append(f"[이미지 {img_idx}{rep_tag}: {img_path.name}]")
        else:
            print(f"[!] 경고: [이미지:{img_idx}] 마커에 해당하는 이미지 파일을 찾지 못했습니다.")

        pos = m.end()

    tail_chunk = body_section[pos:].strip(" \t\r\n")
    if tail_chunk:
        cleaned_tail = clean_markdown_for_naver(tail_chunk)
        if cleaned_tail:
            segments.append({"type": "text", "content": cleaned_tail})
            archive_lines.append(cleaned_tail)

    # 히스토리 참조용 1~2줄 핵심 요약 추출 ([한눈에 보기] 첫 문단 기준)
    summary = ""
    summary_match = re.search(r"(?:▎|✦)?\s*한눈에\s*보기\s*\n+(.+?)(?:\n\n|\Z)", body_section, flags=re.DOTALL)
    if summary_match:
        summary = clean_markdown_for_naver(summary_match.group(1)).replace("\n", " ").strip()[:240]

    archive_lines.append(f"태그: {' '.join(final_tags)}")
    archive_text = "\n\n".join(archive_lines)

    meta = {
        "source_url": source_url,
        "source_date": source_date,
        "topic_area": topic_area,
        "summary": summary,
        "thumbnail_index": rep_image_pos,
    }
    return title, meta, quote, segments, final_tags, used_image_paths, archive_text, detected_headings, detected_points


def main():
    parser = argparse.ArgumentParser(description="해외 AI 기술 해설 포스팅을 네이버 블로그(Klartext)에 발행하고 Google Drive에 아카이빙합니다.")
    parser.add_argument("--post", required=True, help="AI 기술 해설 마크다운(.md) 파일 경로")
    parser.add_argument("--images", nargs="*", default=None, help="이미지 경로 목록 (선택, 생략 시 {stem}-{index}.* 자동 탐지)")
    parser.add_argument("--category", default=DEFAULT_AI_TECH_CATEGORY, help=f"발행할 네이버 블로그 카테고리 (기본값: {DEFAULT_AI_TECH_CATEGORY})")
    parser.add_argument("--gdrive-folder", default=DEFAULT_AI_TECH_GDRIVE_FOLDER, help=f"Google Drive 아카이빙 폴더 경로 (기본값: {DEFAULT_AI_TECH_GDRIVE_FOLDER})")
    parser.add_argument("--normalize-bg", action="store_true", help="AI 생성 삽화인 경우 #ece0c6 배경색 보정 적용 (원문 사진에는 생략)")
    parser.add_argument("--headless", action="store_true", help="브라우저 창을 띄우지 않고 백그라운드 실행")
    parser.add_argument("--update-log-no", default=None, help="기존 발행 글 번호(logNo)를 지정하면 새 글 대신 해당 글을 수정 재발행")
    parser.add_argument("--thumbnail-index", type=int, default=None, help="대표(썸네일) 이미지로 지정할 본문 이미지 순번 (1-based, 미지정 시 [이미지:N:대표] 마커 사용)")
    parser.add_argument("--dry-run", action="store_true", help="실제 발행·아카이빙 없이 파싱 결과와 이미지 매핑만 검증")
    args = parser.parse_args()

    post_path = Path(args.post)
    if not post_path.exists():
        err_msg = f"AI 기술 해설 원고 파일을 찾을 수 없습니다: {post_path}"
        print(f"Error: {err_msg}")
        if not args.dry_run:
            send_failure_email(
                schedule_title="Daily Naver Blog AI Tech",
                error_message=err_msg,
            )
        sys.exit(1)

    image_map = discover_post_images(post_path, args.images)
    title, meta, quote, segments, tags, used_images, archive_text, headings, point_headings = parse_ai_tech_markdown(post_path, image_map)

    print("=" * 64)
    print(f"[*] 제목: {title}")
    if meta.get("topic_area"):
        print(f"[*] 주제 영역: {meta['topic_area']}")
    if meta.get("source_date"):
        print(f"[*] 원문 발행일: {meta['source_date']}")
    if meta.get("source_url"):
        print(f"[*] 원문 URL: {meta['source_url']}")
    if meta.get("summary"):
        print(f"[*] 히스토리 요약: {meta['summary'][:80]}...")
    print(f"[*] 발행 카테고리: {args.category}")
    print(f"[*] Google Drive 경로: {args.gdrive_folder}")
    if quote:
        print(f"[*] 인용구 ({quote.get('style') or '랜덤'}): {quote.get('text')} ({quote.get('source')})")
    print(f"[*] 머리글 스타일 대상 ({len(headings)}개): {headings}")
    print(f"[*] POINT 소제목 스타일 대상 ({len(point_headings)}개): {point_headings}")
    thumbnail_index = args.thumbnail_index or meta.get("thumbnail_index")
    print(f"[*] 감지된 세그먼트 수: {len(segments)}개 (이미지 {len(used_images)}장, 대표 이미지: {f'#{thumbnail_index}' if thumbnail_index else '기본(첫 번째)'})")
    for i, seg in enumerate(segments, start=1):
        if seg["type"] == "text":
            preview = seg["content"].replace("\n", " ")[:55]
            print(f"    {i}. [TEXT] ({len(seg['content'])}자) {preview}...")
        else:
            print(f"    {i}. [IMAGE #{seg.get('index')}] {seg['path']}")
    print(f"[*] 태그 ({len(tags)}종): {tags}")
    print("=" * 64)

    if args.dry_run:
        print("\n[DRY-RUN] 파싱 및 이미지 매핑 검증 완료! 실제 발행 및 아카이빙은 수행하지 않았습니다.")
        return

    if args.normalize_bg and used_images:
        try:
            from src.media.image_bg_normalizer import normalize_images
            normalize_images(used_images)
        except Exception as berr:
            print(f"[-] 배경색 보정 알림 (원본 유지): {berr}")

    run_publish_with_retry(
        label=f"'{args.category}' AI 기술 해설",
        publish_kwargs={
            "title": title,
            "body_segments": segments,
            "tags": tags,
            "quote": quote,
            "category_name": args.category,
            "headless": args.headless,
            "update_log_no": args.update_log_no,
            "thumbnail_index": thumbnail_index,
            "heading_groups": [
                (headings, SECTION_HEADING_STYLE),
                (point_headings, SUBHEADING_STYLE),
            ],
        },
        archive_kwargs={
            "title": title,
            "story_content": archive_text,
            "image_paths": used_images,
            "folder_path": args.gdrive_folder,
            "subfolder_per_post": True,
            "schedule_title": "Google Drive Archiving - Daily AI Tech",
        },
        history_record={
            "date": time.strftime("%Y-%m-%d"),
            "title": title,
            "topic_area": meta.get("topic_area", ""),
            "source_date": meta.get("source_date", ""),
            "source_url": meta.get("source_url", ""),
            "summary": meta.get("summary", ""),
            "category": args.category,
            "tags": tags,
            "post_file": str(post_path),
            "image_files": used_images,
            "published_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        },
        history_subdir="ai_tech",
        failure_schedule_title="Daily Naver Blog AI Tech",
    )


if __name__ == "__main__":
    main()
