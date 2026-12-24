# Sprite Lab MCP

기존 사이트와 같은 계정·단일 FIFO 대기열·결과 저장소를 사용하는 MCP 연결이다. 공식 Python SDK 2.3.0, JSON 응답을 사용하는 Streamable HTTP를 제공한다.

## 노트북에서 연결

1. 사이트에 로그인하고 **계정 설정 → AI 도구 연결 · MCP**를 연다.
2. 연결 이름·유효 기간·생성 허용 여부를 정하고 **연결키 만들기**를 누른다. 본인의 스프라이트만 접근한다. 키는 한 번만 표시한다.
3. **설정 복사**로 아래 형태의 설정을 연결할 AI 앱에 등록한다. 아래는 비밀정보가 없는 예시다. 앱별 설정 파일 형식은 해당 클라이언트 지침을 따른다.

```json
{
  "mcpServers": {
    "spriteLab": {
      "url": "https://bcsd-nai.mywire.org:18444/mcp",
      "headers": {"Authorization": "Bearer YOUR_SPRITE_LAB_KEY"}
    }
  }
}
```

이 구현은 직접 발급한 Bearer 키를 지원한다. 자동 OAuth 로그인/동적 클라이언트 등록은 제공하지 않는다. 키를 공개 저장소나 대화에 붙이지 않는다. 연결 해제·키 만료·계정 정지·비밀번호 변경은 키와 그 키로 발급한 다운로드 링크를 무효화한다.

요청 예: “이 원화의 장비와 방향을 확인하고 편안한 idle 하나를 만들어줘. 원본과 투명 시트, GIF도 받아줘.” 클라이언트가 원화를 분석하고 프롬프트를 작성한다. MCP 자체는 별도 이미지 분석 모델을 호출하지 않는다.

## 도구

| 도구 | 기능 |
|---|---|
| `get_service_status` | 엔진·모델·누끼 준비 상태. 엔진을 켜거나 생성하지 않음 |
| `list_motion_presets` | 인간형 11종 동작 초안과 장비 호환 정보 |
| `list_sprites` | 본인 스프라이트 작업 목록, 보존 원화 여부 |
| `inspect_sprite_reference` | 본인 작업의 원화 확인. 과거 작업은 준비된 회색 캔버스일 수 있음 |
| `create_sprite_animation` | 이미지 base64 또는 본인 `source_job_id`로 기존 생성 큐에 한 건 등록 |
| `get_sprite_job` | 해당 작업의 단계·진행 조회 |
| `get_sprite_result` | 원본/가공 MP4, 원본/투명 시트, GIF, ZIP, 설정·타이밍 다운로드 |
| `reprocess_sprite_sheet` | 기존 영상에서 재추출·누끼 재처리. 새 영상 생성 없음, 이전 출력 보존 |
| `cancel_queued_sprite` | 본인의 아직 대기 중인 작업만 취소. 활성 GPU 작업 중단 없음 |

프롬프트 `sprite_motion_brief`는 원화 보존·무기·동작 작성 원칙을 제공한다. 프리셋은 품질 보장된 레시피가 아니다. 이미지를 보고 실제 장비와 방향을 확인해야 한다.

## 생성 계약

- `request_id`: 호출자가 만드는 8~100자 영문·숫자·`_`·`-`. 같은 사용자/ID/설정으로 재호출하면 같은 작업을 돌려준다. 다른 설정으로 같은 ID를 사용하면 409 오류다. 병렬 재시도도 중복 큐 등록하지 않는다.
- 네트워크 타임아웃은 생성 실패를 의미하지 않는다. 같은 ID/설정으로 확인하고 반환된 `jobId`를 보존한다. 긴 생성 때문에 새 ID로 재제출하지 않는다.
- 기본: Turbo v4, 768×768, 3초, 선택 시트 24프레임, 시간축 누끼. 24는 원본 영상 총 프레임 수가 아니다. 실제 원본은 현재 73프레임 경로다.
- 버전1.1.0(11/21)부터 `motion_padding`으로 여백0/10/20/30/40/50/58%를 선택한다. 이전에는 입력 항목 없이20%로 고정됐었다. 기존 호출을 유지하기 위해 MCP 기본20%는 그대로이며, 사이트 기본은10%다.
- 같은 버전부터 `size_mode`를 지원한다. `explicit`(기존 기본)은 `width`/`height`를 쓰고, `auto_quality`(사이트 자동·추천)/`auto_original`/`auto_safe`/`auto_fast`는 원화의 가로세로 비율로 크기를 계산한다. 자동 모드에서는 width/height를 무시한다. 32배수·256~2048·1.1MP 제한을 지킨다. 실제 적용값은 생성 응답의 `resolvedSettings`에 돌려준다.
- 사이트 스크린샷의 3초/시트8장/자동·추천/여백10%를 그대로 요청하려면 `duration=3, frame_count=8, size_mode="auto_quality", motion_padding=10`을 명시한다. 이 네 항목 외 고급 설정 전체의 동등 지원을 뜻하지는 않는다. 옵션이 클라이언트에 안 보이면 MCP 도구 목록을 다시 불러온다.
- 프리셋을 고르면 해당 동작·루프·움직임 강도를 쓴다. 직접 작성할 때는 `preset_id=""`와 `prompt`를 지정한다. 공격/피격/스킬은 보통 `loop=false`.
- 이미지 입력은 base64/data URL 또는 본인 기존 작업 ID 중 하나다. 임의 서버 파일 경로나 외부 이미지 URL은 받지 않는다.
- 사이트와 같은 입력·해상도·모델·라이선스·개인3/전체20개 큐 제한을 사용한다. GPU 워커는 기존 하나뿐이다.
- `get_sprite_job`은 약20초 간격 조회를 권한다. 완료 후 결과의 `warning`, 알파 경계, 무기 형태와 실제 움직임을 검수한다. 단일 실측은 모든 프리셋의 품질 검증이 아니다.
- 다운로드 URL은 1시간 유효하다. 새 조회로 갱신한다. URL을 아는 사람은 만료 전까지 해당 파일을 받을 수 있으므로 비공개 에셋 링크를 공개하지 않는다. ZIP에는 원본·투명 시트와 설정/타이밍이 함께 들어간다.

