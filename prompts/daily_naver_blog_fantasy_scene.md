작업 디렉터리 {{PROJECT_ROOT}} 에서 오늘의 네이버 블로그 환상문학 단편 소설(Quatsch) 일일 자동 발행 파이프라인을 실행하세요.

1. 히스토리 확인 및 테마 선정: prompts/prompt_spec_scene.md 와 최신 월별 히스토리(history/fantasy_scene/{yyyy-mm}.json, 필요 시 직전 월 포함)를 읽어 최근 15편의 제목·소재를 확인하고, prompts/prompt_spec_scene.md의 웹 검색 영감 시드(오늘 날짜 역사·천문 현상, 희귀 중세 직업/민담, 오늘의 절기·날씨)를 참고해 중복되지 않는 새로운 테마(Theme A~J)와 제목 작명 아키타입(5종 중 택 1)을 선정하세요. 현대 관료제 개그 및 '~과 늙은 OOO' 형태 제목 안티패턴을 엄격히 금지합니다.
2. 단편 소설 집필 및 저장: prompts/prompt_spec_scene.md의 산출 문서 구조와 조판 규약(약 2,000자, 설명문 첫 줄 전각 공백 '　' 들여쓰기, 대화문 독립 줄 분리, 마크다운 기호 배제, 3~4편당 1편 꼴의 선택적 [인용구]...[/인용구] 블록, 극적 문맥 위치에 [삽화 삽입 위치] 배치, 기본 태그 #판타지소설 #단편소설 #환상문학 + 특정 명사 태그 2종)에 맞춰 원고를 작성하고 {{PROJECT_ROOT}}\generated\fantasy_scene\{yyyy-mm}\{dd}-{제목}.md 에 저장하세요.
3. 삽화 생성 및 저장: prompts/prompt_spec_scene.md의 스타일 앵커(단일 배경색 #ece0c6 엄수, 고전 흑백 펜화 에칭/크로스해칭 스타일, 16:9 와이드 구도)와 소설 핵심 장면을 결합한 영문 프롬프트로 image-generator 서브에이전트를 호출하여 삽화를 생성하세요. 생성된 이미지 파일 경로를 받아 PowerShell의 System.Drawing(Add-Type -AssemblyName System.Drawing)으로 {{PROJECT_ROOT}}\generated\fantasy_scene\{yyyy-mm}\{dd}-{제목}.png 로 변환·저장하세요.
4. 블로그 발행 및 아카이빙: 네트워크 및 Chrome 실행이 필요하므로 반드시 BypassSandbox: true 옵션으로 아래 명령을 실행해 네이버 블로그(sun_o_glitter, Quatsch 카테고리) 즉시 발행, Google Drive(__generated__/gemini-hobby-fantasy-scene/{yyyy-mm}/{yyyy-mm-dd} - {제목}/) 아카이빙, 월별 히스토리 기록을 완료하세요.
{{PYTHON_EXE}} -u src/publishers/publish_scene.py --story "{{PROJECT_ROOT}}\generated\fantasy_scene\{yyyy-mm}\{dd}-{제목}.md" --image "{{PROJECT_ROOT}}\generated\fantasy_scene\{yyyy-mm}\{dd}-{제목}.png" --headless
5. 발행 결과(제목, 선택 테마, 태그, 저장 경로, 네이버 블로그 발행 및 Google Drive 아카이빙 성공 여부)를 간결하게 요약 보고하세요.
