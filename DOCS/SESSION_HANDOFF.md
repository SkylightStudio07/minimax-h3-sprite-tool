# 세션 인계 시작점

갱신: 2026-11-08 (Asia/Seoul). 이 대화에서 확인한 구현·결과물·사용자 선택 기록이다. 최신 사용자 지시가 우선한다.

## 프로젝트와 기존 문서

- 실제 영상 생성·사이트 운영: `G:/Minimax`. 현재 채팅 cwd인 `G:/111`과 혼동하지 않는다.
- 기능별 개발·운영 문서: `G:/Minimax/DOCS/`, 전체 안내: [README](../README.md).
- 별도 리깅 개발 공간: `G:/111/service-prototype`, 런타임·모델: `G:/111/runtime`, `G:/111/models`.
- 리깅 전체 인계: [LIVE2D_TOOL_HANDOFF.md](G:/111/docs/LIVE2D_TOOL_HANDOFF.md).
- 리깅 연혁: [04-status-and-next.md](G:/111/docs/rigging-v1/04-status-and-next.md).
- 두 프로젝트 전체를 서로 덮어쓰지 않는다. 기존 수정·미추적 파일이 많다. 문서가 로컬에 있다는 것이 커밋·원격 백업 완료를 뜻하지 않는다.

| 작업 | 읽을 문서 |
|---|---|
| 이미지 스튜디오 | [IMAGE_STUDIO.md](IMAGE_STUDIO.md), [IMAGE_STUDIO_UX_REVIEW.md](IMAGE_STUDIO_UX_REVIEW.md) |
| 그림체·LoRA·원화 변환 | [IMAGE_STYLES.md](IMAGE_STYLES.md), [IMAGE_LOOKS.md](IMAGE_LOOKS.md), [SPRITE_STUDIO_CONVERSION.md](SPRITE_STUDIO_CONVERSION.md) |
| 스프라이트 프레임·루프 | [FRAME_EDITOR.md](FRAME_EDITOR.md) |
| 배경 제거 | [IMAGE_BACKGROUND.md](IMAGE_BACKGROUND.md) + 아래 최신 실패·수정 기록 |
| FastH3 기존 구현·실측 | [FASTH3_SPRITE_WORKFLOW.md](FASTH3_SPRITE_WORKFLOW.md) |
| 픽셀·전투 이펙트 | [PIXEL_ART.md](PIXEL_ART.md), [VERTEX_COMBAT_VFX.md](VERTEX_COMBAT_VFX.md), [GAME_EFFECTS.md](GAME_EFFECTS.md) |
| 캐릭터 작업실·방향 | [CHARACTER_WORKSPACE.md](CHARACTER_WORKSPACE.md), [ASSET_TYPES_AND_DIRECTIONS.md](ASSET_TYPES_AND_DIRECTIONS.md) |
| Live2D 본·타임라인 | [LIVE2D_BONE_EDITOR.md](LIVE2D_BONE_EDITOR.md), [LIVE2D_TIMELINE.md](LIVE2D_TIMELINE.md) |
| Live2D 편집·재생성 | [LIVE2D_LIVE_PREVIEW.md](LIVE2D_LIVE_PREVIEW.md), [LIVE2D_MASKING.md](LIVE2D_MASKING.md), [LIVE2D_REGENERATION.md](LIVE2D_REGENERATION.md), [LIVE2D_UPSCALE.md](LIVE2D_UPSCALE.md) |
| Unity | [UNITY_IMPORTER.md](UNITY_IMPORTER.md) |
| BGM | [YUE2_BGM_HANDOFF.md](YUE2_BGM_HANDOFF.md), [BGM_SETUP.md](../BGM_SETUP.md) |

기능별 문서 상당수는 10월 기록이다. 11월 작업은 아래 내용을 함께 읽는다. Live2D풍 기능은 Cubism `.moc3` 생성기가 아니라 파츠와 자체 Web/Unity 런타임을 사용한다.

## 최근 선택 결과와 전달한 파일

### 금발 캐릭터

- 사용자는 11/2 자연 호흡·스텝 사격 버전을 거절하고, 11/1 그립 확인 idle·사격 버전을 선택했다.
- 선택한 원본 영상: `outputs/comfy/blonde_grip_retry_20261101/01-blonde-idle-grip_00001_.mp4`, `02-blonde-fire-v2_00001_.mp4`.
- 최종 선택 누끼: [outputs/blonde-from-raw-20261102/](../outputs/blonde-from-raw-20261102/), `approval.json` 기록 있음.
- 최종 ZIP: [blonde-from-raw-handoff.zip](../outputs/blonde-from-raw-20261102/blonde-from-raw-handoff.zip), 약 50MiB.
- 미리보기: `http://127.0.0.1:8770/preview.html`. 로컬 서버 실행 중에만 유효하다.
- 생성 스크립트: `tools/submit_blonde_grip_retry_20261101.py`. 이미 완료했으므로 다시 제출하지 않는다.
- 최종 누끼·내보내기: `tools/rebuild_blonde_from_raw_20261102.py`.
- 거절된 새 모션: `outputs/blonde-natural-step-20261102/`, 원본은 `outputs/comfy/blonde_natural_step_20261102/`. 선택 버전과 바꾸지 않는다.