## 운영과 코드

- `sprite_mcp.py`: SDK 도구/프롬프트, 기존 API 호출 어댑터. 생성 워커나 큐를 별도로 만들지 않는다.
- `sprite_mcp_access.py`: 해시로 저장한 계정별 키, 제한된 Bearer API 접근, 소유권 검사, 만료 다운로드, `/mcp` 프록시.
- `team_server.py`: 기존 `auth`에 MCP 키 검증 분기와 단일 MCP 서버 스레드. MCP 키로 계정/관리자 기능에는 접근할 수 없다.
- `team_routes_site.py`: 검증 후 같은 트랜잭션 안에서 request_id 확인과 큐 등록.
- `idle_tool.py`: 새 작업은 업로드 원화와 준비된 캔버스 모두 보존한다. 과거 시트/영상은 덮어쓰지 않는다.
- `web/assets/mcp-settings.js`: 연결키 생성·복사·숨김·해제. 브라우저 저장소에는 키를 저장하지 않는다.
- `tools/sprite_mcp_client.py`: 공식 SDK를 쓰는 실제 HTTP 클라이언트. 로컬의 무시되는 자격정보 파일을 읽고 결과를 파일로 저장한다. stdout에 키·이미지·다운로드 URL을 출력하지 않는다.

기존 `team_server.py` 실행 시 7866 웹 서버와 루프백7870 MCP 스레드가 함께 뜬다. 외부에는 기존 HTTPS 프록시의 `/mcp`를 이용한다. 7870을 별도로 공개할 필요가 없다. 직접 요청은 SDK의 DNS rebinding 방어를 사용하며, 웹 프록시는 다른 Origin을 거절한다.

### 2026-11-18 정상 키가 401로 거부되던 문제 수정

키는 유효하고 `/api/mcp/identity`도 200인데 `/mcp`가 `invalid_token`을 반환하는 경우를 재현했다. 기존 어댑터가 자기 웹 서버에 HTTP로 인증/도구 요청을 다시 보내, 동시에 들어온 MCP 요청들이 Waitress 작업 스레드를 점유하면 내부 요청이 대기하다 만료됐다. SDK는 검증 타임아웃을 잘못된 키로 처리했다.

운영 어댑터는 이제 같은 Flask API를 요청별 WSGI 클라이언트로 직접 실행한다. 쿠키는 공유하거나 만들어 넣지 않고, 기존 Bearer 검증·소유권·입력 검증을 그대로 거친다. 별도 큐/GPU 워커는 만들지 않는다. 토큰 검증과 도구 호출 모두 자기 HTTP 스레드 풀에 의존하지 않는다. 외부 API 모드가 필요한 독립 어댑터는 `backend_app` 없이 구성할 수 있다.

회귀 테스트는 웹 스레드를 하나로 제한해 인증 → 도구 조회 → 생성 등록/재요청까지 통과한다. 실제 운영에서도 사용자가 제시한 동일 키로 로컬/공개 HTTPS 초기화, 도구9개 조회, 각각 동시 프리셋 조회8건을 확인했다. 새 키 발급·권한 확대·영상 생성 없이 수정했다. 비밀정보 없는 확인 기록: `outputs/mcp-auth-fix-20261118/validation.json`.

