# Gemini 정밀 분리 · V2 뷰어 · Unity 임포터 0.6.0

두 저장소를 사이트에 합친 기록입니다.

- [gemini-nanobanana-rigging](https://github.com/SkylightStudio07/gemini-nanobanana-rigging): 레이어 분리 도구와 브라우저 뷰어
- [SpriteLab-Packages](https://github.com/SkylightStudio07/SpriteLab-Packages) 0.4.0: Unity V2 대기 동작

## Gemini 정밀 분리

리깅 화면의 고급 설정에서 레이어 분리 방식으로 고릅니다. `rigging_gemini.py`가 맡고 GPU를 쓰지 않습니다.

1. 배경이 불투명하면 CPU 배경 제거를 먼저 합니다. 긴 변은 1536px로 줄입니다.
2. Gemini 텍스트 모델이 그림을 한 번 보고 파츠, 앞뒤 순서, 눈·입 위치, 관절 13개를 정합니다.
3. 파츠마다 이미지 모델을 한 번씩 부릅니다. 첫 장은 혼자, 나머지는 세 장씩 함께 부릅니다.
4. `vendor/layer-split/layer_tool.py`가 배경색을 지우고 위치를 맞춘 뒤, 보이는 곳에 원본 픽셀을 되돌립니다.
5. See-through와 같은 레이어 목록으로 바꿔 기존 패키저에 넘깁니다. 편집기, PSD, 공유, Unity 내보내기는 그대로입니다.
6. 관절은 결과의 시작 뼈대(`rigEditor`)로 저장합니다. 편집기에서 옮길 수 있습니다.

### 켜는 법과 비용

기본은 꺼짐입니다. `.env`에 넣고 서버를 다시 시작합니다. 인증은 BGM이 쓰는 Gemini 설정을 그대로 씁니다.

```
RIGGING_GEMINI=admin
RIGGING_GEMINI_DAILY_USD=5
```

- `admin`은 관리자만, `team`은 승인된 팀원 모두 쓸 수 있습니다.
- 기본 모델 `gemini-nano-banana-3` 2K는 장당 약 $0.0504입니다. 단가는 저장소에 적힌 2026-12 값이라 청구서와 다를 수 있습니다.
- 한 작업은 최대 16장입니다. 요청할 때마다 비용 동의가 필요합니다.
- 자동 재시도는 없습니다. 실패하면 새 호출을 멈춥니다. 같은 그림을 다시 요청하면 이미 만든 장은 다시 쓰고 나머지만 만듭니다.
- 호출 기록은 `data/gemini-layers-spend.jsonl`에 남고, 실패한 호출도 한도에 넣습니다.
- 분석 호출 비용은 한도 계산에 넣지 않습니다.
- 그림은 Google로 전송됩니다.

작업 파일은 `outputs/gemini-layers/<작업 ID>/`에 남습니다. 끝나지 않은 작업은 `pending/` 아래에 있습니다.

## V2 뷰어

`/rig-viewer/index.html?lang=ko&zip=<V2 ZIP 주소>`입니다. 결과 상세의 **움직여 보기**가 이 주소를 엽니다. 저장소 템플릿 캐릭터 그림은 재사용 금지라 넣지 않았습니다.

## Unity 임포터 0.6.0

저장소의 동작을 사이트판에 3방향으로 병합했습니다. 통째로 덮어쓰면 사이트판의 웹 스킨 웨이트, 타임라인 클립, 표정 차분, `unityPixelsPerUnit`이 사라집니다. 기준 커밋은 `ef890fd`입니다.

- 끝 뼈는 `hair_<id>_tip`과 웹 편집기의 `hair_tip_<id>`를 모두 읽습니다.
- 웹에서 만든 스킨(`layerMeshes`)이 있으면 임포터가 뼈를 추가하지 않습니다.
- 웹의 자동 뼈대에도 꼬리 뼈가 생겼습니다. 꼬리는 골반에 붙습니다.
- 원클릭 링크는 **Enable for this project**를 누른 프로젝트에서만 받습니다.