### 하얀머리 주인공·권총 3종

- 원래 9개 배치: `outputs/character-variations-20261101/`.
- idle A/B/C와 사격 A/B/C 총 6개 생성 완료. 원본 영상: `outputs/comfy/character_variations_20261101/03-...`부터 `08-...`.
- 마지막 전달한 공격 전용 ZIP: [protagonist-pistol-attacks-3.zip](../outputs/pistol-attacks-only-20261102/protagonist-pistol-attacks-3.zip), 약 62.8MiB.
- 묶음 원본: `outputs/character-variations-cutout-v2-20261102/pistol-{a,b,c}/attack/`.
- 사용자가 공격 3개만 요청했다. 이 ZIP에 idle·금발·쿠나이는 넣지 않았다.
- 사용자에게 전달했다는 것이 품질 전체 승인을 뜻하지 않는다. 거의 모든 스프라이트의 자글거림을 지적했고 수작업용 원본을 요청했다.

### 누끼 전 원본 통짜 시트

- 원본 영상은 보존되어 있으며 누끼 결과로 덮어쓰지 않았다.
- 추가 전달: [original-raw-sprite-sheets.zip](../outputs/raw-sprite-sheets-20261103/original-raw-sprite-sheets.zip), 약 46.1MiB.
- 금발 선택본 2개 + 권총 6개 + 쿠나이 횡베기 1개. 회색 배경의 RGB PNG 시트, 시간 JSON, 원본 MP4 포함.
- 768×768 셀, 8열, 원본 73프레임 모두 포함. 끝의 앵커 프레임도 보존하며 마지막 행의 빈 셀은 프레임이 아니다.
- PNG는 원본 MP4의 디코딩 결과다. 생성 이전 무압축 마스터는 아니므로 생성·영상 압축 흔들림은 남는다.
- 투명 결과는 idle 72프레임(끝 중복 제외), attack 73프레임. 시간은 각 `native-frames.json` 참조.

## 누끼 실패와 최종 처리 주의점

1. `tools/export_character_variations_20261102.py` → `outputs/character-variations-cutout-20261102/`: 금발 2개·권총 6개 첫 CPU 누끼. 사용자 지시로 쿠나이는 제외했다.
2. `tools/refine_variations_edges_20261102.py` → `outputs/character-variations-cutout-v2-20261102/`: 금발 흰 경계 추가 제거, 전체 768px 미리보기. 사용자에게 윤곽 자글거림을 다시 지적받았다.
3. 금발만 `tools/rebuild_blonde_from_raw_20261102.py`로 원본 영상부터 다시 처리한 것이 최종 선택본이다. 앞선 누끼를 입력으로 사용하지 않았다.

- 흰색을 기준으로 경계를 지우면 흰 셔츠·피부·머리카락·그려진 윤곽선을 손상하고 점처럼 끊어진다. 보정을 반복 누적하지 않는다.
- 최종 방식은 원본 색 차이 마스크 + 내부 보호 + GrabCut 경계 + 부드러운 알파. 내부 core의 RGB·불투명도를 총 146프레임에서 검사했다. 이 검사는 윤곽 품질의 완전 보장이 아니다.
- 눈의 붉은 기운, 총구의 흰 섬광 중심, 연기, 팔과 무기·다리 사이 빈틈을 밝고 어두운 배경에서 확인한다.
- 최종 금발도 머리카락 끝에 잔흔이 남는다. 사용자는 일단 이 버전을 선택했다. 완벽하게 제거했다고 기록하지 않는다.
- 첫 미리보기는 512px. v2 이후는 768px 무손실 WebP. PNG 시트의 셀은 원래부터 768px였다. GIF는 256색·이진 투명도여서 PNG/WebP와 함께 비교한다.
- 원본 영상·원화 및 이전 버전을 유지한다. 사용자는 원본 윤곽선을 보존하는 방향을 선호한다.

## 11/8 가속 모델 조사: 조사만 완료, 신규 설치·실측 없음

사용자 링크: https://gall.dcinside.com/mgallery/board/view/?id=ai_utilize&no=173414