같은 날 후속으로 웹 서버가 응답하지 않는 문제도 수정했다. JSON 전용 stateless MCP인데 선택적인 `GET /mcp` 이벤트 스트림을 동기 프록시로 중계하여 웹 작업 스레드6개가 장기간 점유되고 연결 한도100개까지 찼다. `/mcp`의 GET/DELETE는 이제 즉시405와 `Allow: POST`를 반환한다. MCP가 허용하는 비스트리밍 동작이며 정상 초기화/도구 호출 POST는 유지한다. 회귀 테스트7개 통과, 운영 공개 주소에서 GET8개 동시 응답0.22초/후속 사이트200/실제 MCP 도구9개 조회를 확인했다. 서버 복구 시 작업/GPU 큐는 비었고 새 생성은 시작하지 않았다.

또한 Claude가 `mcp-name header does not match the request body's 'name' parameter`를 보고했다. 기존 SDK ClientSession 회귀 테스트는 초기화 기반의 구형 호출 경로여서, 2026-07-28의 요청별 메타데이터/헤더 경로를 검사하지 못했다. 이 경로로 같은 -32020 오류를 먼저 재현했고 프록시의 누락된 `Mcp-Name` 및 `Mcp-Param-*` 전달을 추가했다. 헤더를 본문에 맞춰 만들거나 검증을 끄지 않고 원래 값 그대로 전달한다. 진짜 불일치는 여전히 -32020으로 거절하는 테스트도 통과한다.

MCP7개 테스트에서 구형 세션/신형 요청 둘 다 검증했고, 공개 주소에서 신형 `get_service_status` 200(2.42초), `list_motion_presets` 200(0.27초)을 실제 확인했다. 확인 기록: `outputs/mcp-name-fix-20261118/validation.json`. 기존 대기 중 리깅 작업1개는 서버 프로세스를 잠시 멈춰 상태 전환이 없는 것을 확인한 뒤 queued 그대로 보존하고 웹/MCP만 재시작했다. 새 생성은 제출하지 않았다.

### 11/18 저녁: 긴 POST 응답이 웹 전체를 막는 문제

추가 먹통 당시 포트7866/7870은 열려 있었지만 사이트 조회가 타임아웃이었다. `py-spy dump --pid ... --nonblocking`으로 실제 스레드를 확인하니 Waitress6개 모두 `/mcp` 프록시의 `requests.Response.content` → chunked 본문 읽기에서 멈춰 있었다. GET 스트림 차단만으로는 POST의 긴 응답까지 처리하지 못했다. 당시 응답 Content-Type은 기록되지 않았으므로 특정 클라이언트 메서드나 SSE라고 단정하지 않는다.

프록시는 이제 `stream=True`로 받고 SSE라면 요청 ID에 맞는 JSON-RPC 결과/오류, JSON이라면 완성된 문서를 받는 즉시 반환하고 연결을 닫는다. 연결 종료/keepalive 끝까지 기다리지 않는다. 결과 없는 스트림은 오류로 알린다. 응답 크기30MB와 처리600초 한도를 두고 동시 MCP 요청은4개로 제한해 웹 처리 자리2개를 보존한다. 초과는429/Retry-After:2로 빠르게 응답한다. 호출 메서드·도구 이름·응답 Content-Type만 기록하고 키/프롬프트/이미지는 기록하지 않는다.

회귀 테스트10개 통과: 결과 뒤 끝나지 않는 SSE/JSON 스트림에서도 종료를 기다리지 않음, MCP4개가 잡혀 있어도 사이트200/초과요청429, 구형·신형 헤더/인증/중복방지 유지. 공개 신형 상태200(2.45초)/프리셋200(0.30초), 구형 SDK 프리셋 호출과 사이트200도 확인했다. 실제 Claude 재시도 결과는 아직 받지 않았으며 모든 클라이언트 성공으로 확대 해석하지 않는다. 기록 `outputs/mcp-sse-fix-20261118/validation.json`, 현재 기동 로그 `logs/team-mcp-bounded.*.log`.

### 후속 429의 확정 원인: 기본 알림 구독 광고

사용자가 Authenticate는 DCR403, Reconnect는429라고 구분해 보고했다. 새 진단 로그에서 실제 `server/discover` → `subscriptions/listen`(text/event-stream) → 취소 → 재구독이 반복되어 동시 연결 자리를 채우는 것을 확인했다. SDK2.3은 `json_response=True/stateless_http=True`여도 기본 `subscriptions/listen`을 광고하고, 이 메서드만 JSON 응답 옵션을 무시하고 장기 SSE를 만든다. 이 서비스는 고정 도구/직접 상태 조회만 필요하므로 `MCPServer(..., subscriptions=False)`로 알림 구독 자체를 비활성화했다(서버 버전1.0.1).

