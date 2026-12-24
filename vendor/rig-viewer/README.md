# rig-viewer

[gemini-nanobanana-rigging](https://github.com/SkylightStudio07/gemini-nanobanana-rigging) b1c5e51의 `viewer/`에서 `index.html`과 `viewer.js`만 가져왔습니다. MIT 라이선스입니다.

사이트용으로 고친 곳에는 `Sprite Lab:` 주석이 있습니다.

- 웹 본 편집기의 끝 뼈 이름(`hair_tip_<id>`)과 저장된 스킨 웨이트(`layerMeshes`)를 읽습니다.
- 공개 페이지가 `window.SPRITE_LAB_RIG`로 넘긴 리그를 재생하고, `?obs=1`이면 캐릭터만 보여 줍니다.
- 눈동자와 고개가 마우스를 조금 따라갑니다. `window.rigViewer`로 멈춤, 시선, 불러오기 상태를 다룹니다.

`viewer/templates/`의 캐릭터 그림은 재사용 금지(all rights reserved)라 넣지 않았습니다. 쇼케이스에 올린 그림은 `tools/publish_showcase_rig.py`가 git 밖의 `data/`에 복사합니다.