- 실제 확인한 PC: RTX 5060 Ti 16GB, RAM 약 32GB.
- 최근 캐릭터 배치는 `sampling_mode=quality`에서 기본 H3를 40스텝으로 실행했다.
- `idle_tool.py` 기본 quality는 20스텝. 기존 Turbo 4스텝 경로와 FastH3 V2 8스텝 경로도 구현되어 있다.
- 기존 모델: `ComfyUI/models/diffusion_models/minimax_h3_fl2va_pruned_int8_convrot.safetensors`, 약 19.5GiB.
- 기존 FastH3: `fastvideo_fasth3_8step_v2_pruned_int8_convrot.safetensors`, 약 20.6GiB. 최신 Omni와는 다르다.
- 기존 Turbo: `minimax_h3_fl2v_turbo_4step_v1.0_768p_comfyui_bf16.safetensors`, 약 1.82GiB. 아래 Larry 최신 v4와 다른 파일이다.
- `sprite_workflows.py`의 FastH3는 512×512 제한, 8스텝, video shift10/audio shift3. 검증 표시는 `data/fasth3-validated.txt`.
- 과거 FastH3 실측은 `outputs/results/fasth3-actions-20261016-*/validation.json`. 512×512·3초에서 약 58~67초. 최근 768px 배치와 동등 조건의 비교가 아니다.
- 제안한 비교: 기본 H3 20스텝 / 최신 Larry Turbo v4 8스텝 / 기존 FastH3 V2 8스텝. 원화·프롬프트·해상도·길이를 맞춰 누끼 전 결과와 시간·VRAM·RAM을 비교한다. 같은 seed라도 모델 사이 동작이 같다는 보장은 없다.
- 최신 Larry v4 step600 EMA는 약 744MB. 제작자가 정적·미세 동작 개선을 설명한다. 격한 동작의 4스텝은 잔상 위험이 있어 6~8스텝 권장. 전용 노드·샘플러 및 pruned INT8 지원을 설명한다. 아직 설치하지 않았다.
- Pika Flex는 Comfy LoRA가 공개됐지만 배포자가 해당 변환본의 Comfy 실생성 미검증을 명시한다. 전용 6-NFE 노이즈 일정이 필요하며 단순 6스텝 설정과 다르다. 현재 pruned 모델과 호환 미확인.
- HyperFlow Flash는 약 14B·4~8스텝. 공식 16GB GPU 실측은 미확인이다. 시스템 RAM 16GB와 VRAM 16GB를 혼동하지 않는다.
- VDN 대표 속도는 8×B200 기준. 현 PC의 우선 후보로 보지 않는다.
- `MINIMAX_H3_LICENSE_APPROVED.txt`에는 기존 사용자 별도 인가 확인 기록이 있다. 새 파생 모델의 조건까지 자동 확인된 것으로 확대 해석하지 않는다.
- 가속은 누끼 자글거림을 해결하지 않는다. 스텝 비율을 전체 시간 단축 비율로 약속하지 않는다.

일차 자료:
- https://huggingface.co/larryvrh/MiniMax-H3-Turbo-Lora
- https://github.com/Larryvrh/ComfyUI-MiniMax-H3-Turbo
- https://huggingface.co/Pika-Labs/Pika-H3-Flex/blob/main/comfy/README.md
- https://github.com/Pika-Labs/Pika-H3-Flex
- https://huggingface.co/FastVideo/FastH3-Omni-Comfy
- https://huggingface.co/VideoRebirthAI/hyperflow-h3-flash
- https://huggingface.co/OpenVDN/vdn-minimax-h3

## 환경·사용자 작업 선호

- Python: `G:/Minimax/.venv/Scripts/python.exe`. 명령마다 작업 폴더를 명시한다.
- 영상 Comfy: `http://127.0.0.1:8189`. 웹 앱: `http://127.0.0.1:7866`. 공개 사이트: `https://bcsd-nai.mywire.org:18444/`.
- 진단용 8192/8193은 건드리지 않는다. 사이트 표시만을 위해 GPU 엔진을 켜지 않는다.
- GPU 생성은 한 번에 하나씩. 과거 고화질 작업으로 PC가 불안정해졌다. 보통 768×768·24FPS 기준.
- RAM 여유 2GB 미만이면 다음 생성을 시작하지 않는다. 활성 작업을 임의 취소·재시작하지 않는다. 완료 후 queue가 빈 경우에만 필요한 캐시 해제를 한다.
- 완료 MP4·pending 기록을 확인해 중복 생성을 막는다. Comfy 이력 소실만으로 재생성하지 않는다.
- 사용자는 생성 시작 시 알리고, 스텝 감시와 다음 작업 시작은 Luna에게 맡기라고 명시했다. 누끼 구현과 직접 검수는 부모 에이전트 담당. 이전 Luna 생존을 가정하지 않는다.
- idle은 절제된 살아 있는 움직임. 가슴 팽창만 반복하거나 스쿼트 같은 하체 동작은 불호. 공격은 실제 무기와 전신 체중 이동이 연결되어야 한다.
- 쿠나이 캐릭터는 혈계 능력자. 피 효과를 누끼 오류로 제거하지 않는다. 권총 주인공은 긴 총열의 리볼버로 장비 구조를 유지한다.
- 원작 있는 캐릭터를 새로 생성하지 말라는 기존 요청이 있다. 원화의 외형과 그림체 보존을 중시한다.
- 11월 배치를 공개 갤러리에 자동 게시하지 않는다. ZIP 전달은 공개 게시 승인이 아니다.
- localhost 미리보기 주소는 서버 실행 중에만 유효하다. 파일 실체를 우선 확인하고 필요한 경우 해당 폴더만 127.0.0.1에 제한해 서비스한다.

