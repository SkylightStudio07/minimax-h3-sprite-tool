"""Build a portable prompt/handoff pack using only the standard library; no inference."""
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'DOCS/gamejam-prompt-pack-20261117'


def build():
    OUT.mkdir(exist_ok=True)
    presets = []
    def add(pid, label, action, loop, weapon, motion, note, strength='normal'):
        presets.append(dict(id=pid, label=label, subjectType='human', weaponClass=weapon,
            reviewStatus='draft-not-rendered', promptTemplate=motion,
            siteSettings=dict(animationType=action, loop=loop, motionStrength=strength,
                duration=3, frameCount=24, workflowId='standard'), note=note))
    add('quiet-idle', '편안한 대기', 'idle', True, 'any',
        'A restrained living idle of {identity}. Keep the feet at the original support positions. '
        'Small relaxed adjustments pass through the wrists and elbows while the fitted clothing and equipment '
        'retain their solid proportions. Loose hair tips and hems move softly with a slight delay. '
        'Keep these movements small and continuous, connecting the same movement phase across the loop.',
        '호흡·가슴 팽창 지시를 기본으로 넣지 않는다. 목각인형 같으면 몸 전체를 크게 흔들기보다 관절 연결과 완급을 조정한다.', 'low')
    add('gun-settle-idle', '총을 받친 대기 · 실험', 'idle', True, 'gun',
        'A quiet low-ready idle of {identity}, holding {weapon} in the original grip. '
        'Both hands stay closed at their existing contact points. The forearms support the weight of the weapon. '
        'A tiny wrist correction lets the muzzle settle by about one trigger-guard width, then drift back gently. '
        'Elbows soften first and the heavy rigid weapon follows with a short delay; avoid an evenly timed up-down demonstration. '
        'Keep the original low-ready direction throughout, the fitted torso silhouette steady and both feet planted. '
        'Hair tips move softly and settle with their own delayed timing. Connect movement smoothly across the loop.',
        '11/9 사용자가 총의 목각인형 같은 왕복을 지적한 뒤 제안한 수정 방향. 이 문장은 생성하지 않았으며 사용자 요청으로 시험이 중단된 상태다.', 'low')
    add('aim-idle', '조준 대기', 'idle', True, 'gun',
        'A restrained aiming idle of {identity}. Keep {weapon} in the original grip, sight line toward {direction}. '
        'Allow a minute aim correction through the wrists and soft elbows while the weapon remains one rigid object. '
        'The shoulders receive this tiny adjustment without changing the fitted torso proportions. '
        'Keep the original support stance and steady gaze, with small delayed motion in loose hair or cloth. '
        'Maintain an unhurried continuous movement phase across the loop.',
        '원화가 이미 조준 자세일 때 사용. 원화가 낮은 총 자세면 이 프리셋을 자동 선택하지 않는다.', 'low')
    add('gun-single-shot', '제자리 단발 사격', 'attack', False, 'gun',
        'One physical shot by {identity} using {weapon} toward {direction}. '
        'Set the supporting stance, bring the existing weapon onto its appropriate sight line and fire once. '
        'Both hands keep their actual grip positions. Recoil travels from the rigid weapon into the arms, shoulders '
        'and hips, with the supporting knees receiving the impulse. Add one compact flash only at the real muzzle, '
        'followed by a small fading smoke puff. Restore balance and return to a readable ready stance.',
        '리볼버·권총·산탄총을 구분해 weapon에 적는다. 원화에 없는 탄피·재장전·두 번째 총은 지시하지 않는다.')
    add('gun-step-shot', '한 발 내디디며 사격', 'attack', False, 'gun',
        'One decisive step-in shot by {identity}, holding {weapon}. '
        'Push from the rear supporting leg and place the front foot one short step toward {direction}. '
        'Carry the hips forward with the step while raising the weapon into its appropriate firing grip. '
        'As the front foot plants, fire once from the actual muzzle with a compact flash. '
        'Elbows fold and shoulders receive the recoil, with the rear leg stabilizing the stance. '
        'Recover aim, shift weight back and return the stepping foot to the original ready position. '
        'Hair and loose cloth trail the step and settle afterward.',
        '발을 실제로 들고 디디는 동작. 발 미끄러짐·프레임 밖 이펙트를 확인한다.', 'high')
    add('blade-horizontal', '빠른 횡베기', 'attack', False, 'blade',
        'One forceful horizontal cut toward {direction} by {identity} with {weapon}. '
        'Keep the weapon in the same actually holding hand. Plant the leading foot, load weight into the supporting leg '
        'and coil the hips and shoulders briefly. Drive the cut through hip rotation, then shoulder, elbow and wrist. '
        'The blade sweeps across the space in front of the character in one fast clear arc. '
        'The empty hand counterbalances. Stop the blade under control, then regain the original ready stance. '
        'Hair and clothing follow the body with a short delay.',
        '빈손으로 휘두르거나 무기를 두고 주문을 쓰는 결과를 거절한다. 쿠나이는 짧은 칼로 기술한다.', 'high')
    add('blade-downward', '빠르게 내려베기', 'attack', False, 'blade',
        'One decisive overhead-to-forward downward cut by {identity} with {weapon}. '
        'Use the original weapon grip. Set the rear leg, raise the existing blade briefly above the weapon-side shoulder '
        'and drive it down and forward toward {direction}, ending near the forward hip. '
        'The hips and shoulders lead; the front knee receives the weight as the foot plants. '
        'Make the strike fast after a short anticipation, then let the follow-through settle into a balanced ready stance.',
        '검끝의 시작→끝 방향을 명시한다. 루프 자동 복귀 때문에 공격이 약해지지 않도록 attack loop=false.', 'high')
    add('walk-in-place', '제자리 걷기', 'walk', True, 'any',
        'A continuous in-place walk by {identity}, facing {direction}, already moving at the beginning. '
        'Alternate both legs through contact, weight acceptance, passing and swing. The upper body counter-rotates '
        'gently against the hips. Preserve the original carried equipment and its grip, adapting the arm swing to the load. '
        'Maintain the same screen position and cadence, with delayed cloth and hair motion. '
        'Continue the gait through the ending at the matching phase without an opening or closing idle.',
        '상반신을 고정해 다리만 걷게 만들지 않는다. 한쪽 다리 반복과 발 미끄러짐을 확인한다.')
    add('run-in-place', '제자리 달리기', 'run', True, 'any',
        'A continuous in-place run by {identity}, facing {direction}, already running at the beginning. '
        'Alternate clear push-off, short flight and landing phases for both legs. Use a modest forward lean and '
        'coordinated hip and shoulder counter-rotation. Adapt the arm drive to the original carried equipment and grip. '
        'Loose hair and cloth trail the motion. Keep the same screen location and cadence through the ending, '
        'with the same gait phase at the loop boundary and no finishing pose.',
        '신체 관절·상체 동작을 허용한다. 총을 든 채 자유로운 양팔 스윙을 요구하지 않는다.', 'high')
    add('small-hit', '작은 피격 반응', 'hit', False, 'any',
        'One brief hit reaction by {identity} from an unseen impact arriving from {direction}. '
        'The upper body recoils slightly away from the impact, elbows tighten and one supporting knee yields to receive it. '
        'Retain the original equipment in the same hands. Regain balance and settle back into the ready stance. '
        'Hair and loose cloth follow with a short delay. Keep the reaction readable and compact.',
        '공격자·상처·혈흔은 기본으로 추가하지 않는다. 방향은 맞는 쪽을 뜻한다.')
    add('cast-pulse', '짧은 스킬 발동', 'cast', False, 'none-or-reference-emitter',
        'One controlled skill release by {identity} toward {direction}. Use only the casting hand or emitter '
        'specified in the character reference and notes. Shift weight into a stable stance, gather a small local '
        '{effect_color} glow at that point, then release one compact pulse forward. '
        'The arm, shoulder and hips participate in the gesture; the face and original equipment stay readable. '
        'Let the pulse and glow fade, then settle into the original ready stance.',
        '장비와 능력 발원점을 모르면 물어본다. 팔·지팡이·발사구를 새로 만들지 않는다.')

    presets[0]['reviewStatus']='rendered-smoke-not-approved'
    pack=dict(schemaVersion=1,version='gamejam-prompt-pack-20261117',scope='human side-view sprites',
        status='site-and-mcp-linked; quiet-idle smoke rendered; no preset quality approval',
        variables=dict(identity='the exact original character in the reference',weapon='the original held weapon',
            direction='the same direction as the reference',effect_color='pale cyan'),
        samplingHints=dict(preferredIfAvailable='turbo-v4',fallback='quality',workflowId='standard',
            note='11/17 공개 MCP로 Turbo v4 준비 상태와 단일 idle 생성을 확인했다. 모델 선택은 프리셋 적용과 별도로 표시한다.'),
        applyPolicy=dict(overwritePromptOnlyOnExplicitApply=True,preserveSeed=True,preserveImage=True,
            preserveBackgroundRemoval=True,preserveEffectSettings=True,neverGenerateOnSelect=True),
        presets=presets)
    (OUT/'presets.json').write_text(json.dumps(pack,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    public={k:pack[k] for k in ('schemaVersion','version')}
    public['presets']=[{k:p[k] for k in ('id','label','weaponClass','reviewStatus','promptTemplate','siteSettings')} for p in presets]
    (ROOT/'web/assets/sprite-motion-presets.json').write_text(json.dumps(public,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    lines=['게임잼 스프라이트 동작 설명 초안', '모두 품질 검증 전 초안. quiet-idle은 MCP 기능 시험으로 한 번 생성했다. 영어 설명만 복사한다.', '']
    for preset in presets:
        lines.extend([f"[{preset['label']}]",f"동작={preset['siteSettings']['animationType']} / 루프={preset['siteSettings']['loop']}",
            preset['promptTemplate'].format(**pack['variables']),f"메모: {preset['note']}",''])
    (OUT/'COPY_PASTE_PROMPTS.txt').write_text('\n'.join(lines),encoding='utf-8')
    (OUT/'LAPTOP_GPT_INSTRUCTIONS.txt').write_text('''너는 참조 이미지 한 장으로 만드는 2D 게임 스프라이트의 동작 프롬프트 작성자다.
사용자는 이미지와 원하는 동작을 주고, 사이트에서 직접 생성한다. 사이트 조작이나 원격 PC 접속은 하지 않는다.

이미지를 보고 실제 캐릭터 종류·방향·그림체·무기·무기 잡은 손·지지 다리를 먼저 확인한다. 안 보이는 부분과 능력은 추측하지 않는다.
원화의 장비 구조와 손잡이 위치를 유지한다. 리볼버를 자동권총으로, 산탄총을 소총으로 바꾸지 않는다.
본 팩은 인간형 측면 스프라이트용이다. 기계·괴물은 무릎/허리/호흡을 무조건 적용하지 말고 실제 관절·구동부에 맞게 새로 작성한다.

출력은 ① 한국어 동작 요약 한 줄 ② 사이트 설정 ③ 복사할 영어 동작 설명 ④ 확인할 결함 2개로 한다.
영어 설명은 대략 100~180단어를 목표로 하되 불필요한 문장으로 길이를 채우지 않는다. 최대 3800자.
사이트는 카메라·원화 보존·루프·배경·눈/입 설정·음성 메타데이터를 별도로 붙인다. <Picture 2>, [Shot 1], overall_soundscape 같은 전체 Comfy 프롬프트를 직접 만들지 않는다.
손과 무기만 흔드는 공격 대신 지지 다리→골반→어깨→팔→무기의 연결을 구체적으로 쓴다.
idle은 동작을 작게 한다. 가슴 팽창·스쿼트·규칙적인 총 왕복을 기본으로 넣지 않는다. 몸통의 견고한 비율과 관절의 작은 조정을 긍정형으로 기술한다.
총을 든 대기는 같은 두 손 그립, 총의 무게, 작은 관절 조정과 지연된 정착을 기술한다. 약간의 움직임도 영상에서 커질 수 있으므로 보장을 하지 않는다.
walk/run은 연속 루프, attack/hit/cast는 한 번 재생으로 작성한다. attack의 loop를 자동으로 켜지 않는다.
배경·무기·소품·발원점·이펙트를 원화/사용자 요청 없이 추가하지 않는다. 다른 캐릭터의 혈흔·무기를 공통 문장에 섞지 않는다.
혈계 능력 같은 효과는 사용자가 확인해준 해당 캐릭터 프롬프트에만 넣는다. 효과는 한 가지, 작은 크기, 실제 발원점과 타이밍으로 명시한다.
사이트의 이펙트 설정과 본문에 다른 효과가 중복되지 않게 한다. 픽셀은 픽셀 원화가 있을 때 그 원화의 스타일을 유지한다.
설정 예: duration=3, frameCount=24(선택 시트 장수), workflowId=standard. 모델은 사용 가능한 Turbo v4 8스텝 또는 기본 quality 20스텝을 사용자가 고른다.
frameCount=24는 원본 영상 총 프레임 수가 아니다. 현재 3초 경로의 원본은 24FPS·73프레임이었다.
원화의 방향이 불명확하면 facing=preserve로 두고, 옆모습이 아닌 원화를 자동으로 옆모습으로 바꾸지 않는다.
시드·원본·출력 버전을 보존하고 원본 MP4와 누끼 전 시트를 확보한다. AI 누끼가 흰 셔츠·머리카락·무기 윤곽을 손상할 수 있다.
프리셋을 검증된 완성 레시피라고 말하지 않는다. 이 팩의 문장들은 대부분 기존 시행착오를 반영한 미생성 초안이다.
''',encoding='utf-8')
    (OUT/'HANDOFF.md').write_text('''# 다른 개발 세션에 넘길 지침

2026-11-17. 사용자 후속 요청으로 사이트와 MCP에 프롬프트셋을 연결했다. 이후 사용자가 MCP 단일 생성 시험을 승인하여 치비 idle 하나가 완료됐다. 다른 세션이 추가 생성·재시작을 자동으로 시작하지 않는다. 최신 상태는 `MCP.md`, `SITE_INTEGRATION.md`와 통합 세션 인계서를 확인한다.

## 요청과 파일

사용자는 게임잼 현장에서 직접 사이트를 사용하기 쉽게 동작 프롬프트셋을 만들고 다른 세션에 넘기려 한다. `presets.json`은 편집 가능한 데이터이며 사이트 API에 바로 POST하는 파일이 아니다. `COPY_PASTE_PROMPTS.txt`는 당장 동작 설명 칸에 복사할 초안, `LAPTOP_GPT_INSTRUCTIONS.txt`는 노트북 GPT에 주는 지침이다.

## 현재 코드와 연결 위치

- 운영·개발 프로젝트 `G:/Minimax`. `G:/111/service-prototype`은 뒤처져 있으므로 쓰지 않는다.
- 시작 문서 `G:/Minimax/DOCS/SESSION_HANDOFF.md`, 실험 기록 `DOCS/TURBO_V4_COMPARISON.md`.
- 프론트 `web/index.html`의 기존 폼에 동작 프롬프트셋을 연결했다. `web/assets/sprite-motion-presets.js`가 선택·변수 확인·명시적 적용을 처리하며 JSON은 이 빌더가 원본 데이터에서 만든다. 별도 패널을 중복 제작하지 않는다.
- `web/assets/sprite-prompts.js`: 이미지 분석과 Gemini 동작 설계, 수동 입력 보존, 명시적 적용, 설정 변경 시 기존 초안 무효화가 이미 있다. 별도 분석 패널을 중복 제작하지 않는다.
- `sprite_prompts.py`: 이미지 특징 분석/동작 기획 백엔드. 프리셋의 동작 원칙을 AI 설계 입력으로 쓸 수 있으나 특정 캐릭터 특징을 공통 지침에 고정하지 않는다.
- `idle_tool.py`: `animation_prompt`가 공통 제약을 붙인다. 11/17 조회 코드에서는 `PROMPT_REVISION='sprite-motion-v10-restrained-idle'`, `samplingMode='turbo-v4'` 지원과 실제 8스텝 그래프 연결이 있다. 과거 문서의 'v4 미연결' 상태를 그대로 믿지 않는다. 실행 서버가 최신 코드인지는 별도 확인한다.
- 이 팩의 promptTemplate은 완성 그래프 프롬프트가 아닌 '동작 설명'이다. 전체 카메라/배경/눈/소리 블록을 중복 첨부하지 않는다.
- 현재 idle 래퍼는 연속된 움직임·일정 진폭을 요구한다. 총을 일정하게 반복 왕복시키는 부작용을 검토한다. 짧은 새 프리셋과 래퍼가 충돌하면 둘 중 하나를 정리하고 실제 최종 prompt를 확인한다.
- 기본 facing=preserve 래퍼는 몸통 방향까지 고정한다. 동적인 공격에 골반 회전이 필요하면 기존 image-guided 경로/방향 처리와 맞추고 원화 방향을 임의 추정하지 않는다.
- `sprite_combat.py`가 이펙트를 따로 조립한다. 이펙트 설정과 본문이 서로 다른 효과를 지시하지 않게 한다. `combatEffect=subtle`은 검 전용 프롬프트 경로이므로 총·idle에 적용하지 않는다.

## 권장 현장 UI

1. 이미지 업로드 → 동작 카드 선택 → 필요하면 무기/방향 확인 → '설명 적용' → 기존 생성 버튼.
2. 카드는 짧은 한국어 제목·동작 요약·상태 표시. 예시 이미지는 실제로 해당 프리셋에서 생성한 결과일 때만 연결한다. 기존 샘플을 새 프리셋의 검증 결과처럼 표시하지 않는다.
3. idle/이동/공격으로 나누고 첫 화면에 전부 긴 프롬프트를 펼치지 않는다. 고급 설정은 기존 위치를 유지한다.
4. 적용할 설명과 변경될 설정을 표시한다. 선택만으로 생성하지 않고, 수동 프롬프트를 조용히 덮어쓰지 않는다.
5. preset의 siteSettings만 기존 UI 검증을 거쳐 적용한다. 원화·seed·배경 제거·모델·이펙트 선택은 별도 확인 없이 바꾸지 않는다. samplingHints는 참고 사항이다.
6. 인간형/무기 호환성을 확인한다. 칼 없는 캐릭터에게 칼 프리셋을 적용하면 무기를 만들어내지 말고 안내한다. 애매하면 사용자가 확인하도록 한다.
7. JSON 문자열은 텍스트로 렌더링하고 HTML로 직접 삽입하지 않는다. 누락 변수·모르는 설정 값은 거절한다.

## 검증·운영

- quiet-idle만 `rendered-smoke-not-approved`, 나머지는 `draft-not-rendered`. MCP 단일 기능 시험은 프리셋 전체의 품질 승인이 아니다.
- 11/9 제안한 총 왕복 개선은 생성 전에 사용자가 중단했다. 자연스러움 개선이 완료됐다고 표시하지 않는다.
- 11/8의 짧은 v4 idle은 가슴 변화가 줄었으나 총 왕복이 목각인형 같다는 사용자 평가를 받았다. 원본: `outputs/turbo-v4-quiet-idle-20261108/`.
- 사용자가 승인한 MCP 단일 시험은 완료됐다. 추가 생성은 새 요청 범위에서 순차1개씩 진행하고 기존 영상을 보존한다.
- 768px·3초·v4 8스텝에서 실제 약3분 수준의 과거 결과가 있다. 즉시 생성 또는 모든 기기 속도를 보장하지 않는다.
- 완료 기준: 프리셋 선택·변수 확인·명시적 적용·수동 입력 보호·루프/무기 호환성·이펙트 중복 방지 확인. 생성 승인 후 대표 idle/공격 각각 결과를 보고 검증 상태를 갱신한다.
- 백엔드가 실제 사용한 최종 prompt와 settings를 결과에 보존한다. 원본 MP4와 원본 시트를 다운로드할 수 있게 유지한다.

프리셋을 사이트에 연결한 뒤 사용자에게 화면과 변경 내용을 검토 가능하게 보여준다. 공개 서버 재시작/배포는 현재 사용자의 범위와 다른 세션 작업 상태를 확인하고 진행한다.
''',encoding='utf-8')
    (OUT/'README.md').write_text('''# 게임잼 스프라이트 프롬프트 인계 묶음

- 개발 세션: `SITE_INTEGRATION.md`와 `HANDOFF.md`부터 읽는다. `presets.json`은 기존 사이트의 선택/명시적 적용 흐름에 연결되어 있다.
- 노트북 GPT: `LAPTOP_GPT_INSTRUCTIONS.txt`를 먼저 주고 원화·원하는 동작을 입력한다.
- 즉시 복사: `COPY_PASTE_PROMPTS.txt`에서 영어 동작 설명을 골라 사이트에 붙인다. 무기와 방향은 실제 원화에 맞춘다.
- 11종 모두 품질 검증 전 초안이다. quiet-idle은 MCP 기능 시험으로 한 번 생성했다. 이 스크립트는 프리셋 데이터와 인계 묶음만 갱신한다. 사이트/MCP 연동 상태는 SITE_INTEGRATION.md와 MCP.md를 확인한다.
- `presets.json`은 프리셋 데이터이지 인증정보·원화가 포함된 실행 요청이 아니다.
- 사용자 승인으로 MCP 단일 시험을 완료했다. 추가 작업을 자동 시작하지 않는다. 현장 이용 규정 확인은 사용자 판단에 따른다.
''',encoding='utf-8')
    # Offline-only structural checks; no project runtime or model is imported.
    data=json.loads((OUT/'presets.json').read_text(encoding='utf-8'))
    assert len({p['id'] for p in data['presets']})==11
    for preset in data['presets']:
        prompt=preset['promptTemplate'].format(**data['variables'])
        assert len(prompt)<=3800 and '{' not in prompt
        assert 'kunai character' not in prompt and 'blood pool' not in prompt
        settings=preset['siteSettings']
        assert settings['loop']==(settings['animationType'] in ('idle','walk','run'))
    (OUT/'validation.json').write_text(json.dumps(dict(presetCount=11,jsonParses=True,variablesResolve=True,
        promptsWithin3800Characters=True,loopRulesPass=True,builderPerformsGeneration=False,siteLinked=True,
        renderedSmokePresetIds=['quiet-idle'],presetQualityApproved=False),indent=2),encoding='utf-8')
    (OUT/'MCP.md').write_text((ROOT/'DOCS/MCP.md').read_text(encoding='utf-8'),encoding='utf-8')
    target=ROOT/'outputs/gamejam-prompt-pack-20261117-site.zip'
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as z:
        for path in sorted(OUT.iterdir()):
            if path.is_file():z.write(path,path.name)
    with zipfile.ZipFile(target) as z:assert z.testzip() is None
    print('READY',OUT,'PRESETS',len(presets),'ZIP',target,flush=True)


if __name__=='__main__':build()
