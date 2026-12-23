# Naver Blog Daily Automation

네이버 블로그 3개 카테고리(`Quatsch`, `Rezept`, `Klartext`)의 원고 발행, 스마트에디터 ONE 서식 적용, Google Drive 아카이빙, 월별 히스토리 기록 및 장애 이메일 알림을 자동화하는 프로젝트입니다.

## 파이프라인 구성

| 카테고리 | 주제 | 일일 스케줄 (KST) | 발행 스크립트 | Google Drive 아카이빙 경로 |
|---|---|---|---|---|
| `Quatsch` | 환상문학 단편 소설 + 펜화 삽화 1장 | 09:00 | `src/publishers/publish_scene.py` | `__generated__/gemini-hobby-fantasy-scene/{yyyy-mm}/{yyyy-mm-dd} - {title}/` |
| `Rezept` | 판타지 코미디 레시피 + 수채화 삽화 4장 | 09:15 | `src/publishers/publish_recipe.py` | `__generated__/gemini-hobby-fantasy-recipe/{yyyy-mm}/{yyyy-mm-dd} - {title}/` |
| `Klartext` | 최근 3개월 AI 연관 이슈·테크·게임/콘텐츠 쉬운 해설 + 원문 시각화 자료 한국어 재구성 · 개념 삽화 | 09:30 | `src/publishers/publish_ai_tech.py` | `__generated__/gemini-hobby-ai-tech/{yyyy-mm}/{yyyy-mm-dd} - {title}/` |

## 디렉터리 구조

```text
.
├── src/
│   ├── core/
│   │   ├── config_loader.py       # .env / config.json 통합 로더 및 PROJECT_ROOT 기준 경로 해석
│   │   ├── history_manager.py     # 월별 발행 이력(history/{type}/{yyyy-mm}.json) 관리
│   │   ├── gdrive_archiver.py     # Google Drive 문서·이미지 아카이빙 (3회 재시도)
│   │   └── email_notifier.py      # 3회 연속 실패 시 Gmail 알림 및 failure_alerts.log 기록
│   ├── naver/
│   │   ├── naver_publisher.py     # Playwright 기반 스마트에디터 ONE 자동 작성·발행
│   │   └── editor_style.py        # 본문 서식(폰트·크기·색상·정렬·줄간격) 및 소제목 스타일 제어
│   ├── media/
│   │   ├── image_bg_normalizer.py # 삽화 배경색 #ece0c6 보정 (Windows System.Drawing)
│   │   └── render_chart.py        # HTML/SVG 차트 → 고해상도 PNG 렌더러
│   ├── publishers/
│   │   ├── common.py              # 발행기 공용 유틸(마크다운 정제, 인용구/이미지 탐색, 재시도 파이프라인)
│   │   ├── tag_utils.py           # 단편 소설 제목 기반 고유 명사 태그 추출기
│   │   ├── publish_scene.py       # Quatsch 단편 소설 발행 CLI
│   │   ├── publish_recipe.py      # Rezept 판타지 레시피 발행 CLI
│   │   └── publish_ai_tech.py     # Klartext AI 기술 해설 발행 CLI
│   └── tools/
│       ├── setup_automations.py   # 새 PC 온보딩용 Antigravity 스케줄 자동화 일괄 설치/동기화
│       ├── login_naver.py         # 전용 Chrome 프로필(chrome_profile/) 네이버 1회 로그인
│       ├── gdrive_auth.py         # Google Drive OAuth 2.0 1회 인증 (gdrive_token.json 생성)
│       └── migrate_tags.py        # 기존 포스팅 태그·서식 일괄 마이그레이션 도구
├── prompts/                       # Antigravity 자동화 프롬프트 템플릿 및 카테고리별 규격서(prompt_spec_*.md)
├── history/                       # 월별 발행 기록 (git 추적)
├── generated/                     # 로컬 생성 원고·이미지·로그 (gitignored)
├── config.json / .env.example     # 설정 스키마 및 환경변수 템플릿
└── requirements.txt               # Python 의존성
```

---

## 새 PC 온보딩 및 자동화 마이그레이션 (Onboarding)

다른 PC에서 저장소를 내려받아 기존 PC와 동일하게 자동화까지 이전하는 절차입니다.

### 1. 저장소 클론 및 Python 환경 구성

```powershell
git clone <REPO_URL>
cd artifact_1

python -m pip install -r requirements.txt
python -m playwright install chromium
```

### 2. 시크릿 및 환경변수 준비 (git 미추적 파일)

아래 파일들은 `.gitignore` 대상이므로 새 PC에서 직접 생성하거나 안전하게 복사해야 합니다.