## 11/8 후속 실행: Turbo v4 설치·비교 시작

- 사용자 지시로 최신 v4 설치와 기존 모델 비교를 시작했다. 위의 '신규 설치·실측 없음'은 조사 당시 상태다.
- LoRA: `ComfyUI/models/loras/minimax_h3_turbo_v4_step600_ema.safetensors`, 779849816 bytes.
- HF revision: `43a74557ac3f6539db8e0f2a959d03feb7a81480`, SHA256: `5f3a626cd72c93a8b9318d6760c510bc5092d2ab13aaba1f932c5bab07a416d3`. 전체 해시 검증 완료.
- 노드: `ComfyUI/custom_nodes/ComfyUI-MiniMax-H3-Turbo`, commit `4274783a23afcfdbea3b4876cb79effd6c510785`. 추가 패키지 요구 없음. 기존 Comfy 코드·사이트 기본값 유지.
- 설치 스크립트: `tools/install_turbo_v4_20261108.py`.
- 비교 제출: `tools/compare_turbo_v4_20261108.py`. 결과·재개 기록: `outputs/turbo-v4-comparison-20261108/`.
- v4 8스텝 idle → v4 8스텝 attack → 기본 H3 20스텝 idle → 기본 H3 20스텝 attack 순차. 원화·프롬프트·seed·768×768·24FPS·73프레임을 기존 선택한 금발과 맞췄다. 누끼 없음.
- 40스텝 기존 영상도 별도 복사했다. 과거 영상은 현재 생성 속도 실측 대상이 아니다.
- 첫 제출: `turbo-v4-idle`, promptId `256b0bb5-0c6b-4a72-8fc7-40e3d56f54df`. 중복 제출 전에 pending/result와 실제 MP4를 확인한다.
- 루나가 감시·후속 제출을 맡음. 완료 여부는 결과 폴더 `progress.json` 및 각 작업 `result.json`을 확인한다. 시작했다고 완료로 기록하지 않는다.
- 비교 미리보기: `http://127.0.0.1:8771/preview.html`. 기존 결과는 보존했다.
- 초기 RAM 1.4GB여서 대기했으며, 사용자가 앱 종료 후 4.4GB 확인하고 시작했다.
- 네 비교 생성 모두 완료했다. v4 idle186.1초/attack164.6초, 기본20 idle334.5초/attack306.6초. 이1회 측정에서 v4가 각각1.80배/1.86배 빨랐다.
- 기본20은 과거40과 비슷한 동작을 유지했고, v4 attack은 바닥에 새 칼·혈흔을 만들었다. 원래 프롬프트에 다른 쿠나이 캐릭터의 혈흔 문장이 섞여 있어 영향 가능성이 있으나 입증되지 않았다. v4를 운영 기본값으로 채택하지 않았다.
- 상세 설치·측정·검수: [TURBO_V4_COMPARISON.md](TURBO_V4_COMPARISON.md). 비교 ZIP: `outputs/turbo-v4-comparison-20261108/comparison-videos-and-settings.zip`.
- 사용자는 v4 전반은 더 좋지만 가슴 움직임이 과하다고 지적했다. `tools/test_turbo_v4_quiet_idle_20261108.py`로 프롬프트만 짧게 정리한 idle1개를 추가 생성 완료했다. 결과 `outputs/turbo-v4-quiet-idle-20261108/`, 비교 `http://127.0.0.1:8772/preview.html`. 총165.4초. root 프레임검수상 몸통 비틀림/가슴 형태 변화는 줄고 총각도는 커졌다. 최종 사용자 승인은 아직 없다. 기존 선택 idle을 자동 교체하지 않는다.

## 11/8 정리 작업

