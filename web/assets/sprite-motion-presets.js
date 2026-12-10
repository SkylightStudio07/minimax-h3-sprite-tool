/* Explicitly applied, reference-aware motion drafts. Selecting never submits a job. */
(()=>{
 'use strict';
 const $=id=>document.getElementById(id);
 if(!$('motionPresets'))return;
 const actionNames={idle:'대기',walk:'걷기',run:'달리기',attack:'공격',cast:'스킬',hit:'피격'};
 const strengthNames={low:'작게',normal:'보통',high:'크게'};
 const descriptions={
  'quiet-idle':'발은 제자리에 두고 손·팔과 머리카락을 작게 움직여요.',
  'gun-settle-idle':'총의 무게를 두 손으로 받치며 작게 가라앉혀요. 자연스러움은 시험이 필요해요.',
  'aim-idle':'원화가 이미 조준 자세일 때, 같은 총으로 시선을 유지해요.',
  'gun-single-shot':'제자리에서 한 발 쏘고 팔·어깨·다리로 반동을 받아요.',
  'gun-step-shot':'짧게 한 발 내디디며 쏜 뒤 준비 자세로 돌아와요.',
  'blade-horizontal':'원래 칼을 든 손으로, 골반과 어깨를 연결해 빠르게 가로로 베어요.',
  'blade-downward':'칼을 어깨 위로 준비한 뒤 앞쪽 아래로 빠르게 내려베어요.',
  'walk-in-place':'양다리를 번갈아 디디며 제자리에서 계속 걸어요.',
  'run-in-place':'상체와 다리를 연결해 제자리에서 계속 달려요.',
  'small-hit':'보이지 않는 충격에 작게 밀렸다가 균형을 회복해요.',
  'cast-pulse':'원화에 있는 손·장치에서 작은 빛을 모아 한 번 발동해요.'
 };
 let catalog=null,selected=null,applied=null,lastWeaponClass='unknown',referenceChanged=false;
 const protectedFields=['seed','samplingMode','workflowId','backgroundRemoval','removeBackground','combatEffect','effectStrength','effectDescription','pixelOutput','pixelColorLock','duration','frames','size'];
 const read=node=>node.type==='checkbox'?node.checked:node.value;
 const snapshot=()=>Object.fromEntries(protectedFields.map(id=>[id,read($(id))]));
 function status(text,error=false){$('motionPresetStatus').textContent=text;$('motionPresetStatus').dataset.error=String(error)}
 function direction(){return {left:'screen left',right:'screen right',front:'forward in the reference view',back:'away in the reference view',preserve:'the same direction as the reference'}[$('facing').value]}
 function variables(){
  return {identity:'the exact original character in the reference',
   weapon:$('motionPresetWeapon').value.trim()||({gun:'the original gun in the reference',blade:'the original blade in the reference'}[selected?.weaponClass]||'the original held equipment'),
   direction:direction(),effect_color:$('motionPresetColor').value.trim()};
 }
 function render(preset){
  const values=variables();
  const prompt=preset.promptTemplate.replace(/\{([a-z_]+)\}/g,(_,key)=>{
   if(!Object.hasOwn(values,key)||!values[key])throw Error('설명에 필요한 정보를 입력해 주세요.');
   return values[key];
  });
  if(prompt.includes('{')||prompt.includes('}')||prompt.length>3800)throw Error('설명을 확인해 주세요.');
  return prompt;
 }
 function compatible(){
  if($('subjectType').value!=='human')return '이 프롬프트셋은 사람 모양 캐릭터용이에요. 캐릭터 종류를 확인해 주세요.';
  const wanted=selected.weaponClass,actual=$('motionPresetWeaponClass').value;
  if(wanted!=='any'&&actual!==wanted)return wanted==='gun'?'원화에서 총을 들고 있는지 장비를 확인해 주세요.':wanted==='blade'?'원화에서 칼을 들고 있는지 장비를 확인해 주세요.':'원화에 스킬을 쓸 손이나 장치가 있는지 확인해 주세요.';
  const effect=$('combatEffect').value,action=selected.siteSettings.animationType;
  if(effect!=='none'&&(action==='idle'||selected.weaponClass==='gun'||action==='cast'))return '현재 이펙트 설정과 설명이 겹칠 수 있어요. 이펙트를 ‘없음’으로 바꾼 뒤 적용해 주세요.';
  return '';
 }
 function preview(){
  $('motionPresetDetail').hidden=!selected;
  if(!selected){$('motionPresetApply').disabled=true;status('고른 설명을 확인한 뒤 적용할 수 있어요.');return}
  $('motionPresetSummary').textContent=descriptions[selected.id]||selected.label;
  $('motionPresetWeaponFields').hidden=selected.weaponClass==='any';
  $('motionPresetWeapon').parentElement.querySelector('label[for="motionPresetWeapon"]').hidden=selected.weaponClass==='none-or-reference-emitter';
  $('motionPresetWeapon').hidden=selected.weaponClass==='none-or-reference-emitter';
  $('motionPresetColorField').hidden=selected.siteSettings.animationType!=='cast';
  const settings=selected.siteSettings;
  $('motionPresetSettings').textContent=`적용: ${actionNames[settings.animationType]} · ${settings.loop?'반복':'한 번'} · 움직임 ${strengthNames[settings.motionStrength]}. 이미지·품질·크기·길이·배경 설정은 유지해요.`;
  try{
   $('motionPresetPreview').value=render(selected);
   const warning=compatible();$('motionPresetApply').disabled=!!warning;
   status(warning||'설명과 동작·루프·움직임 크기를 적용합니다. 생성은 시작하지 않아요.',!!warning);
  }catch(error){$('motionPresetPreview').value='';$('motionPresetApply').disabled=true;status(error.message,true)}
 }
 function apply(){
  if(!selected)return;
  const warning=compatible();if(warning){status(warning,true);return}
  let prompt;try{prompt=render(selected)}catch(error){status(error.message,true);return}
  const settings=selected.siteSettings;
  for(const [id,value] of [['action',settings.animationType],['motionStrength',settings.motionStrength]]){
   if(![...$(id).options].some(o=>o.value===value&&!o.disabled)){status('지원하지 않는 설정입니다. 다른 프롬프트셋을 골라 주세요.',true);return}
  }
  if(typeof settings.loop!=='boolean'){status('반복 설정을 확인해 주세요.',true);return}
  const before=snapshot();
  $('action').value=settings.animationType;
  $('action').dispatchEvent(new Event('change',{bubbles:true}));
  $('loop').checked=settings.loop;$('motionStrength').value=settings.motionStrength;
  $('loop').dispatchEvent(new Event('change',{bubbles:true}));
  $('motionStrength').dispatchEvent(new Event('change',{bubbles:true}));
  $('prompt').value=prompt;
  window.spritePromptAssistant?.restore({prompt,motionPromptMode:'image-guided'});
  applied={id:selected.id,prompt,action:settings.animationType,loop:settings.loop,strength:settings.motionStrength};
  referenceChanged=false;
  const after=snapshot();
  if(protectedFields.some(k=>before[k]!==after[k]))throw Error('프리셋 적용 중 기존 설정이 바뀌었습니다.');
  status(`${selected.label} 적용했어요. 아래 만들기를 누르면 이 설명으로 생성해요.`);
  $('message').textContent=`${selected.label} 프롬프트 적용 · 준비되면 만들기를 눌러 주세요.`;
  document.dispatchEvent(new CustomEvent('sprite-motion-preset-applied'));
 }
 $('motionPresetSelect').addEventListener('change',()=>{selected=catalog?.presets.find(p=>p.id===$('motionPresetSelect').value)||null;preview()});
 $('motionPresetApply').addEventListener('click',apply);
 $('motionPresetWeaponClass').addEventListener('change',()=>{
  const current=$('motionPresetWeaponClass').value;
  if(current!==lastWeaponClass)$('motionPresetWeapon').value='';
  lastWeaponClass=current;preview();
 });
 for(const id of ['motionPresetWeapon','motionPresetColor','facing','subjectType','combatEffect'])$(id).addEventListener('input',preview);
 for(const id of ['facing','subjectType','combatEffect'])$(id).addEventListener('change',preview);
 $('prompt').addEventListener('input',()=>{if(applied&&$('prompt').value!==applied.prompt){applied=null;status('설명을 직접 수정 중이에요. 다시 적용하기 전까지 입력한 내용을 그대로 사용해요.')}});
 new MutationObserver(()=>{
  if(!applied||$('prompt').value!==applied.prompt)return;
  referenceChanged=true;$('motionPresetWeaponClass').value='unknown';lastWeaponClass='unknown';$('motionPresetWeapon').value='';
  preview();status('입력 이미지가 바뀌었어요. 새 원화의 장비를 확인하고 설명을 다시 적용해 주세요.',true);
 }).observe($('drop'),{childList:true,subtree:true,attributes:true,attributeFilter:['src']});
 window.spriteMotionPresetValidate=()=>{
  if(!applied||$('prompt').value!==applied.prompt)return true;
  const effect=$('combatEffect').value;
  const problem=referenceChanged?'입력 이미지가 바뀌었어요. 프롬프트셋을 다시 확인하고 적용해 주세요.':
   $('subjectType').value!=='human'?'현재 프롬프트셋은 사람 모양 캐릭터용이에요. 설명을 다시 골라 주세요.':
   effect!=='none'&&(applied.action==='idle'||applied.id.startsWith('gun-')||applied.id==='aim-idle'||applied.action==='cast')?'프롬프트셋과 이펙트 설정이 겹쳐요. 이펙트를 확인해 주세요.':'';
  if(problem){status(problem,true);$('message').textContent=problem;return false}
  return true;
 };
 window.spriteMotionPresetPayload=()=>applied&&$('prompt').value===applied.prompt&&$('action').value===applied.action&&$('loop').checked===applied.loop&&$('motionStrength').value===applied.strength?{motionPresetId:applied.id,motionPresetVersion:catalog.version}:{};
 fetch('assets/sprite-motion-presets.json').then(async r=>{
  if(!r.ok)throw Error('프롬프트셋을 불러오지 못했어요. 새로고침해 주세요.');
  const data=await r.json();if(data.schemaVersion!==1||!Array.isArray(data.presets)||data.presets.some(p=>typeof p.promptTemplate!=='string'||!p.siteSettings))throw Error('프롬프트셋 형식을 확인해 주세요.');
  catalog=data;const select=$('motionPresetSelect');select.replaceChildren(new Option('골라서 설명 확인하기',''));
  for(const [name,actions] of [['대기',['idle']],['이동',['walk','run']],['공격·반응',['attack','hit']],['스킬',['cast']]]){
   const group=document.createElement('optgroup');group.label=name;
   for(const p of data.presets.filter(p=>actions.includes(p.siteSettings.animationType)))group.append(new Option(p.label,p.id));
   select.append(group);
  }
  select.disabled=false;preview();
 }).catch(error=>status(error.message,true));
})();
