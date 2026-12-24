# Live2D 작업이 대기 상태에서 시작되지 않던 문제

2026-11-21. 사용자의 서버 재기동/Live2D 무한 대기 확인 요청으로 점검했다.

## 원인과 현재 상태

점검 당시 웹7866/MCP7870/영상8189/리깅8190이 모두 꺼져 있었고 공개 사이트는502였다. 리깅 모델·런타임 파일은 준비되어 있었다. 최근 리깅 요청2개는 사용자가 이미 취소한 상태였으며, 결과 메시지는 최초의 '리깅 대기 중'에서 변하지 않았다.

서버를 `SPRITE_SKIP_COMFY=1`로 웹만 먼저 켜는 운영 방식에서, 일반 rigging 작업의 워커 분기는 엔진의 queue API만 조회했다. 엔진이 꺼져 있으면 연결 실패를 잡은 뒤 계속 대기해 `rigging.start_comfy()`에 도달하지 않았다. rig-part/frame-edit와 달리 일반 Live2D 생성에는 자동 기동 경로가 없었다.

사이트/MCP, 영상8189, 리깅8190을 정상 기동했다. 공개 사이트200, 인증된 status API에서 spriteReady/rigging.comfy/modelsReady 모두 true, 기본 레이어 분리 그래프의 필수 노드8개 모두 존재, 리깅 큐가 빈 상태임을 확인했다. Qwen2.1 모델 파일도 준비 상태다. 진단용8192/8193은 건드리지 않았다. 새 생성이나 취소 작업의 재실행은 하지 않았다.

## 수정

- `team_server.py`: 일반 리깅 작업도 엔진이 꺼져 있으면 필요할 때 자동 기동한다. 준비 중에는 '리깅 엔진을 켜고 있어요…'를 기존 상태 조회/진행 화면에 표시한다.
- 준비 실패는 로그에 원인을 남기고 해당 queued 작업을 명확한 error 상태로 바꾼다. 무기한 queued로 두지 않는다.
- 다른 영상/이미지 엔진이 GPU 작업 중이면 이유를 표시하며 기다린다. 앞선 리깅 엔진 작업이 있으면 그 대기 이유도 표시한다.
- 엔진 준비 중 취소/권한 변경이 있었다면 준비했던 그 작업 ID만 다시 검증해 점유한다. 이미 취소된 작업이나 아직 준비하지 않은 다음 작업을 실행하지 않는다. 오류 갱신도 queued일 때만 적용한다.
- `rigging_engine.py`: 동일 프로세스의 초기 기동 스레드와 작업 워커가 중복으로 엔진을 실행하지 않도록 잠금으로 보호한다. 기동 제한은 반복 횟수 대신 실제 경과120초 기준이다.
- 기존 원화/마스크/해상도/스텝/모델/출력 경로는 유지한다. 사용자 취소 기록을 되돌리지 않는다.

## 검증과 한계

`test_rigging_queue_startup.py`의 실제 DB/워커를 사용하는 격리 테스트4개: 꺼진 엔진 기동 후 실행, 기동 실패의 error 전환, 기동 중 취소 보존, 공유 GPU 작업 대기 후 재개. 엔진과 추론은 모의 처리한다. 의도적으로 넣은 `runtime missing` 예외 로그는 실패 경로 시험이며 실제 설치 오류가 아니다.

기존 리깅 생성/API/다운로드 테스트, FIFO/보호 미디어 테스트, MCP10개와 함께 총16개 통과했다. 실제 실행 중인 리깅 엔진의 object_info에서 `LoadImage`, `SaveImage`, `SeeThrough_GenerateDepth`, `SeeThrough_GenerateLayers`, `SeeThrough_LoadDepthModel`, `SeeThrough_LoadLayerDiffModel`, `SeeThrough_PostProcess`, `SeeThrough_SavePSD`를 확인했다.

새 사용자 이미지를 30스텝으로 분리/패키징하는 전체 GPU 생성 시험은 하지 않았다. 이번 완료 범위는 서비스 복구·엔진 준비·큐 시작/실패/취소 경로 수정이다. 취소된 요청을 다시 만들려면 사용자가 새로 등록한다.

준비 확인 기록 `outputs/live2d-queue-fix-20261121/validation.json`. 서버 로그 `logs/team-live2d-fixed-20261121.*.log`, 엔진 기동 확인 `logs/rigging-boot-20261121.log`, `logs/sprite-boot-20261121.log`, 검사 로그 `logs/live2d-regression-20261121.log`.