- 커밋되지 않던 작업을 `work/2026-11-consolidation` 브랜치에 커밋한 뒤 2026-11-09 `main`과 원격에 반영했다. 저장소는 공개 상태이므로 공유 토큰·키를 커밋하지 않는다.
- `data/` 백업: `C:\Users\SKYLIGHT\SpriteLab-backups\`. 자동이 아니다.
- 서버 라우트는 `team_routes_{account,images,jobs,live2d,share,site}.py`로 분리했다. `team_server.py`에는 앱 구성·공용 헬퍼·워커가 남아 있다.
- 코드 작업은 이 저장소의 Git 브랜치에서 한다. `G:/111/service-prototype`은 뒤처져 있어 쓰지 않는다.
- 로그인 제한은 실패만 계정·접속자별로 센다. 실제 IP 구분은 프록시 확인 후 `SPRITE_TRUST_PROXY=1`.
- 내부 공유 링크가 로그인 없이 편집 가능한 것은 사용자가 의도한 정책이다.
- 누끼 선택지 `ai-smooth` 추가. 기본값 아님: [IMAGE_BACKGROUND.md](IMAGE_BACKGROUND.md) 끝부분.

## 다음 세션 시작

이 문서와 해당 기능별 DOCS를 읽는다. Turbo 비교4개 생성은 완료됐으며 결과와 사용자의 다음 선택을 기준으로 진행한다. 기존 전달 결과물을 덮어쓰거나 누끼를 임의로 추가 보정하지 않는다.

## 2026-11-17 게임잼 프롬프트셋 인계

- 사용자 요청으로 다른 개발 세션/노트북 GPT에 넘길 프롬프트 팩을 만들었다. 시작 문서: [gamejam-prompt-pack-20261117/HANDOFF.md](gamejam-prompt-pack-20261117/HANDOFF.md).
- 폴더에 `presets.json`(인간형 11종), `COPY_PASTE_PROMPTS.txt`, `LAPTOP_GPT_INSTRUCTIONS.txt`, README와 오프라인 검사 기록이 있다. ZIP: `outputs/gamejam-prompt-pack-20261117.zip`.
- 모든 프리셋은 `draft-not-rendered`. 최초 팩 작성 시에는 사이트 미연동이었다. 이후 사용자의 사이트 연동·시작 지시로 연결을 완료했다. 생성 품질 검증은 아직 하지 않았다.
- 현재 파일을 읽으니 사이트에는 `samplingMode=turbo-v4` 연결과 Gemini 이미지 분석·동작 설계 UI가 이미 구현돼 있다. 기존 구성에 통합하고 UI를 중복 제작하지 않는다. 현재 실행 서버 상태는 이번 작업에서 조회하지 않았다.
- 11/9 사용자 평가는 짧은 v4 idle의 머리카락은 자연스럽지만 총 왕복이 목각인형 같다는 것. 총 무게/작은 관절 조정/지연 정착으로 수정하려 했으나, 사용자가 Claude 작업 중이니 지금 하지 말라고 하여 새 GPU 생성은 제출하지 않았다.
- 최초 인계팩 작성 단계는 문서·JSON·ZIP만 만들었다. 아래는 그 뒤 후속 요청으로 수행한 작업이다.

### 11/17 후속: 사이트 연결·기동·점검 완료

- 최신 기록: [SITE_INTEGRATION.md](gamejam-prompt-pack-20261117/SITE_INTEGRATION.md). 11종 프리셋의 선택 → 장비 확인 → 명시적 적용 UI를 기존 스프라이트 폼에 넣었다. 선택만으로 생성하거나 수동 입력을 덮어쓰지 않는다.
- `tools/build_gamejam_prompt_pack.py`가 원본/공개 JSON을 함께 만든다. 프론트는 `web/assets/sprite-motion-presets.{js,css,json}`. 기존 AI 설계와 동작 카드에 연결했다.
- 11종 실제 브라우저 적용 및 보호 설정 유지, 원화 교체·장비 불일치·이펙트 충돌 차단 확인. `tools/check_motion_presets.py`로 44개 실제 워크플로 오프라인 검사 통과. 영상 생성은 하지 않았다.
- 웹 서버 7866/공개 사이트 정상. 스프라이트 엔진8189도 빈 대기 상태로 켰다. 실제 생성은 중단 상태를 유지한다. 진단용8192/8193은 건드리지 않았다.
- 화면: `outputs/prompt-presets-ui-20261117/desktop.jpg`. 최신 ZIP: `outputs/gamejam-prompt-pack-20261117-site.zip`. 잠긴 이전 ZIP은 보존했다.

### 11/17 MCP 구현과 실제 시험

- 사용자가 PixelLab처럼 MCP를 만들고 아무 스프라이트 하나를 실제 생성하라고 명시했다. 이 단일 시험에 대해 이전 GPU 생성 중단 지시는 해제됐다. 추가 캐릭터/배치 생성을 자동 시작하지 않는다.
- [MCP.md](MCP.md): 연결·도구9개·인증·운영·시험 기록. 주소 `https://bcsd-nai.mywire.org:18444/mcp`. 사이트 계정 설정에 연결키 발급/복사/해제 UI 추가.
- 기존 큐·입력 검증을 재사용하고 키는 해시 저장한다. 본인 스프라이트만 접근, 읽기 전용/생성 권한 분리, 만료·해제·비밀번호 변경 시 무효화. 생성 request_id 중복 방지,1시간 다운로드 서명.
- 공식 SDK2.3.0과 uvicorn을 requirements에 추가했다. 기존 서버 기동 시 루프백7870 MCP도 함께 기동. 별도 GPU 워커 없음.
- MCP 격리 테스트6개와 기존 서버/프레임 테스트50개 통과. 공개 HTTPS에서 실제 MCP 도구 목록9개/준비 상태 확인 및 작업 제출 성공.
- 시험 작업 `f2d0c77e2d63f2f150a9e806dba9847c`: 기존 오리지널 치비, quiet-idle, 768px/3초/Turbo v4/투명24프레임 시트. `outputs/mcp-smoke-20261117/`. 사용자가 명시한 대로 `/root/luna_mcp_smoke`가 감시. 결과 승인 여부는 최종 validation과 사용자 평가를 확인한다.
- 시험 생성은 완료됐다. root가 MCP의 서명 링크로 MP4·시트·GIF·ZIP을 다운로드하고 원본 크기/밝고 어두운 배경을 검수했다. 원본73프레임, 투명 시트24프레임, GIF24프레임. 큰 흰 테두리는 없으나 지팡이의 가는 선 약화와 모델의 임의 눈 감기는 남는다. 같은 request_id 재요청도 같은 작업으로 돌아오며 재생성하지 않았다.