1. `.env.example`을 복사해 `.env`를 생성하고 실제 값(`BLOG_ID`, `EMAIL_RECIPIENT`, `EMAIL_SENDER`, `GMAIL_APP_PASSWORD`)을 입력합니다.
2. Google Cloud OAuth 클라이언트 파일(`client_secret*.json`)을 프로젝트 루트에 배치합니다.

### 3. 1회 인증 수행 (네이버 세션 & Google Drive 토큰)

```powershell
# 1) 전용 Chrome 프로필(chrome_profile/)을 띄워 네이버 로그인 완료 후 창 닫기
python src/tools/login_naver.py

# 2) Google Drive OAuth 인증 완료 (프로젝트 루트에 gdrive_token.json 생성)
python src/tools/gdrive_auth.py
```

### 4. Antigravity 스케줄 자동화 설치/동기화

현재 PC의 프로젝트 경로와 Python 실행 경로를 자동 감지하여 `~/.gemini/config/sidecars/` 아래에 3종의 일일 자동화를 일괄 등록합니다.

```powershell
# 생성될 설정 미리보기
python src/tools/setup_automations.py --dry-run

# 실제 설치/갱신 (3종 자동화 생성)
python src/tools/setup_automations.py
```

- 설치되는 자동화 3종:
  - `Daily Naver Blog Fantasy Scene` (매일 09:00 KST)
  - `Daily Naver Blog Fantasy Recipe` (매일 09:15 KST)
  - `Daily Naver Blog AI Tech` (매일 09:30 KST)
- **샌드박스 우회(`BypassSandbox: true`) 및 권한 설정**:
  - Windows 샌드박스에서는 Chrome(Playwright) 실행과 외부 네트워크 요청이 차단되므로, `setup_automations.py`가 아래 명령들에 대해 `command(...)`와 `unsandboxed(...)` 권한을 함께 등록하며 프롬프트에서도 `BypassSandbox: true` 실행을 명시합니다.
    - 공용: `publish_scene.py`, `publish_recipe.py`, `publish_ai_tech.py`, `Add-Type` (이미지 변환)
    - `Klartext` 전용 추가: `render_chart.py` (로컬 Chrome 차트 PNG 렌더링), `curl.exe -sI` (검색 리다이렉트 URL 검증), `curl.exe -sL` (원본 차트 임시 다운로드)
  - 자동화 실행 중 명령이 자동 거부(auto-denied)되면 `python src/tools/setup_automations.py`를 다시 실행해 `sidecar.json`의 `unsandboxed(...)` 권한을 최신 상태로 동기화한 뒤, **Automations** 대시보드에서 권한을 확인하세요.
- 설치 후 Antigravity **Automations** 대시보드에서 3종 자동화가 활성화되어 있는지 확인하세요.
- **중복 발행 주의**: 두 대의 PC에서 동시에 스케줄을 켜 두면 같은 날 글이 중복 발행됩니다. 이전 완료 후 기존 PC의 자동화는 비활성화하세요.
- 프롬프트(`prompts/*.md`)가 업데이트되어 `git pull`을 받은 뒤에도 `python src/tools/setup_automations.py`만 다시 실행하면 로컬 자동화가 최신 내용으로 동기화됩니다.

---

## 수동 실행 가이드

```powershell
# 단편 소설 발행 (Quatsch)
python src/publishers/publish_scene.py --story "./generated/fantasy_scene/2026-12/16-제목.md" --image "./generated/fantasy_scene/2026-12/16-제목.png" --headless

# 판타지 레시피 발행 (Rezept, --dry-run으로 파싱·이미지 매핑 사전 검증 가능)
python src/publishers/publish_recipe.py --recipe "./generated/fantasy_recipe/2026-12/16/16-제목.md" --headless

# AI 기술 해설 발행 (Klartext, AI 생성 삽화 사용 시에만 --normalize-bg 추가)
python src/publishers/publish_ai_tech.py --post "./generated/ai_tech/2026-12/16/16-제목.md" --headless

# 이미 발행된 글 첨삭 후 제자리 수정 재발행 (3종 발행기 모두 --update-log-no 지원)
python src/publishers/publish_ai_tech.py --post "./generated/ai_tech/2026-12/17/17-제목.md" --update-log-no 224519846607 --headless
python src/publishers/publish_recipe.py --recipe "./generated/fantasy_recipe/2026-12/17/17-제목.md" --update-log-no <글번호> --headless
python src/publishers/publish_scene.py --story "./generated/fantasy_scene/2026-12/17-제목.md" --image "./generated/fantasy_scene/2026-12/17-제목.png" --update-log-no <글번호> --headless

# HTML/SVG 차트 → PNG 변환
python src/media/render_chart.py --html "./tmp_chart.html" --output "./generated/ai_tech/2026-12/16/16-제목-1.png"

# 기존 포스팅 서식/태그 마이그레이션
python src/tools/migrate_tags.py --dry-run
```
