"""Single short-prompt ablation; original Turbo comparison remains unchanged."""
import json,shutil,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import psutil,requests
import idle_tool as engine
from tools.verify_rpg_sprite_styles import ensure_idle
OUT=ROOT/'outputs/turbo-v4-quiet-idle-20261108'
PROMPT=(
    'A three-second quiet low-ready idle loop of the exact adult blonde shotgun character in Picture 1, '
    'in the same hand-drawn 2D anime game-sprite style. '
    'Preserve the original drawing of her white shirt and black plate carrier as one solid fitted unit. '
    'Collar, shoulder seams, plate edges, pouches and belt keep the same relative spacing and silhouette. '
    'Both boots remain planted and her gaze stays screen left. '
    'She makes ONE relaxed adjustment of the support wrist and fingers under the same shotgun fore-end. '
    'The support elbow hinges slightly, moving the rigid shotgun in a very small smooth arc, then returns. '
    'Keep the original two-handed grip and the original low-ready barrel direction. '
    'Motion stays in that hand, forearm and gun; the fitted shirt and plate carrier keep their original drawing. '
    'A few loose hair tips gently follow with a short delay and settle. '
    'Ease into the adjustment, ease out, and return to the exact opening stance for a seamless loop. '
    'Fixed camera, fixed scale, original face, green eyes, proportions, colors and equipment. '
    'The entire character and original shotgun stay inside the frame. '
    'Uniform medium grey background in all empty gaps; empty floor and no additional props or effects. '
    '\n\noverall_soundscape: N/A\n\nnon_diegetic_music: N/A')

def main():
    OUT.mkdir(exist_ok=True);folder=OUT/'quiet-idle';folder.mkdir(exist_ok=True)
    if (folder/'pending.json').exists():print('ALREADY_SUBMITTED');return
    if psutil.virtual_memory().available<2*1024**3:raise RuntimeError('RAM below 2 GB')
    ensure_idle();engine.start_comfy();ensure_idle()
    src=ROOT/'outputs/turbo-v4-comparison-20261108/turbo-v4-idle'
    graph=json.loads((src/'workflow.json').read_text(encoding='utf-8'))
    graph['6']['inputs']['prompt']=PROMPT
    graph['16']['inputs']['filename_prefix']='turbo_v4_quiet_idle_20261108/quiet-idle'
    # Existing uploaded reference, seed, model, VAE, sampler and geometry unchanged.
    (folder/'workflow.json').write_text(json.dumps(graph,ensure_ascii=False,indent=2),encoding='utf-8')
    shutil.copy2(src/'reference-prepared.png',folder/'reference-prepared.png')
    for name,origin in [('previous-v4.mp4',src/'raw.mp4'),('previous-base20.mp4',ROOT/'outputs/turbo-v4-comparison-20261108/base-idle/raw.mp4')]:
        shutil.copy2(origin,OUT/name)
    offset=(ROOT/'logs/comfy.stderr.log').stat().st_size
    now=time.time();r=requests.post(engine.COMFY_URL+'/prompt',json=dict(prompt=graph),timeout=40);r.raise_for_status();info=r.json()
    assert not info.get('node_errors'),info
    record=dict(id='quiet-idle',action='idle',steps=8,promptId=info['prompt_id'],submittedEpoch=now,output=str(ROOT/'outputs/comfy/turbo_v4_quiet_idle_20261108/quiet-idle_00001_.mp4'))
    for path,data in [(folder/'pending.json',record),(OUT/'progress.json',dict(phase='running',active='quiet-idle',promptId=info['prompt_id'])),(OUT/'monitor-state.json',dict(stderrOffsets={'quiet-idle':offset}))]:
        path.write_text(json.dumps(data,indent=2),encoding='utf-8')
    page='''<!doctype html><meta charset="utf-8"><title>v4 idle 몸통 변형 줄이기</title><style>body{background:#18212c;color:#eee;font:16px system-ui;margin:24px}main{display:flex;flex-wrap:wrap;gap:20px}article{width:480px}video{width:100%}</style><h1>v4 idle · 짧은 동작 지시 비교</h1><p>동일 원화·seed·768px·73프레임. 새 버전은 프롬프트만 변경했습니다. 원본 영상이며 누끼·몸통 합성 보정은 적용하지 않았습니다.</p><main><article><h2>기본20</h2><video controls muted loop src="previous-base20.mp4"></video></article><article><h2>이전 v4</h2><video controls muted loop src="previous-v4.mp4"></video></article><article><h2>짧은 지시 v4</h2><video controls muted loop src="quiet-idle/raw.mp4"></video></article></main>'''
    (OUT/'preview.html').write_text(page,encoding='utf-8')
    print('SUBMITTED',record['promptId'],flush=True)

if __name__=='__main__':main()