### 11/18 MCP 인증 오류 수정

- 사용자가 Claude의 401 `invalid_token` 오류를 보고했다. 해당 키는 DB 일치·미만료·미해제·승인 계정·비밀번호 지문 일치, identity API200이었다. 키 문제로 오진해 교체하지 않는다.
- 원인: MCP 프록시가 점유한 Waitress 풀로 토큰 검증/도구 API가 HTTP 재진입해 스레드가 부족하면 검증 타임아웃 → 401. `sprite_mcp.build_server(...,backend_app=app)`으로 같은 API를 요청별 WSGI 디스패치하여 재진입 의존성을 없앴다. 인증·소유권·스코프는 그대로 검증하고 브라우저 세션을 만들지 않는다.
- 단일 웹 스레드 회귀 테스트를 포함한 MCP6개 통과. 실제 같은 사용자 키로 로컬/공개 초기화·도구9개·각 동시8조회 통과. 확인: `outputs/mcp-auth-fix-20261118/validation.json`. 키 값은 문서/검증 출력에 넣지 않았다.
- 활성 작업/GPU 큐가 빈 것을 확인하고 DB 백업 후 웹/MCP만 재시작했다. 새 GPU 생성은 하지 않았다. 기존 키로 Claude 재연결하면 된다.
- 후속 '서버 켜기' 요청 때 프로세스는 살아 있었으나 GET MCP 이벤트 스트림6개가 웹 스레드를 점유하고 연결100개 한도에 도달해 사이트502였다. stateless JSON 서비스이므로 GET/DELETE `/mcp`는 즉시405(Allow:POST) 처리하도록 수정했다. MCP7개 테스트 통과, 빈 작업/GPU 큐 확인 후 웹/MCP 재시작. 공개/로컬 사이트200, 공개 GET8동시 즉시405, 후속 사이트200 및 MCP 도구9개 조회 확인. 기동 로그 `logs/team-mcp-streamfix.*.log`.
- Claude 사진 오류 `mcp-name header does not match ...`도 신형2026-07-28 요청으로 재현했다. 기존 테스트는 구형 초기화 경로라 누락 헤더를 잡지 못했다. 프록시에 `Mcp-Name`/`Mcp-Param-*` 원문 전달 추가, 진짜 불일치는 계속 거절. MCP7개 회귀 테스트(구형·신형 포함) 통과. 공개 신형 get_service_status/list_motion_presets 모두200. `outputs/mcp-name-fix-20261118/validation.json`, 기동 로그 `logs/team-mcp-namefix.*.log`.
- 이 마지막 재시작 때 queued 리깅 작업 `afc5fb11411d864957332f55dcad8b60`이 있어 짧게 서버 프로세스를 suspend하고 nonqueued가 없는 것을 확인한 뒤 재기동했다. queued 보존 확인. 해당 리깅을 새로 시작하거나 취소하지 않았다. 키·사용자 설정 변경 없이 서버 호환성만 수정했다.
- 저녁에 다시 사이트 timeout. 실제 프로세스 스택을 py-spy로 읽어 웹6스레드 모두 MCP 프록시의 chunked body/Response.content 읽기에서 멈춘 것을 확인했다. 이전 GET 차단만으로 POST 긴 응답은 처리하지 못했다. `stream=True`로 SSE의 해당 결과/JSON 완성 문서 도착 시 즉시 닫고 반환하도록 변경, MCP 동시4개 한도로 웹 자리2개 보존(초과429/Retry-After:2). 키/프롬프트 없이 메서드/응답형식만 로그에 기록.
- MCP10개 테스트 통과(미종료 SSE·JSON 응답, MCP 점유 중 사이트 가용성 포함). 공개 신형 상태/프리셋200, 구형 SDK 프리셋/사이트200 확인. 사용자의 Claude 실제 재시도는 아직 답변 없음. `outputs/mcp-sse-fix-20261118/validation.json`, 현재 로그 `logs/team-mcp-bounded.*.log`. queued 리깅은 그대로 보존했으며 새 생성 없음.
- 사용자 후속: Authenticate는 DCR403, Reconnect는429. 새 로그에서 `subscriptions/listen`이 실제로 슬롯4개를 장기점유한 것을 확정. SDK2.3의 기본 알림구독은 stateless/json_response에서도 SSE 예외 경로다. `MCPServer(..., subscriptions=False)`/버전1.0.1로 기능 미광고, 구독 요청도 즉시 -32601로 종료하도록 했다. 단순 한도 확대나 인증 완화로 해결하지 않는다.
- server/discover부터 테스트하여 변경 전 listChanged=true 실패 재현 후 수정. 회귀10개 통과, 공개 구독미광고·구독8회즉시종료·동시도구목록4건/9개·상태/프리셋호출 성공·사이트200. `outputs/mcp-subscriptions-fix-20261118/validation.json`. 현재 기동 로그 `logs/team-mcp-nosub.*.log`. 마지막 재시작 당시 활성/대기 작업0개. 키/설정 변경 없이 Reconnect하면 새 기능 정보를 받는다. Authenticate는 지원하지 않는 OAuth/DCR 경로이므로 누를 필요 없다.

