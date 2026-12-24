/* Rig viewer for the "Rigging V2" folder written by export_rigv2.py
   (manifest.json + rig-v2.json + layers/ + expressions/).

   It rebuilds in the browser what the Sprite Lab Unity importer builds: one grid mesh per part,
   two-bone skin weights chosen from the part id, hair / tail bones added per part, and the same
   idle motion, blink and gestures. No dependencies, no build step, nothing leaves the browser. */
'use strict';
(function () {
  const PPU = 100; // Unity pixels per unit: motion amounts given in world units are multiplied by this
  const DEG = Math.PI / 180;
  const $ = (id) => document.getElementById(id);
  const clamp01 = (v) => Math.min(1, Math.max(0, v));
  const smooth = (v) => { v = clamp01(v); return v * v * (3 - 2 * v); };
  const lerp = (a, b, t) => a + (b - a) * t;

  // ---------------------------------------------------------------- text
  const TEXT = {
    en: {
      emptyTitle: 'Drop a rig folder or ZIP here',
      emptyBody: 'The folder written by export_rigv2.py: manifest.json, rig-v2.json, layers/ and expressions/.',
      emptyLocal: 'Files are read in your browser. Nothing is uploaded.',
      load: 'Load', openFolder: 'Open folder', openZip: 'Open ZIP',
      templates: 'Templates', templatesHint: 'Rigs made with this skill. The sliders are set to the values each one uses in the game.',
      gestures: 'Gestures', tilt: 'Tilt', laugh: 'Laugh',
      face: 'Face', blink: 'Blink', smile: 'Smile eyes', talk: 'Talk', autoBlink: 'Blink automatically',
      idle: 'Idle motion', idleOn: 'Play idle motion', reset: 'Reset values',
      view: 'View', bgChecker: 'Checker', bgDark: 'Dark', bgLight: 'Light', bgGreen: 'Green',
      showBones: 'Show bones', showMesh: 'Show mesh', fit: 'Fit to window', viewHint: 'Wheel to zoom, drag to move.',
      layers: 'Layers (back to front)', all: 'All', none: 'None',
      idleSpeed: 'Speed', bodySway: 'Body sway (°)', headFollow: 'Head sway (°)', breathing: 'Breathing',
      bodyBob: 'Body bob', hipSlide: 'Weight shift', armSway: 'Arm sway (°)', hairSway: 'Hair sway (°)', propSwing: 'Tail / ribbon swing (°)',
      gestureScale: 'Gesture size',
      loading: 'Loading…', noManifest: 'No manifest.json with a rig-v2.json next to it was found.',
      badManifest: 'manifest.json has no canvas or parts.', badRig: 'rig-v2.json has no bones.',
      missingFile: 'Missing file: ', loadFailed: 'Could not load: ', zipMethod: 'This ZIP uses a compression this page cannot read.',
      info: (r) => `${r.W} × ${r.H} px · ${r.partCount} layers · ${r.exprCount} expression layers · ${r.bones.length} bones`,
      noClosedEyes: 'This rig has no closed-eye layer, so it does not blink.',
      noSmile: 'no smile-eye layer', noMouth: 'no open-mouth layer',
      lacks: 'Not in this rig: ',
    },
    ko: {
      emptyTitle: '리그 폴더나 ZIP을 여기에 끌어다 놓으세요',
      emptyBody: 'export_rigv2.py가 만든 폴더입니다: manifest.json, rig-v2.json, layers/, expressions/.',
      emptyLocal: '파일은 브라우저 안에서만 읽습니다. 어디에도 올라가지 않습니다.',
      load: '불러오기', openFolder: '폴더 열기', openZip: 'ZIP 열기',
      templates: '템플릿', templatesHint: '이 스킬로 만든 리그입니다. 슬라이더는 캐릭터마다 게임에서 쓰는 값으로 맞춰집니다.',
      gestures: '몸짓', tilt: '갸웃', laugh: '들썩',
      face: '표정', blink: '깜빡', smile: '웃는 눈', talk: '말하기', autoBlink: '자동으로 깜빡이기',
      idle: '대기 동작', idleOn: '대기 동작 재생', reset: '값 되돌리기',
      view: '보기', bgChecker: '체크', bgDark: '어둡게', bgLight: '밝게', bgGreen: '초록',
      showBones: '뼈 보기', showMesh: '메시 보기', fit: '창에 맞추기', viewHint: '휠로 확대, 끌어서 이동.',
      layers: '레이어 (뒤 → 앞)', all: '모두', none: '없음',
      idleSpeed: '속도', bodySway: '몸 흔들림 (°)', headFollow: '머리 흔들림 (°)', breathing: '숨쉬기',
      bodyBob: '상체 오르내림', hipSlide: '체중 이동', armSway: '팔 흔들림 (°)', hairSway: '머리카락 흔들림 (°)', propSwing: '꼬리 · 리본 흔들림 (°)',
      gestureScale: '몸짓 크기',
      loading: '불러오는 중…', noManifest: 'rig-v2.json과 같이 있는 manifest.json을 찾지 못했습니다.',
      badManifest: 'manifest.json에 canvas나 parts가 없습니다.', badRig: 'rig-v2.json에 bones가 없습니다.',
      missingFile: '파일이 없습니다: ', loadFailed: '불러오지 못했습니다: ', zipMethod: '이 ZIP은 이 페이지가 읽지 못하는 압축 방식입니다.',
      info: (r) => `${r.W} × ${r.H} px · 레이어 ${r.partCount}장 · 표정 레이어 ${r.exprCount}장 · 뼈 ${r.bones.length}개`,
      noClosedEyes: '감은 눈 레이어가 없는 리그라 깜빡이지 않습니다.',
      noSmile: '웃는 눈 레이어', noMouth: '벌린 입 레이어',
      lacks: '이 리그에 없는 것: ',
    },
  };
  const query = new URLSearchParams(location.search);
  // Sprite Lab: a published rig page sets { url, label, settings } here; ?obs=1 leaves only the character.
  const hosted = window.SPRITE_LAB_RIG || null;
  if (hosted) document.body.classList.add('hosted');
  if (query.get('obs') === '1') document.body.classList.add('embed');
  const player = { ready: false, error: '', done: 0, total: 0, paused: false, lookX: 0, lookY: 0,
    pause(value) { player.paused = value; }, look(x, y) { player.lookX = x; player.lookY = y; } };
  window.rigViewer = player;
  const lang = (query.get('lang') || navigator.language || 'en').toLowerCase().startsWith('ko') ? 'ko' : 'en';
  const T = TEXT[lang];
  document.documentElement.lang = lang;
  document.querySelectorAll('[data-i18n]').forEach((el) => { el.textContent = T[el.dataset.i18n]; });

  // ---------------------------------------------------------------- settings
  // Defaults are the Sprite Lab package defaults (RiggingV2Avatar / RiggingV1Avatar).
  const SLIDERS = [
    ['idleSpeed', 0.1, 3, 0.05, 0.8],
    ['bodySway', 0, 3, 0.05, 0.65],
    ['headFollow', 0, 3, 0.05, 0.45],
    ['breathing', 0, 0.03, 0.001, 0.008],
    ['bodyBob', 0, 0.2, 0.005, 0],
    ['hipSlide', 0, 0.3, 0.005, 0.08],
    ['armSway', 0, 6, 0.1, 0],
    ['hairSway', 0, 12, 0.1, 2.5],
    ['propSwing', 0, 20, 0.5, 5],
    ['gestureScale', 0, 3, 0.05, 1],
  ];
  const S = {
    idleOn: true, autoBlink: true,
    hairSpeed: 1.4, earTwitch: 12, earInterval: [2.5, 6], bustBounce: 0.05, shinSwing: 2.5,
    hipShift: 2, legStep: 0, propSwingSpeed: 1.1, flutterDrift: 0.14, flutterFlapDepth: 0.5, flutterFlapHz: 2.2,
    waveDegrees: 14, waveHz: 1.6, waveDuration: 2.6, blinkInterval: [2.5, 5.5], blinkDuration: 0.12,
  };
  const sliderBox = $('sliders');
  const sliderInputs = {};
  for (const [key, min, max, step, value] of SLIDERS) {
    S[key] = value;
    const label = document.createElement('label');
    label.className = 'slider';
    const name = document.createElement('span');
    name.textContent = T[key];
    const out = document.createElement('output');
    const input = document.createElement('input');
    Object.assign(input, { type: 'range', min, max, step, value });
    const show = () => { out.textContent = (+input.value).toFixed(step < 0.01 ? 3 : 2); };
    input.addEventListener('input', () => { S[key] = +input.value; show(); });
    show();
    label.append(name, out, input);
    sliderBox.append(label);
    sliderInputs[key] = { input, value, show };
  }
  // Back to the package defaults, then the given overrides (a template's own amounts).
  function setSliders(overrides) {
    for (const key in sliderInputs) {
      const s = sliderInputs[key];
      s.input.value = overrides && key in overrides ? overrides[key] : s.value;
      S[key] = +s.input.value; s.show();
    }
  }
  let templateSettings = null; // what "Reset values" goes back to while a template is shown
  $('resetSliders').addEventListener('click', () => setSliders(templateSettings));

  // ---------------------------------------------------------------- random (seedable so a fixed ?t= frame repeats)
  let seed = query.has('t') ? 12345 : (Math.random() * 2 ** 32) >>> 0;
  function random() {
    seed = (seed + 0x6d2b79f5) >>> 0;
    let r = seed;
    r = Math.imul(r ^ (r >>> 15), r | 1);
    r ^= r + Math.imul(r ^ (r >>> 7), r | 61);
    return ((r ^ (r >>> 14)) >>> 0) / 4294967296;
  }
  const randomRange = (a, b) => a + (b - a) * random();

  // ---------------------------------------------------------------- 2D affine matrices [a, b, c, d, e, f]
  // x' = a x + c y + e,  y' = b x + d y + f
  function mul(m, n) {
    return [
      m[0] * n[0] + m[2] * n[1], m[1] * n[0] + m[3] * n[1],
      m[0] * n[2] + m[2] * n[3], m[1] * n[2] + m[3] * n[3],
      m[0] * n[4] + m[2] * n[5] + m[4], m[1] * n[4] + m[3] * n[5] + m[5],
    ];
  }
  function trs(x, y, degrees, sx, sy) {
    const c = Math.cos(degrees * DEG), s = Math.sin(degrees * DEG);
    return [c * sx, s * sx, -s * sy, c * sy, x, y];
  }

  // ---------------------------------------------------------------- rig rules (ported from RiggingV2Importer.cs)
  const HAIR = 'hair_', TIP = '_tip', HAIR_ROOT = 0.2, HAIR_TIP = 0.5;
  const isTail = (id) => (id || '').toLowerCase().split(/[_ \-]/).includes('tail');
  function isHair(id) {
    const s = (id || '').toLowerCase();
    if (s.startsWith('swing_') || s.startsWith('flutter_')) return false;
    return s.includes('hair') || isTail(id);
  }

  // Sprite Lab: the web bone editor names tip bones hair_tip_<id>; this viewer's rules use hair_<id>_tip.
  function normalizeTips(parts, bones) {
    const renamed = new Map(parts.map((p) => [HAIR + 'tip_' + p.id, HAIR + p.id + TIP]));
    bones.forEach((b) => {
      b.name = renamed.get(b.name) || b.name;
      b.parent = renamed.get(b.parent) || b.parent;
    });
    return bones;
  }

  // Every hair / tail part gets a root bone under the head (tails: under the hips) and a tip bone under that.
  function addHairBones(parts, bones) {
    if (!bones.some((b) => b.name === 'head')) return bones;
    const has = (name) => bones.some((b) => b.name === name);
    const extra = [];
    for (const part of parts.filter((p) => isHair(p.id))) {
      const rootY = part.top + part.height * HAIR_ROOT;
      const midY = rootY + (part.top + part.height - rootY) * HAIR_TIP;
      const x = part.left + part.width * 0.5;
      if (!has(HAIR + part.id))
        extra.push({ name: HAIR + part.id, parent: isTail(part.id) && has('hips') ? 'hips' : 'head', x, y: rootY, length: Math.max(1, midY - rootY) });
      if (!has(HAIR + part.id + TIP))
        extra.push({ name: HAIR + part.id + TIP, parent: HAIR + part.id, x, y: midY, length: Math.max(1, part.top + part.height - midY) });
    }
    return bones.concat(extra);
  }

  function influenceNames(part, bones) {
    const id = (part.id || '').toLowerCase();
    const has = (name) => bones.some((b) => b.name === name);
    if (id.startsWith('prop_')) return ['hips'];
    if (id.startsWith('flutter_') && has(id)) return [id];
    if ((id === 'ear_l' || id === 'ear_r') && has(id)) return [id];
    if (id.includes('bust') && has('bust')) return ['bust', 'chest'];
    if (id === 'leg_front' && has('shin_swing')) return ['hips', 'thigh_front', 'shin_swing'];
    if (id.includes('eye') || id.includes('iride') || id.includes('lash') || id.includes('brow') || id.includes('nose') ||
        id.includes('mouth') || id === 'face' || id === 'head' || id.startsWith('ears'))
      return ['head'];
    if (id.includes('hair') || id.includes('headwear') || id === 'ears') return ['head', 'neck', 'chest'];
    if (id.includes('neck')) return ['neck', 'chest'];
    if (id.startsWith('coat')) return ['hips', 'spine', 'chest', 'neck', 'shoulder_l', 'shoulder_r'];
    if (id.includes('hand') || id.includes('arm')) {
      const side = part.left + part.width * 0.5 < bones[0].x ? 'l' : 'r';
      return ['shoulder_' + side, 'arm_' + side, 'hand_' + side, 'chest'];
    }
    if (id.includes('leg') || id.includes('foot') || id.includes('shoe'))
      return ['hips', 'leg_l', 'knee_l', 'foot_l', 'leg_r', 'knee_r', 'foot_r'];
    if (id.includes('bottom') || id.includes('skirt')) return ['hips', 'leg_l', 'leg_r', 'spine', 'skirt_c', 'skirt_l', 'skirt_r'];
    if (id.includes('top') || id.includes('object'))
      return ['hips', 'spine', 'chest', 'neck', 'shoulder_l', 'shoulder_r', 'hand_l', 'hand_r'];
    return ['hips', 'spine', 'chest', 'neck', 'head', 'leg_l', 'leg_r'];
  }

  function segmentDistance(px, py, ax, ay, bx, by) {
    const abx = bx - ax, aby = by - ay;
    const t = clamp01(((px - ax) * abx + (py - ay) * aby) / Math.max(0.0001, abx * abx + aby * aby));
    return Math.hypot(px - (ax + abx * t), py - (ay + aby * t));
  }

  // Returns [bone, weight, bone, weight] for a vertex at canvas position (x, y), y down.
  function weightFor(part, bones, x, y) {
    const find = (name) => bones.findIndex((b) => b.name === name);
    if (isHair(part.id)) {
      const hair = find(HAIR + part.id);
      const head = find(hair >= 0 && bones[hair].parent ? bones[hair].parent : 'head');
      const tip = find(HAIR + part.id + TIP);
      const root = part.top + part.height * HAIR_ROOT;
      const t = clamp01((y - root) / Math.max(1, part.top + part.height - root));
      if (hair >= 0 && head >= 0 && tip >= 0) {
        if (t < HAIR_TIP) { const u = smooth(t / HAIR_TIP); return [hair, u, head, 1 - u]; }
        const v = smooth((t - HAIR_TIP) / (1 - HAIR_TIP));
        return [tip, v, hair, 1 - v];
      }
      if (hair >= 0 && head >= 0) { const u = smooth(t); return [hair, u, head, 1 - u]; }
    }
    if (part.id === 'leg_front') {
      const thigh = find('thigh_front'), shin = find('shin_swing'), foot = find('foot_front');
      if (thigh >= 0 && shin >= 0 && foot >= 0) {
        const a = bones[thigh], k = bones[shin], f = bones[foot];
        const w = smooth((segmentDistance(x, y, a.x, a.y, k.x, k.y) - segmentDistance(x, y, k.x, k.y, f.x, f.y)) / 160 + 0.5);
        return [shin, w, thigh, 1 - w];
      }
    }
    if ((part.id || '').startsWith('swing_')) {
      const root = find(part.id), tip = find(part.id + TIP);
      if (root >= 0 && tip >= 0) {
        const r = bones[root], m = bones[tip];
        const reach = Math.hypot(r.x - m.x, r.y - m.y) + (m.length || 0);
        const s = smooth(Math.hypot(x - r.x, y - r.y) / Math.max(1, reach));
        return [tip, s, root, 1 - s];
      }
    }
    const names = influenceNames(part, bones);
    const candidates = [];
    bones.forEach((bone, index) => {
      if (names.includes(bone.name)) candidates.push({ index, distance: Math.hypot(x - bone.x, y - bone.y) });
    });
    candidates.sort((p, q) => p.distance - q.distance);
    if (candidates.length === 0) return [0, 1, 0, 0];
    const first = 1 / Math.max(4, candidates[0].distance);
    const second = candidates.length > 1 ? 1 / Math.max(4, candidates[1].distance) : 0;
    return [candidates[0].index, first / (first + second), candidates.length > 1 ? candidates[1].index : candidates[0].index, second / (first + second)];
  }

  // ---------------------------------------------------------------- build
  function buildRig(manifest, rigData, images) {
    if (!manifest || !manifest.canvas || !Array.isArray(manifest.parts)) throw new Error(T.badManifest);
    if (!rigData || !Array.isArray(rigData.bones) || rigData.bones.length === 0) throw new Error(T.badRig);
    const W = manifest.canvas.width, H = manifest.canvas.height;
    const parts = manifest.parts, expressions = manifest.expressions || [];
    const authored = new Map((rigData.layerMeshes || []).map((m) => [m.layerKey, m]));
    const ownBones = normalizeTips(parts, rigData.bones.map((b) => Object.assign({}, b)));
    const bones = authored.size ? ownBones : addHairBones(parts, ownBones);
    const indexOf = new Map(bones.map((b, i) => [b.name, i]));
    bones.forEach((b) => {
      b.parentIndex = b.parent && indexOf.has(b.parent) ? indexOf.get(b.parent) : -1;
      b.restX = b.x - W / 2; // canvas centre is the origin, y up
      b.restY = H / 2 - b.y;
    });
    bones.forEach((b) => {
      const p = b.parentIndex >= 0 ? bones[b.parentIndex] : null;
      b.localX = p ? b.restX - p.restX : b.restX;
      b.localY = p ? b.restY - p.restY : b.restY;
    });
    // parents before children
    const order = [];
    const placed = new Set();
    const place = (i) => {
      if (placed.has(i)) return;
      placed.add(i);
      if (bones[i].parentIndex >= 0) place(bones[i].parentIndex);
      order.push(i);
    };
    bones.forEach((_, i) => place(i));

    const mesh = rigData.mesh || {};
    const columns = Math.min(12, Math.max(2, mesh.columns || 5));
    const rows = Math.min(12, Math.max(2, mesh.rows || 5));
    const layerOrder = new Map((manifest.layerOrder || []).map((key, i) => [key, i]));
    const head = indexOf.has('head') ? indexOf.get('head') : 0;
    const drawables = [];

    parts.forEach((part, i) => {
      const count = columns * rows;
      const rest = new Float32Array(count * 2), uv = new Float32Array(count * 2);
      const boneIndex = new Uint16Array(count * 2), boneWeight = new Float32Array(count * 2);
      for (let row = 0; row < rows; row++)
        for (let column = 0; column < columns; column++) {
          const x = (part.width - 1) * column / (columns - 1);
          const y = (part.height - 1) * row / (rows - 1); // from the bottom of the part
          const canvasX = part.left + x, canvasY = part.top + part.height - y;
          const v = row * columns + column;
          rest[v * 2] = canvasX - W / 2; rest[v * 2 + 1] = H / 2 - canvasY;
          uv[v * 2] = x / part.width; uv[v * 2 + 1] = 1 - y / part.height;
          const w = weightFor(part, bones, canvasX, canvasY);
          boneIndex[v * 2] = w[0]; boneWeight[v * 2] = w[1];
          boneIndex[v * 2 + 1] = w[2]; boneWeight[v * 2 + 1] = w[3];
        }
      const indices = [];
      for (let row = 0; row < rows - 1; row++)
        for (let column = 0; column < columns - 1; column++) {
          const a = row * columns + column, b = a + 1, c = a + columns, d = c + 1;
          indices.push(a, c, b, b, c, d);
        }
      // Sprite Lab: skin weights saved by the web bone editor win over the automatic ones.
      const own = authored.get('part:' + part.id);
      if (own && own.vertices.length === count) {
        own.vertices.forEach((p, v) => {
          rest[v * 2] = p.x - W / 2; rest[v * 2 + 1] = H / 2 - p.y;
          uv[v * 2] = (p.x - part.left) / part.width; uv[v * 2 + 1] = (p.y - part.top) / part.height;
          for (let k = 0; k < 2; k++) {
            boneIndex[v * 2 + k] = p.boneIndices[k] === undefined ? p.boneIndices[0] : p.boneIndices[k];
            boneWeight[v * 2 + k] = p.weights[k] || 0;
          }
        });
        indices.length = 0;
        indices.push(...own.indices);
      }
      let role = null;
      if (part.id.startsWith('eyewhite') || part.id.startsWith('irides') || part.id.startsWith('eyelash')) role = 'openEye';
      if (part.id === 'mouth_open') role = 'mouthOpen';
      drawables.push({
        id: part.id, kind: 'part', role, rest, uv, boneIndex, boneWeight, indices: new Uint16Array(indices),
        order: layerOrder.has('part:' + part.id) ? layerOrder.get('part:' + part.id) : i,
        image: images.get(part.file), visible: true, alpha: 1, columns, rows,
      });
    });

    // Expression layers are plain quads that ride on the head bone.
    expressions.forEach((e, i) => {
      const x0 = e.left - W / 2, x1 = e.left + e.width - W / 2;
      const y0 = H / 2 - e.top, y1 = H / 2 - (e.top + e.height);
      let role = null;
      if (e.id === 'eye_open_original') role = 'openEye';
      else if (e.id.startsWith('eye_close')) role = 'closedEye';
      else if (e.id.startsWith('eye_smile')) role = 'smileEye';
      else if (e.id === 'mouth_open') role = 'mouthOpen';
      else if (e.id === 'mouth_close') role = 'mouthClosed';
      drawables.push({
        id: e.id, kind: 'expression', role,
        rest: new Float32Array([x0, y1, x1, y1, x0, y0, x1, y0]), uv: new Float32Array([0, 1, 1, 1, 0, 0, 1, 0]),
        boneIndex: new Uint16Array([head, head, head, head, head, head, head, head]),
        boneWeight: new Float32Array([1, 0, 1, 0, 1, 0, 1, 0]), indices: new Uint16Array([0, 2, 1, 1, 2, 3]),
        order: layerOrder.has('expression:' + e.id) ? layerOrder.get('expression:' + e.id) : 1000 + i,
        image: images.get(e.file), visible: true, alpha: 1, columns: 2, rows: 2, centerY: (y0 + y1) / 2,
      });
    });
    drawables.sort((p, q) => p.order - q.order);
    drawables.forEach((d) => { d.out = new Float32Array(d.rest.length); });

    const named = {};
    bones.forEach((b) => { named[b.name] = b; });
    // The same list the importer hands to the hair sway: per hair part, its root bone then its tip bone.
    const hair = [];
    parts.filter((p) => isHair(p.id)).forEach((p) => {
      if (named[HAIR + p.id]) hair.push(named[HAIR + p.id]);
      if (named[HAIR + p.id + TIP]) hair.push(named[HAIR + p.id + TIP]);
    });
    const swingRoots = bones.filter((b) => b.name.startsWith('swing_') && !b.name.endsWith(TIP));
    const roles = new Set(drawables.map((d) => d.role));
    return {
      W, H, bones, order, named, drawables, hair, swingRoots,
      swingTips: swingRoots.map((b) => named[b.name + TIP] || null),
      flutters: bones.filter((b) => b.name.startsWith('flutter_')),
      partCount: parts.length, exprCount: expressions.length,
      hasClosedEyes: roles.has('closedEye'), hasSmile: roles.has('smileEye'), hasMouth: roles.has('mouthOpen'),
      canWave: !!(named.arm_l || named.arm_r),
      anim: {
        nextEar: randomRange(1, 3), earStart: -10, earSide: 0, gesture: null, gestureStart: -10, gestureSide: 1, waveSide: -1,
        bustOffset: 0, bustVelocity: 0, nextBlink: randomRange(S.blinkInterval[0], S.blinkInterval[1]), blinkUntil: -1,
        smile: 0, smileTarget: 0, talk: false,
      },
    };
  }

  // ---------------------------------------------------------------- animation (ported from RiggingV2Avatar.cs / RiggingV1Avatar.cs)
  function playGesture(rig, id, now) {
    const a = rig.anim, n = rig.named;
    a.gesture = id; a.gestureStart = now; a.gestureSide = random() < 0.5 ? -1 : 1;
    if (id === 'laugh') a.nextEar = now + 0.15;
    if (id === 'wave') {
      // wave with the arm whose hand is higher (or the only arm there is)
      if (n.arm_l && n.arm_r && n.hand_l && n.hand_r) a.waveSide = n.hand_l.restY >= n.hand_r.restY ? -1 : 1;
      else a.waveSide = n.arm_l ? -1 : 1;
    }
  }

  function animate(rig, t, dt) {
    const n = rig.named, a = rig.anim;
    for (const b of rig.bones) { b.px = b.localX; b.py = b.localY; b.rot = 0; b.sx = 1; b.sy = 1; }
    const follow = 1 - Math.exp(-6 * dt);
    a.lookX = (a.lookX || 0) + (player.lookX - (a.lookX || 0)) * follow;
    a.lookY = (a.lookY || 0) + (player.lookY - (a.lookY || 0)) * follow;

    if (S.idleOn) {
      rig.hair.forEach((b, i) => { b.rot += Math.sin(t * S.hairSpeed + i * 0.73) * S.hairSway / (1 + i * 0.12); });

      const phase = t * S.idleSpeed;
      const sway = Math.sin(phase) * S.bodySway;
      const breath = (Math.sin(phase * 1.7 - 0.8) + 1) * 0.5;
      const standing = n.hips && n.leg_l && n.leg_r;
      // weight shift: the hips slide slowly to one side and tilt (that side's hip rises), each leg turns so its foot
      // stays where it was, and the upper body gives back half of the slide (spine leans in, chest straightens again)
      const weight = standing ? Math.sin(phase * 0.45 + 0.9) : 0;
      const hipShift = weight * S.hipShift;
      const slide = weight * S.hipSlide * PPU;
      if (standing) { n.hips.rot += hipShift; n.hips.px += slide; }
      const lean = standing && n.spine && n.head
        ? Math.atan2(slide * 0.5, Math.max(1, n.head.restY - n.spine.restY)) * 180 / Math.PI : 0;
      if (n.spine) { n.spine.rot += sway * 0.45 - hipShift + lean; n.spine.py += (breath - 0.5) * 2 * S.bodyBob * PPU; }
      if (n.chest) { n.chest.rot += sway - lean; n.chest.sx += S.breathing * breath * 0.35; n.chest.sy += S.breathing * breath; }
      if (n.neck) n.neck.rot += -sway * 0.55;
      if (n.head) n.head.rot += -Math.sin(phase + 0.35) * S.headFollow;
      // Sprite Lab: the head leans a little toward the pointer.
      if (n.head) n.head.rot -= a.lookX * 2.5;
      if (n.neck) n.neck.rot -= a.lookX * 0.8;
      const skirt = Math.sin(phase * 0.92 + 1.1);
      if (n.skirt_c) n.skirt_c.rot += skirt * 0.55;
      if (n.skirt_l) n.skirt_l.rot += skirt * 0.85;
      if (n.skirt_r) n.skirt_r.rot += -skirt * 0.85;
      const step = Math.sin(phase * 0.72 + 0.2) * S.legStep;
      // how far a leg has to turn, and by how much it has to stretch (about 1 %), so that its foot stays exactly on
      // its rest spot while the hip joint moves
      const plant = (leg, foot) => {
        const end = foot || n['knee_' + leg.name.slice(-1)];
        if (!standing || !end) return 0;
        const radians = hipShift * Math.PI / 180, ox = leg.restX - n.hips.restX, oy = leg.restY - n.hips.restY;
        const jx = n.hips.restX + slide + ox * Math.cos(radians) - oy * Math.sin(radians);
        const jy = n.hips.restY + ox * Math.sin(radians) + oy * Math.cos(radians);
        const vx = end.restX - leg.restX, vy = end.restY - leg.restY, ux = end.restX - jx, uy = end.restY - jy;
        const stretch = Math.hypot(ux, uy) / Math.max(0.001, Math.hypot(vx, vy));
        leg.sx *= stretch; leg.sy *= stretch;
        return Math.atan2(vx * uy - vy * ux, vx * ux + vy * uy) * 180 / Math.PI;
      };
      const plantL = n.leg_l ? plant(n.leg_l, n.foot_l) : 0, plantR = n.leg_r ? plant(n.leg_r, n.foot_r) : 0;
      if (n.leg_l) n.leg_l.rot += step + plantL - hipShift;
      if (n.leg_r) n.leg_r.rot += -step + plantR - hipShift;
      if (n.foot_l) n.foot_l.rot -= plantL;
      if (n.foot_r) n.foot_r.rot -= plantR;

      // ears: now and then one (or both) flicks outward and springs back
      if (n.ear_l || n.ear_r) {
        if (t >= a.nextEar) {
          a.earStart = t; a.earSide = Math.floor(random() * 3);
          a.nextEar = t + randomRange(S.earInterval[0], S.earInterval[1]);
        }
        const e = t - a.earStart;
        let flick = e < 0.07 ? e / 0.07 : Math.exp(-(e - 0.07) * 9) * Math.cos((e - 0.07) * 22);
        if (e < 0 || e > 0.6) flick = 0;
        if (n.ear_l) n.ear_l.rot += a.earSide !== 2 ? flick * S.earTwitch : 0;
        if (n.ear_r) n.ear_r.rot += a.earSide !== 1 ? -flick * S.earTwitch : 0;
      }

      // gestures sit on top of the idle motion
      let chestOffset = 0, waveWeight = 0, wavePhase = 0;
      if (a.gesture) {
        const g = t - a.gestureStart, k = S.gestureScale, side = a.gestureSide;
        if (a.gesture === 'wave') {
          if (g > S.waveDuration) a.gesture = null;
          else {
            waveWeight = smooth(g / 0.3) * (1 - smooth((g - (S.waveDuration - 0.45)) / 0.45)) * k;
            wavePhase = g * S.waveHz * Math.PI * 2;
          }
        } else if (a.gesture === 'nod') {
          if (g > 0.9) a.gesture = null;
          else {
            let dip = g < 0.45 ? Math.sin(Math.PI * g / 0.45) : 0.55 * Math.sin(Math.PI * clamp01((g - 0.45) / 0.4));
            dip = Math.max(0, dip) * k;
            if (n.head) { n.head.py += -0.12 * dip * PPU; n.head.sy *= 1 - 0.03 * dip; n.head.rot += 1.2 * dip * side; }
            if (n.chest) { chestOffset = -0.025 * dip * PPU; n.chest.py += chestOffset; }
          }
        } else if (a.gesture === 'tilt') {
          if (g > 1.8) a.gesture = null;
          else {
            const w = smooth(g / 0.3) * (1 - smooth((g - 1.3) / 0.5)) * k;
            if (n.head) n.head.rot += 9 * w * side;
            if (n.neck) n.neck.rot += 2.5 * w * side;
          }
        } else if (a.gesture === 'laugh') {
          if (g > 1) a.gesture = null;
          else {
            const env = 1 - g;
            const bounce = Math.abs(Math.sin(g * Math.PI * 3.5)) * env * env * k;
            if (n.chest) { chestOffset = 0.11 * bounce * PPU; n.chest.py += chestOffset; }
            if (n.head) { n.head.py += 0.035 * bounce * PPU; n.head.rot += 1.5 * bounce * side; }
          }
        } else a.gesture = null;
      }

      // bust: follows the breath a little late on a spring
      if (n.bust && S.bustBounce > 0) {
        const step2 = Math.min(dt, 0.05);
        const lagged = (Math.sin(phase * 1.7 - 1.5) + 1) * 0.5;
        const target = (lagged - 0.5) * 2 * S.bustBounce * PPU - chestOffset * 0.8;
        a.bustVelocity += (target - a.bustOffset) * 90 * step2;
        a.bustVelocity *= Math.exp(-7 * step2);
        a.bustOffset += a.bustVelocity * step2;
        n.bust.py += a.bustOffset / Math.max(0.0001, n.chest ? n.chest.sy : 1);
      }

      // tails and ribbons: the root swings slowly, the tip follows later and bends further
      const swingTime = t * S.propSwingSpeed;
      rig.swingRoots.forEach((root, i) => {
        root.rot += Math.sin(swingTime + i * 1.9) * S.propSwing;
        if (rig.swingTips[i]) rig.swingTips[i].rot += Math.sin(swingTime + i * 1.9 - 0.9) * S.propSwing * 1.4;
      });

      // floating butterflies: drift around their spot and flap in bursts
      rig.flutters.forEach((f, i) => {
        const s = i * 2.37, drift = S.flutterDrift * 0.7 * PPU;
        f.px += (Math.sin(t * 0.53 + s) + 0.4 * Math.sin(t * 1.31 + s * 1.7)) * drift;
        f.py += (Math.sin(t * 0.71 + s * 1.3) + 0.3 * Math.sin(t * 1.67 + s)) * drift;
        const burst = clamp01((Math.sin(t * 0.47 + s * 1.9) + 0.15) * 1.6);
        const beat = (1 - Math.cos(t * Math.PI * 2 * S.flutterFlapHz + s)) * 0.5;
        f.sx = 1 - S.flutterFlapDepth * burst * beat;
        f.rot = Math.sin(t * 0.9 + s) * 6;
      });
      if (n.shin_swing) n.shin_swing.rot += Math.sin(phase * 0.55 + 0.4) * S.shinSwing;

      // arms: shoulders lift with the breath, arms trail the body, hands trail the arms
      if (S.armSway > 0 || waveWeight > 0) {
        const shoulder = S.armSway > 0 ? (breath - 0.5) * S.armSway * 0.5 : 0;
        const arm = S.armSway > 0 ? Math.sin(phase - 0.6) * S.armSway : 0;
        const hand = S.armSway > 0 ? Math.sin(phase * 1.3 - 1.4) * S.armSway * 1.2 : 0;
        const waveArm = Math.sin(wavePhase) * S.waveDegrees * waveWeight;
        const waveHand = Math.sin(wavePhase - 0.9) * S.waveDegrees * 0.6 * waveWeight;
        const waveShoulder = S.waveDegrees * 0.12 * waveWeight;
        const left = a.waveSide < 0;
        if (n.shoulder_l) n.shoulder_l.rot += shoulder + (left ? -waveShoulder : 0);
        if (n.shoulder_r) n.shoulder_r.rot += -shoulder + (left ? 0 : waveShoulder);
        if (n.arm_l) n.arm_l.rot += arm + (left ? waveArm : 0);
        if (n.arm_r) n.arm_r.rot += arm * 0.8 + (left ? 0 : waveArm);
        if (n.hand_l) n.hand_l.rot += hand + (left ? waveHand : 0);
        if (n.hand_r) n.hand_r.rot += -hand + (left ? 0 : waveHand);
      }
    }

    // world and skin matrices
    for (const i of rig.order) {
      const b = rig.bones[i];
      const local = trs(b.px, b.py, b.rot, b.sx, b.sy);
      b.world = b.parentIndex >= 0 ? mul(rig.bones[b.parentIndex].world, local) : local;
      b.skin = mul(b.world, [1, 0, 0, 1, -b.restX, -b.restY]);
    }

    // eyes and mouth
    if (S.autoBlink && rig.hasClosedEyes && t >= a.nextBlink) {
      a.blinkUntil = t + S.blinkDuration;
      a.nextBlink = a.blinkUntil + randomRange(S.blinkInterval[0], S.blinkInterval[1]);
    }
    const open = t < a.blinkUntil ? 0 : 1;
    a.smile += (a.smileTarget - a.smile) * Math.min(1, dt * 12);
    if (dt === 0) a.smile = a.smileTarget;
    const smile = rig.hasSmile ? a.smile : 0;
    const mouth = a.talk ? smooth((Math.sin(t * 7) + 1) * 0.5) : 0;
    for (const d of rig.drawables) {
      if (d.role === 'openEye') d.alpha = open * (1 - smile);
      else if (d.role === 'closedEye') d.alpha = (1 - open) * (1 - smile);
      else if (d.role === 'smileEye') d.alpha = smile;
      else if (d.role === 'mouthOpen') { d.alpha = mouth; d.squash = lerp(0.35, 1, mouth); }
      else if (d.role === 'mouthClosed') d.alpha = 1 - mouth;
    }

    // skin every layer
    for (const d of rig.drawables) {
      const squash = d.kind === 'expression' && d.squash !== undefined ? d.squash : 1;
      // Sprite Lab: irises slide a few pixels inside the eye white, scaled by the iris so they stay inside.
      const gaze = d.kind === 'part' && d.id.startsWith('irides') && d.image ? d.image.width * 0.1 : 0;
      for (let v = 0; v < d.rest.length / 2; v++) {
        const x = d.rest[v * 2] + a.lookX * gaze;
        const y = (squash === 1 ? d.rest[v * 2 + 1] : d.centerY + (d.rest[v * 2 + 1] - d.centerY) * squash) - a.lookY * gaze * 0.5;
        const m0 = rig.bones[d.boneIndex[v * 2]].skin, w0 = d.boneWeight[v * 2];
        const m1 = rig.bones[d.boneIndex[v * 2 + 1]].skin, w1 = d.boneWeight[v * 2 + 1];
        d.out[v * 2] = w0 * (m0[0] * x + m0[2] * y + m0[4]) + w1 * (m1[0] * x + m1[2] * y + m1[4]);
        d.out[v * 2 + 1] = w0 * (m0[1] * x + m0[3] * y + m0[5]) + w1 * (m1[1] * x + m1[3] * y + m1[5]);
      }
    }
  }

  // ---------------------------------------------------------------- rendering
  const stage = $('stage'), canvas = $('gl'), overlay = $('overlay');
  const gl = canvas.getContext('webgl', { alpha: true, premultipliedAlpha: true, antialias: true });
  const ctx = overlay.getContext('2d');
  const statusBox = $('status');
  function setStatus(text, isError) { statusBox.textContent = text || ''; statusBox.classList.toggle('error', !!isError); }
  if (!gl) setStatus('WebGL is not available in this browser.', true);

  let program = null, positionBuffer = null, uvBuffer = null, indexBuffer = null, locations = null;
  function initGL() {
    const compile = (type, source) => {
      const shader = gl.createShader(type);
      gl.shaderSource(shader, source);
      gl.compileShader(shader);
      if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(shader));
      return shader;
    };
    program = gl.createProgram();
    gl.attachShader(program, compile(gl.VERTEX_SHADER,
      'attribute vec2 aPos; attribute vec2 aUv; uniform vec2 uScale; uniform vec2 uOffset; varying vec2 vUv;' +
      'void main() { vUv = aUv; gl_Position = vec4(aPos * uScale + uOffset, 0.0, 1.0); }'));
    gl.attachShader(program, compile(gl.FRAGMENT_SHADER,
      'precision mediump float; uniform sampler2D uTex; uniform float uAlpha; varying vec2 vUv;' +
      'void main() { gl_FragColor = texture2D(uTex, vUv) * uAlpha; }'));
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(program));
    locations = {
      pos: gl.getAttribLocation(program, 'aPos'), uv: gl.getAttribLocation(program, 'aUv'),
      scale: gl.getUniformLocation(program, 'uScale'), offset: gl.getUniformLocation(program, 'uOffset'),
      alpha: gl.getUniformLocation(program, 'uAlpha'),
    };
    positionBuffer = gl.createBuffer(); uvBuffer = gl.createBuffer(); indexBuffer = gl.createBuffer();
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); // textures are uploaded premultiplied
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);
  }
  if (gl) initGL();

  function makeTexture(image) {
    const limit = gl.getParameter(gl.MAX_TEXTURE_SIZE);
    let source = image;
    if (image.naturalWidth > limit || image.naturalHeight > limit) {
      const k = limit / Math.max(image.naturalWidth, image.naturalHeight);
      source = document.createElement('canvas');
      source.width = Math.max(1, Math.floor(image.naturalWidth * k));
      source.height = Math.max(1, Math.floor(image.naturalHeight * k));
      source.getContext('2d').drawImage(image, 0, 0, source.width, source.height);
    }
    const texture = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, texture);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, source);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    return texture;
  }

  let rig = null;
  const view = { zoom: 1, panX: 0, panY: 0, fit: 1, width: 1, height: 1, ratio: 1 };
  const show = { bones: false, mesh: false };

  function resize() {
    view.ratio = window.devicePixelRatio || 1;
    view.width = Math.max(1, stage.clientWidth);
    view.height = Math.max(1, stage.clientHeight);
    for (const c of [canvas, overlay]) {
      c.width = Math.round(view.width * view.ratio);
      c.height = Math.round(view.height * view.ratio);
    }
    if (rig) view.fit = Math.min(view.width / rig.W, view.height / rig.H) * 0.94;
  }
  new ResizeObserver(resize).observe(stage);

  function fitView() { view.zoom = 1; view.panX = 0; view.panY = 0; resize(); }
  // rig space (y up, canvas centre origin) → CSS pixels on the stage
  const toScreenX = (x) => view.width / 2 + view.panX + x * view.fit * view.zoom;
  const toScreenY = (y) => view.height / 2 + view.panY - y * view.fit * view.zoom;

  function draw() {
    if (!gl) return;
    gl.viewport(0, 0, canvas.width, canvas.height);
    gl.clearColor(0, 0, 0, 0);
    gl.clear(gl.COLOR_BUFFER_BIT);
    ctx.setTransform(view.ratio, 0, 0, view.ratio, 0, 0);
    ctx.clearRect(0, 0, view.width, view.height);
    if (!rig) return;

    const scale = view.fit * view.zoom;
    gl.useProgram(program);
    gl.uniform2f(locations.scale, scale * 2 / view.width, scale * 2 / view.height);
    gl.uniform2f(locations.offset, view.panX * 2 / view.width, -view.panY * 2 / view.height);
    gl.enableVertexAttribArray(locations.pos);
    gl.enableVertexAttribArray(locations.uv);
    for (const d of rig.drawables) {
      if (!d.visible || d.alpha < 0.001 || !d.texture) continue;
      gl.bindBuffer(gl.ARRAY_BUFFER, positionBuffer);
      gl.bufferData(gl.ARRAY_BUFFER, d.out, gl.DYNAMIC_DRAW);
      gl.vertexAttribPointer(locations.pos, 2, gl.FLOAT, false, 0, 0);
      gl.bindBuffer(gl.ARRAY_BUFFER, uvBuffer);
      gl.bufferData(gl.ARRAY_BUFFER, d.uv, gl.DYNAMIC_DRAW);
      gl.vertexAttribPointer(locations.uv, 2, gl.FLOAT, false, 0, 0);
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, indexBuffer);
      gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, d.indices, gl.DYNAMIC_DRAW);
      gl.bindTexture(gl.TEXTURE_2D, d.texture);
      gl.uniform1f(locations.alpha, d.alpha);
      gl.drawElements(gl.TRIANGLES, d.indices.length, gl.UNSIGNED_SHORT, 0);
    }

    if (show.mesh) {
      ctx.lineWidth = 1;
      ctx.strokeStyle = 'rgba(63, 182, 201, 0.55)';
      ctx.beginPath();
      for (const d of rig.drawables) {
        if (!d.visible || d.alpha < 0.001 || d.kind !== 'part') continue;
        const at = (v) => [toScreenX(d.out[v * 2]), toScreenY(d.out[v * 2 + 1])];
        for (let row = 0; row < d.rows; row++)
          for (let column = 0; column < d.columns; column++) {
            const v = row * d.columns + column, p = at(v);
            if (column + 1 < d.columns) { const q = at(v + 1); ctx.moveTo(p[0], p[1]); ctx.lineTo(q[0], q[1]); }
            if (row + 1 < d.rows) { const q = at(v + d.columns); ctx.moveTo(p[0], p[1]); ctx.lineTo(q[0], q[1]); }
          }
      }
      ctx.stroke();
    }
    if (show.bones) {
      ctx.lineWidth = 2;
      ctx.strokeStyle = 'rgba(255, 214, 102, 0.9)';
      ctx.beginPath();
      for (const b of rig.bones) {
        if (b.parentIndex < 0) continue;
        const p = rig.bones[b.parentIndex].world;
        ctx.moveTo(toScreenX(p[4]), toScreenY(p[5]));
        ctx.lineTo(toScreenX(b.world[4]), toScreenY(b.world[5]));
      }
      ctx.stroke();
      ctx.font = '11px system-ui, sans-serif';
      for (const b of rig.bones) {
        const x = toScreenX(b.world[4]), y = toScreenY(b.world[5]);
        ctx.fillStyle = '#ffd666';
        ctx.beginPath(); ctx.arc(x, y, 3.5, 0, Math.PI * 2); ctx.fill();
        ctx.strokeStyle = 'rgba(0, 0, 0, 0.75)'; ctx.lineWidth = 3;
        ctx.strokeText(b.name, x + 6, y - 5);
        ctx.fillStyle = '#fff';
        ctx.fillText(b.name, x + 6, y - 5);
      }
    }
  }

  // ---------------------------------------------------------------- loop
  const frozenTime = query.has('t') ? +query.get('t') : null;
  let startMs = performance.now(), lastTime = 0;
  let pausedAt = 0;
  function frame(nowMs) {
    if (player.paused) { pausedAt = pausedAt || nowMs; requestAnimationFrame(frame); return; }
    if (pausedAt) { startMs += nowMs - pausedAt; pausedAt = 0; }
    if (rig) {
      const t = frozenTime !== null ? frozenTime : (nowMs - startMs) / 1000;
      const dt = frozenTime !== null ? 0 : Math.min(0.1, Math.max(0, t - lastTime));
      lastTime = t;
      animate(rig, t, dt);
    }
    draw();
    requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);
  const currentTime = () => (frozenTime !== null ? frozenTime : (performance.now() - startMs) / 1000);

  // ---------------------------------------------------------------- loading
  function imageFromUrl(url, revoke) {
    return new Promise((resolve, reject) => {
      const image = new Image();
      image.crossOrigin = 'anonymous';
      image.onload = () => { if (revoke) URL.revokeObjectURL(url); resolve(image); };
      image.onerror = () => { if (revoke) URL.revokeObjectURL(url); reject(new Error(T.loadFailed + url)); };
      image.src = url;
    });
  }

  // readText(path) and readImage(path) read one file of the rig folder
  // Loading overlay: the name of what is being read and a bar that fills as its files arrive.
  function showLoading(label, done, total) {
    player.done = done || 0; player.total = total || 0;
    $('loading').hidden = false;
    $('empty').style.visibility = 'hidden'; // the drop hint would show through the dimmed stage
    $('loadingName').textContent = label ? T.loading.replace('…', '') + ' · ' + label : T.loading;
    $('loadingCount').textContent = total ? done + ' / ' + total : '';
    $('loadingBar').style.width = total ? (100 * done / total).toFixed(1) + '%' : '0';
  }
  function hideLoading() { $('loading').hidden = true; $('empty').style.visibility = ''; }

  let loadToken = 0; // a newer load makes an older one that is still reading give up
  async function loadRig(readText, readImage, label) {
    const token = ++loadToken;
    setStatus('');
    showLoading(label);
    try {
      const manifest = JSON.parse((await readText('manifest.json')).replace(/^﻿/, ''));
      const rigData = JSON.parse((await readText('rig-v2.json')).replace(/^﻿/, ''));
      const records = (manifest.parts || []).concat(manifest.expressions || []);
      const images = new Map();
      let done = 0;
      showLoading(label, done, records.length);
      await Promise.all(records.map(async (record) => {
        images.set(record.file, await readImage(record.file));
        if (token === loadToken) showLoading(label, ++done, records.length);
      }));
      if (token !== loadToken) return;
      const built = buildRig(manifest, rigData, images);
      if (rig) rig.drawables.forEach((d) => { if (d.texture) gl.deleteTexture(d.texture); });
      built.drawables.forEach((d) => { d.texture = d.image ? makeTexture(d.image) : null; });
      rig = built;
      startMs = performance.now(); lastTime = 0;
      fitView();
      $('empty').style.display = 'none';
      $('info').textContent = (label ? label + ' · ' : '') + T.info(rig);
      buildPartList();
      refreshButtons();
      applyQueryState();
      hideLoading();
      window.rigViewerReady = true;
      player.ready = true;
    } catch (error) {
      console.error(error);
      player.error = error.message || String(error);
      if (token === loadToken) { hideLoading(); setStatus(error.message || String(error), true); }
    }
  }

  // Templates: rigs listed in templates/index.json next to this page ([{ id, name: {en, ko}, settings }]).
  function markTemplate(id) {
    document.querySelectorAll('#templates button').forEach((b) => b.classList.toggle('on', b.dataset.template === id));
  }
  function loadTemplate(template) {
    templateSettings = template.settings || null;
    setSliders(templateSettings);
    markTemplate(template.id);
    return loadFromUrl('templates/' + template.id, (template.name && (template.name[lang] || template.name.en)) || template.id);
  }
  function showTemplates(list) {
    const box = $('templates');
    for (const template of list) {
      const button = document.createElement('button');
      button.dataset.template = template.id;
      button.textContent = (template.name && (template.name[lang] || template.name.en)) || template.id;
      button.addEventListener('click', () => loadTemplate(template));
      box.append(button);
    }
    $('templatesBox').hidden = list.length === 0;
  }

  // files: Map of relative path → Blob. The rig may sit in a sub-folder; take the shallowest manifest.json.
  function loadFromFiles(files, label) {
    templateSettings = null; markTemplate(null);
    const roots = [...files.keys()].filter((p) => /(^|\/)manifest\.json$/.test(p))
      .map((p) => p.slice(0, p.length - 'manifest.json'.length))
      .filter((root) => files.has(root + 'rig-v2.json'))
      .sort((p, q) => p.length - q.length);
    if (roots.length === 0) { hideLoading(); setStatus(T.noManifest, true); return; }
    const root = roots[0];
    const blob = (path) => {
      const found = files.get(root + path);
      if (!found) throw new Error(T.missingFile + path);
      return found;
    };
    return loadRig(async (path) => blob(path).text(),
      async (path) => imageFromUrl(URL.createObjectURL(blob(path)), true),
      label || root.replace(/\/$/, '').split('/').pop());
  }

  function loadFromUrl(base, label) {
    if (!base.endsWith('/')) base += '/';
    return loadRig(async (path) => {
      const response = await fetch(base + path);
      if (!response.ok) throw new Error(T.loadFailed + base + path);
      return response.text();
    }, (path) => imageFromUrl(base + path, false), label || base.replace(/\/$/, '').split('/').pop());
  }

  // Minimal ZIP reader (stored and deflated entries).
  async function unzip(file) {
    const buffer = await file.arrayBuffer();
    const data = new DataView(buffer);
    let end = buffer.byteLength - 22;
    while (end >= 0 && data.getUint32(end, true) !== 0x06054b50) end--;
    if (end < 0) throw new Error(T.loadFailed + file.name);
    const count = data.getUint16(end + 10, true);
    let offset = data.getUint32(end + 16, true);
    const decoder = new TextDecoder();
    const files = new Map();
    for (let i = 0; i < count && data.getUint32(offset, true) === 0x02014b50; i++) {
      const method = data.getUint16(offset + 10, true), size = data.getUint32(offset + 20, true);
      const nameLength = data.getUint16(offset + 28, true), extraLength = data.getUint16(offset + 30, true);
      const commentLength = data.getUint16(offset + 32, true), local = data.getUint32(offset + 42, true);
      const name = decoder.decode(new Uint8Array(buffer, offset + 46, nameLength)).replace(/\\/g, '/');
      offset += 46 + nameLength + extraLength + commentLength;
      if (name.endsWith('/')) continue;
      const start = local + 30 + data.getUint16(local + 26, true) + data.getUint16(local + 28, true);
      const bytes = new Uint8Array(buffer, start, size);
      if (method === 0) files.set(name, new Blob([bytes]));
      else if (method === 8 && typeof DecompressionStream === 'function')
        files.set(name, await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('deflate-raw'))).blob());
      else throw new Error(T.zipMethod);
    }
    return files;
  }

  async function openZip(file) {
    setStatus('');
    showLoading(file.name);
    try { await loadFromFiles(await unzip(file), file.name.replace(/\.zip$/i, '')); }
    catch (error) { console.error(error); hideLoading(); setStatus(error.message || String(error), true); }
  }

  function readEntry(entry, path, files) {
    if (entry.isFile)
      return new Promise((resolve) => entry.file((file) => { files.set(path + entry.name, file); resolve(); }, resolve));
    const reader = entry.createReader();
    const readAll = () => new Promise((resolve) => reader.readEntries(async (entries) => {
      if (entries.length === 0) { resolve(); return; }
      await Promise.all(entries.map((child) => readEntry(child, path + entry.name + '/', files)));
      resolve(readAll());
    }, resolve));
    return readAll();
  }

  $('pickFolder').addEventListener('change', (event) => {
    const files = new Map();
    for (const file of event.target.files) files.set(file.webkitRelativePath || file.name, file);
    if (files.size) loadFromFiles(files);
    event.target.value = '';
  });
  $('pickZip').addEventListener('change', (event) => {
    if (event.target.files[0]) openZip(event.target.files[0]);
    event.target.value = '';
  });
  stage.addEventListener('dragover', (event) => { event.preventDefault(); stage.classList.add('drag'); });
  stage.addEventListener('dragleave', () => stage.classList.remove('drag'));
  stage.addEventListener('drop', async (event) => {
    event.preventDefault();
    stage.classList.remove('drag');
    const items = [...event.dataTransfer.items].filter((item) => item.kind === 'file');
    const zip = [...event.dataTransfer.files].find((file) => /\.zip$/i.test(file.name));
    if (zip) { openZip(zip); return; }
    const entries = items.map((item) => (item.webkitGetAsEntry ? item.webkitGetAsEntry() : null)).filter(Boolean);
    const files = new Map();
    if (entries.length) await Promise.all(entries.map((entry) => readEntry(entry, '', files)));
    else for (const file of event.dataTransfer.files) files.set(file.name, file);
    if (files.size) loadFromFiles(files);
  });

  // ---------------------------------------------------------------- panel
  function buildPartList() {
    const box = $('parts');
    box.textContent = '';
    for (const d of rig.drawables) {
      const label = document.createElement('label');
      label.className = 'check' + (d.kind === 'expression' ? ' expr' : '');
      const input = document.createElement('input');
      input.type = 'checkbox'; input.checked = d.visible;
      input.addEventListener('change', () => { d.visible = input.checked; });
      const name = document.createElement('span');
      name.textContent = d.id;
      label.append(input, name);
      box.append(label);
      d.checkbox = input;
    }
  }
  const setAllParts = (value) => { if (rig) rig.drawables.forEach((d) => { d.visible = value; d.checkbox.checked = value; }); };
  $('partsAll').addEventListener('click', () => setAllParts(true));
  $('partsNone').addEventListener('click', () => setAllParts(false));

  function refreshButtons() {
    const lacks = [];
    $('smile').disabled = !rig.hasSmile; if (!rig.hasSmile) lacks.push(T.noSmile);
    $('talk').disabled = !rig.hasMouth; if (!rig.hasMouth) lacks.push(T.noMouth);
    $('blinkNow').disabled = !rig.hasClosedEyes;
    $('smile').classList.remove('on'); $('talk').classList.remove('on');
    $('faceHint').textContent = !rig.hasClosedEyes ? T.noClosedEyes : (lacks.length ? T.lacks + lacks.join(', ') : '');
  }
  document.querySelectorAll('[data-gesture]').forEach((button) => button.addEventListener('click', () => {
    if (rig) playGesture(rig, button.dataset.gesture, currentTime());
  }));
  $('blinkNow').addEventListener('click', () => { if (rig) rig.anim.blinkUntil = currentTime() + S.blinkDuration; });
  $('smile').addEventListener('click', () => {
    if (!rig) return;
    rig.anim.smileTarget = rig.anim.smileTarget ? 0 : 1;
    $('smile').classList.toggle('on', !!rig.anim.smileTarget);
  });
  $('talk').addEventListener('click', () => {
    if (!rig) return;
    rig.anim.talk = !rig.anim.talk;
    $('talk').classList.toggle('on', rig.anim.talk);
  });
  $('autoBlink').addEventListener('change', (event) => { S.autoBlink = event.target.checked; });
  $('idleOn').addEventListener('change', (event) => { S.idleOn = event.target.checked; });
  $('showBones').addEventListener('change', (event) => { show.bones = event.target.checked; });
  $('showMesh').addEventListener('change', (event) => { show.mesh = event.target.checked; });
  $('fit').addEventListener('click', fitView);
  document.querySelectorAll('[data-bg]').forEach((button) => button.addEventListener('click', () => {
    stage.className = 'bg-' + button.dataset.bg;
    document.querySelectorAll('[data-bg]').forEach((other) => other.classList.toggle('on', other === button));
  }));

  // zoom about the cursor, drag to pan
  stage.addEventListener('wheel', (event) => {
    event.preventDefault();
    const box = stage.getBoundingClientRect();
    const x = event.clientX - box.left - view.width / 2, y = event.clientY - box.top - view.height / 2;
    const next = Math.min(12, Math.max(0.2, view.zoom * Math.exp(-event.deltaY * 0.0015)));
    const k = next / view.zoom;
    view.panX = x - (x - view.panX) * k;
    view.panY = y - (y - view.panY) * k;
    view.zoom = next;
  }, { passive: false });
  let dragging = null;
  stage.addEventListener('pointerdown', (event) => {
    dragging = { x: event.clientX, y: event.clientY, panX: view.panX, panY: view.panY };
    stage.setPointerCapture(event.pointerId);
  });
  stage.addEventListener('pointermove', (event) => {
    if (hosted && event.pointerType === 'mouse') {
      const box = stage.getBoundingClientRect();
      player.look((event.clientX - box.left) / box.width * 2 - 1, (event.clientY - box.top) / box.height * 2 - 0.6);
    }
    if (!dragging) return;
    view.panX = dragging.panX + event.clientX - dragging.x;
    view.panY = dragging.panY + event.clientY - dragging.y;
  });
  stage.addEventListener('pointerup', () => { dragging = null; });
  stage.addEventListener('dblclick', fitView);

  // ---------------------------------------------------------------- start-up
  // ?rig=<folder url> or ?zip=<zip url> loads a hosted rig; without them the first template is shown (?template=<id> picks one).
  // ?t=<seconds> freezes time (for screenshots); ?gesture=nod&gt=0.2, ?smile=1, ?blink=1, ?talk=1,
  // ?bones=1, ?mesh=1, ?bg=dark set the matching state.
  function applyQueryState() {
    if (query.has('gesture')) { playGesture(rig, query.get('gesture'), currentTime() - (+query.get('gt') || 0)); }
    if (query.get('smile') === '1' && rig.hasSmile) { rig.anim.smileTarget = 1; rig.anim.smile = 1; $('smile').classList.add('on'); }
    if (query.get('blink') === '1') rig.anim.blinkUntil = Infinity;
    if (query.get('talk') === '1' && rig.hasMouth) { rig.anim.talk = true; $('talk').classList.add('on'); }
    for (const key in sliderInputs)
      if (query.has(key)) { sliderInputs[key].input.value = query.get(key); S[key] = +sliderInputs[key].input.value; sliderInputs[key].show(); }
  }
  if (query.get('bones') === '1') { show.bones = true; $('showBones').checked = true; }
  if (query.get('mesh') === '1') { show.mesh = true; $('showMesh').checked = true; }
  if (query.has('bg')) { const button = document.querySelector('[data-bg="' + query.get('bg') + '"]'); if (button) button.click(); }
  resize();
  if (hosted) { templateSettings = hosted.settings || null; setSliders(templateSettings); loadFromUrl(hosted.url, hosted.label); }
  else if (query.has('rig')) loadFromUrl(query.get('rig'));
  else if (query.has('zip')) {
    const url = query.get('zip');
    showLoading(url.split('/').pop());
    fetch(url).then((r) => { if (!r.ok) throw new Error(T.loadFailed + url); return r.blob(); })
      .then((blob) => openZip(new File([blob], url.split('/').pop() || 'rig.zip')))
      .catch((error) => { hideLoading(); setStatus(error.message || String(error), true); });
  }
  if (!hosted && location.protocol.startsWith('http'))
    fetch('templates/index.json').then((r) => (r.ok ? r.json() : [])).then((list) => {
      if (!Array.isArray(list) || list.length === 0) return;
      showTemplates(list);
      if (query.has('rig') || query.has('zip')) return;
      loadTemplate(list.find((t) => t.id === query.get('template')) || list[0]);
    }).catch(() => {});
})();