이제 server/discover에서 tools/prompts/resources의 listChanged 및 resources.subscribe는 false다. 이전 정보를 캐시한 클라이언트가 구독을 다시 요청해도 -32601(Method not found, SDK HTTP404)로 즉시 종료하고 자리를 점유하지 않는다. 다른 정상 RPC는200이다. 이전 SSE·JSON 방어와 동시4개 한도는 유지한다. 한도만 늘리거나 인증 검증을 풀지 않는다.

접속 정보 조회부터 시작하는 테스트를 추가해 변경 전 listChanged=true로 실패함을 확인한 후 수정했다. 회귀 테스트10개 통과. 공개 HTTPS에서 구독 미광고, 과거 구독8회 즉시종료(총1.5초), 동시 tools/list4건(9도구), get_service_status/list_motion_presets 성공, 사이트200을 확인했다. `outputs/mcp-subscriptions-fix-20261118/validation.json`. 현재 로그 `logs/team-mcp-nosub.*.log`.

Authenticate는 이 연결에 없는 OAuth/Dynamic Client Registration 경로다. 해당 버튼의403을 Reconnect429와 혼동하지 않는다. 기존 Bearer 설정을 유지한 채 Reconnect하여 새 기능 정보를 받는다. 새 토큰은 필요하지 않다.

### 11/21 설정 노출 감사

사용자가 사이트의 여백 설정이 MCP에 없다는 Claude의 지적을 전달했다. 공개 tools/list와 코드를 비교하니 길이/프레임수/명시적 가로세로는 있었지만 여백은20% 고정, 자동 크기 모드는 미노출이었다. 위의 `motion_padding`/`size_mode`를 추가해 서버에 반영했다.

MCP 테스트11개 통과: UI 자동 크기의4가지 예산/극단 비율 제한, 실제 MCP → 기존 API → DB에서 자동640×960·여백10·시트8·길이5 저장, 수동여백58 저장, 여백15 거절, 기존20% 기본값/중복방지 유지. 공개 tools/list에서 두 새 필드와 enum/default를 확인했다. 운영 영상 생성은 제출하지 않았다. 기록 `outputs/mcp-settings-audit-20261121/validation.json`. 현재 웹/MCP 기동 로그 `logs/team-mcp-settings-20261121.*.log`.

환경 선택지: `SPRITE_MCP_DISABLED=1`(MCP 기동 생략), `SPRITE_MCP_PORT=7870`(내부 포트), `SPRITE_PUBLIC_ORIGIN=https://...`(외부 기본 주소). 키와 서명 URL을 로그에 남기지 않는다. `/mcp`는 JSON 전용이고 서버 주도 스트리밍·장기 세션에 의존하지 않는다.

## 검사와 실제 생성 기록

- `python -m unittest test_sprite_mcp`: 계정 격리/읽기 전용/만료/해제/비밀번호 변경, 동시 재시도, 서명 다운로드·GIF·ZIP, 실제 MCP HTTP 전송과 큐 등록 검사. GPU 호출 없는 격리 테스트 6개 통과.
- 기존 `test_team_server` + `test_gallery_native_frames` 50개 통과. 기존 브라우저 세션과 일반 생성/갤러리 경로 유지 확인.
- 브라우저의 격리 계정에서 연결키 발급 → 설정 표시 → 숨김 → 해제를 확인. 운영 키는 브라우저 검수에 노출하지 않았다.
- 사용자가 실제 생성 재개를 승인하여 공개 HTTPS MCP로 단일 치비 idle을 제출했다. ID `f2d0c77e2d63f2f150a9e806dba9847c`, request_id `mcp-chibi-idle-20261117-01`.
- 입력은 기존 오리지널 치비 `outputs/chibi-actual-reference-20261020/direct080-preview.png`. 원작 캐릭터를 새로 만들지 않았다.
- 제출/진행/결과 기록: `outputs/mcp-smoke-20261117/`. 생성 감시는 사용자의 명시 지시로 Luna가 담당하며 최종 누끼·출력 검수는 root가 한다. 최종 검수 기록은 이 폴더의 `validation.json`을 확인한다.
- 로컬 시험용 키는 `data/mcp-local-client.json`에만 있고 Git에서 제외된다. 사용자 노트북에는 사이트에서 별도 키를 발급한다. 사용자 동의 없는 전역 Codex 설정 변경은 하지 않았다.
- Luna가 `complete`를 확인한 뒤 root가 MCP 결과 링크로 파일을 실제 다운로드했다. 원본 768×768/24FPS/73프레임, 투명 시트 6144×2304/24프레임, GIF24프레임, ZIP 무결성을 확인했다. 밝고 어두운 배경의 원본 크기 검수에서 큰 흰 테두리는 없지만 지팡이의 가는 선은 약해졌고 `blinkMode=none`에도 모델이 눈을 감는 프레임을 만들었다. 기능 시험 성공과 생성 품질 승인은 구분한다.