## 11/21 서버 재기동·Live2D 무한 대기 수정

- [LIVE2D_QUEUE.md](LIVE2D_QUEUE.md): 웹/MCP/영상/리깅 엔진이 모두 꺼져 공개502였다. 서버와 영상8189/리깅8190을 다시 켰다. 실제 생성은 하지 않았고, 이미 cancelled였던 리깅2개를 재실행하지 않았다.
- 근본 원인: 웹만 기동하는 `SPRITE_SKIP_COMFY=1` 환경에서 일반 rigging 워커는 꺼진8190에 queue 조회만 반복하고 엔진을 시작하지 않았다. 일반 리깅에도 lazy start + 준비 중 메시지 + 실패 시error를 추가했다. 다른 GPU 작업/앞선 리깅 작업의 대기 사유도 표시한다.
- 기동 중 취소를 지키도록 준비한 candidate ID만 다시 점유한다. `rigging.start_comfy()`는 중복 기동 잠금과 경과120초 한도 적용. 새 startup regression4개 + 기존 리깅/FIFO/MCP10개 총16개 통과.
- 운영 status API에서 spriteReady/rigging.comfy/modelsReady true, 필수 리깅노드8개 존재, 빈 큐 확인. 새 이미지의 전체 분리/패키징 추론은 미실행. 기록 `outputs/live2d-queue-fix-20261121/validation.json`. 현재 서버 로그 `logs/team-live2d-fixed-20261121.*.log`.

### 11/21 MCP 여백·자동 크기 설정 추가

