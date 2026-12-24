"""Offline integration check of the public catalog and real workflow composer. No submission."""
import json
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import idle_tool

def main():
    public=json.loads((ROOT/'web/assets/sprite-motion-presets.json').read_text(encoding='utf-8'))
    source=json.loads((ROOT/'DOCS/gamejam-prompt-pack-20261117/presets.json').read_text(encoding='utf-8'))
    assert public['version']==source['version']
    assert len(public['presets'])==11
    source_by_id={p['id']:p for p in source['presets']}
    actions={'idle','walk','run','attack','hit','cast'}
    for p in public['presets']:
        assert p=={k:source_by_id[p['id']][k] for k in p}
        s=p['siteSettings'];assert s['animationType'] in actions
        assert s['loop']==(s['animationType'] in ('idle','walk','run'))
        assert p['reviewStatus']==('rendered-smoke-not-approved' if p['id']=='quiet-idle' else 'draft-not-rendered')
        for facing in ('left','right'):
            values=dict(source['variables'],direction='screen '+facing)
            detail=p['promptTemplate'].format(**values)
            assert len(detail)<=3800 and not any(token in detail for token in ('{','}','blood pool','kunai character'))
            for mode,steps in [('quality',20),('turbo-v4',8)]:
                graph=idle_tool.build_workflow('offline-reference.png',detail,3,768,768,42,
                    animation_type=s['animationType'],loop=s['loop'],facing=facing,
                    flat_background=True,sampling_mode=mode,motion_strength=s['motionStrength'],
                    image_guided=True)
                video=graph['6']['inputs']
                assert video['length']==73
                assert ('last_frame' in video)==s['loop']
                assert detail in video['prompt']
                assert graph['10']['inputs']['steps']==steps
                assert video['prompt'].count('overall_soundscape:')==1
                if s['animationType']=='attack':
                    assert 'Allow' in video['prompt'] and 'counterrotation' in video['prompt']
    print('PASS: canonical/public catalogs match; 44 offline workflows preserve detail, loop, direction and model steps; no submission.')

if __name__=='__main__':main()