- 사용자 지적이 맞았다. 기존 MCP의 여백은20%로 하드코딩됐고 웹의 자동 크기 선택지도 없었다. 길이(duration)/시트수(frame_count)/명시 크기(width,height)는 이미 노출되어 있었다.
- MCP버전1.1.0: `motion_padding` enum0/10/20/30/40/50/58, `size_mode` explicit/auto_quality/auto_original/auto_safe/auto_fast 추가. explicit768px/여백20% 기존 기본값을 보존한다. 사이트 기본(3초·8프레임·자동추천·10%)은 네 항목을 명시해 사용한다. 실제 적용값은 resolvedSettings로 반환한다.
- 테스트11개 통과. 실제 격리 MCP→API→DB에서 자동 크기·여백10/58·프레임/길이 저장,15 거절 확인. 운영 public tools/list 새 enum/default 확인 및 사이트200. 새 운영 영상 생성 없음. 기록 `outputs/mcp-settings-audit-20261121/validation.json`.
- 기동 당시 활성/대기0개 확인 후 웹/MCP만 재시작. 현재 로그 `logs/team-mcp-settings-20261121.*.log`. 클라이언트는 도구 목록 갱신 필요. 사이트 고급설정 전체가 MCP와 동등하다고 말하지 않는다.

## 11/23 바탕화면 원클릭 시작 배치

- 사용자 요청으로 실제 바탕화면 `C:/Users/SKYLIGHT/Desktop/SpriteLab + Live2D 켜기.bat` 생성. 실행 본체는 `tools/start_site_live2d.py`.
- 더블클릭하면 사이트7866/MCP7870과 Live2D8190을 숨김 프로세스로 시작하고 준비 완료 후 공개 사이트의 `/#/create/rig`를 기본 브라우저로 연다. 창이 닫혀도 서비스는 계속 실행된다. CLI 점검은 `--no-browser`.
- 이미 정상 실행 중인 서비스는 재사용한다. 별도 launcher 파일 잠금으로 시작 도중 중복 더블클릭을 막는다. 실패하면 배치 창을 남기고 `logs/oneclick-site.stderr.log`, `logs/oneclick-live2d.stderr.log` 위치 안내. Live2D 신규 기동 전 여유 RAM2GB 확인. 다른 앱/활성 작업을 종료하지 않는다.
- 11/23 실제 cold start로 사이트/MCP/Live2D 준비 성공, 시작 중 중복 실행 억제, 준비 후 재실행 시 PID 유지 확인. 공개 사이트200/리깅 system_stats200. 영상 생성과 진단용8192/8193 기동은 하지 않았다. 테스트에서는 브라우저 자동 열기만 생략했다.
- 확인 기록 `outputs/desktop-launcher-20261123/validation.json`. 현재 서버 기동 로그는 `logs/oneclick-site.*.log`, 리깅 기동 로그는 `logs/oneclick-live2d.*.log`.

### 11/23 원클릭 모션 엔진 누락·영상 무한 대기 수정

- 기존 원클릭은 사이트/MCP+Live2D만 켜고 `SPRITE_SKIP_COMFY=1`로 모션8189를 누락했다. 영상 워커도 오프라인8189를 건너뛰어 queued가 무기한 유지됐다. 사용자 지적에 따라 수정했다.
- 기존 바탕화면 배치와 `tools/start_site_live2d.py` 경로 그대로 사이트7866/MCP7870 → 모션8189 → Live2D8190 세 단계를 실행한다. `--motion-worker`와 `logs/oneclick-motion.*.log` 추가. SKIP 환경은 서버의 무분별한 전체 엔진 자동기동을 피하기 위해 유지하고, 실행기가 필요한 두 엔진을 명시적으로 켠다. 정상 서비스는 재사용한다.
- 영상 워커도 모션 엔진 lazy start, 준비/다른 GPU 작업 대기 메시지, 준비 실패/error, 이용조건 미확인/error 처리를 한다. 기동 중 취소는 기존 candidate ID 재확인으로 지킨다.
- `idle_tool.start_comfy()`는 스레드+프로세스 파일 잠금으로 실행기와 워커의 동시 기동을 직렬화한다. 신규 기동 RAM2GB 확인, 경과120초 한도 및 자기 프로세스 timeout 정리 적용.
- 확인 당시 문제의 작업86882653809a196669b89c5c4dc72d01은 이미 cancelled, 활성/대기0개였다. 취소를 되돌리거나 중복 생성하지 않았다. 모션8189를 켜고, 큐가 모두 빈 상태에서 웹/MCP만 재시작해 수정 반영했다. 리깅8190과 진단8192/8193는 건드리지 않았다.
- 영상 startup 회귀4개(콜드기동/실패/기동 중 취소/다른 GPU 작업 대기)와 기존 Live2D/MCP/FIFO 포함21개 통과. 공개 사이트200, 두 엔진 system_stats200, 실제 공개 MCP get_service_status 성공, 실행기 재실행 시 모든 서비스 PID 유지. 신규 운영 생성은0개.
- 증거: `outputs/desktop-launcher-20261123/motion-fix-validation.json`, `motion-fix-mcp-status.json`. 현재 웹 로그 `logs/oneclick-site.*.log`, 모션 로그 `logs/oneclick-motion.*.log` 및 `logs/comfy.*.log`.
