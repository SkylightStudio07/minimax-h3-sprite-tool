"""Official MCP SDK adapter to the existing authenticated Sprite Lab HTTP API.

Hosted on loopback by the single team-server process; /mcp proxies JSON-only
Streamable HTTP. The adapter never starts a worker or creates a second queue.
"""
import asyncio
import base64
import io
import math
import os
import re
import threading
from typing import Literal, Any

import requests
from PIL import Image as PILImage
from mcp.server.mcpserver import MCPServer, Image
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.types import ToolAnnotations
from werkzeug.test import Client as WsgiClient
from werkzeug.wrappers import Response as WsgiResponse

from sprite_mcp_access import PUBLIC_ORIGIN


def auto_canvas(image_data,mode):
    """Match the site's aspect/budget choices, within the API's size limits."""
    try:
        raw=base64.b64decode(image_data.split(',')[-1],validate=True)
        with PILImage.open(io.BytesIO(raw)) as image:
            source_width,source_height=image.size
            if source_width*source_height>24000000:raise ValueError('image too large')
    except Exception:raise ToolError('자동 크기를 계산할 수 없습니다. 유효한 24MP 이하 이미지를 선택하세요.') from None
    budgets={'auto_fast':250000,'auto_safe':450000,'auto_quality':600000,'auto_original':1000000}
    scale=math.sqrt(budgets[mode]/(source_width*source_height))
    if mode=='auto_original':scale=min(1,scale)
    width=max(256,math.floor(source_width*scale/32+.5)*32)
    height=max(256,math.floor(source_height*scale/32+.5)*32)
    width=min(2048,width);height=min(2048,height)
    while width*height>1100000:
        if width>=height:width-=32
        else:height-=32
    return width,height


def build_server(base_url='http://127.0.0.1:7866', public_origin=None, *, backend_app=None):
    origin=(public_origin or os.environ.get('SPRITE_PUBLIC_ORIGIN',PUBLIC_ORIGIN)).rstrip('/')
    base_url=base_url.rstrip('/')

    def backend_request(method,path,headers,body=None,timeout=10):
        if backend_app is None:
            return requests.request(method,base_url+path,headers=headers,json=body,
                timeout=timeout,allow_redirects=False)
        # Dispatch the same authenticated API through WSGI without recursively
        # borrowing a Waitress worker. Otherwise concurrent /mcp requests occupy
        # all web workers while their token checks/tools wait on that same pool,
        # and a token-verifier timeout is incorrectly reported as invalid_token.
        client=WsgiClient(backend_app,WsgiResponse,use_cookies=False)
        kwargs={'json':body} if body is not None else {}
        with client.open(path,method=method,headers=headers,**kwargs) as local:
            response=requests.Response()
            response.status_code=local.status_code
            response.headers.update(local.headers)
            response._content=local.get_data()
            response.encoding='utf-8'
        return response

    class Verifier:
        async def verify_token(self,token):
            def lookup():
                try:
                    r=backend_request('GET','/api/mcp/identity',{'Authorization':'Bearer '+token})
                    if r.status_code!=200:return None
                    return r.json()
                except (requests.RequestException,ValueError):return None
            identity=await asyncio.to_thread(lookup)
            if not identity:return None
            return AccessToken(token=token,client_id=identity['tokenId'],scopes=identity['scopes'],
                expires_at=int(identity['expires']),resource=origin+'/mcp',subject=str(identity['userId']))

    mcp=MCPServer('Sprite Lab',version='1.1.0',token_verifier=Verifier(),subscriptions=False,
        auth=AuthSettings(issuer_url=origin,resource_server_url=origin+'/mcp',required_scopes=['sprites:read'],validate_token_resource=True),
        instructions='Generate sprites using the existing Sprite Lab queue. First inspect the supplied image, then choose a compatible motion preset or write an English motion prompt. Preserve the reference character, equipment and drawing style. Ask only for missing artistic choices. Create once using a unique request_id, retain the returned jobId, and query that job until complete; never resubmit because generation is slow or a request times out. All presets are draft-not-rendered. Jobs share the website queue. Use get_sprite_result to obtain one-hour signed download links. Never infer a server filesystem path or fetch an arbitrary image URL. Inspect exported sprites before describing their quality.')

    def api(path,body=None,request_id=None,binary=False,timeout=600):
        access=get_access_token()
        if not access:raise ToolError('MCP 연결키가 필요합니다.')
        headers={'Authorization':'Bearer '+access.token,'X-Sprite-Request':'1'}
        if request_id:headers['Idempotency-Key']=request_id
        try:
            r=backend_request('POST' if body is not None else 'GET',path,headers,body,timeout)
        except requests.RequestException:raise ToolError('사이트 응답을 받지 못했습니다. 생성 요청이었다면 같은 request_id로 확인하세요.') from None
        if not r.ok:
            try:message=r.json().get('error','사이트 요청에 실패했습니다.')
            except ValueError:message='사이트 요청에 실패했습니다.'
            raise ToolError(message)
        return r if binary else r.json()

    def valid_job_id(value):
        if not re.fullmatch('[0-9a-f]{32}',value):raise ToolError('job_id는 반환된 작업 ID를 그대로 사용하세요.')
        return value

    read=ToolAnnotations(readOnlyHint=True,destructiveHint=False,openWorldHint=False)
    write=ToolAnnotations(readOnlyHint=False,destructiveHint=False,openWorldHint=False)

    @mcp.tool(annotations=read,structured_output=True)
    def get_service_status() -> dict[str,Any]:
        """Check engine/model/background readiness without starting engines or generating anything."""
        s=api('/api/status')
        return {k:s.get(k) for k in ('comfy','modelsReady','licenseConfirmed','turboV4','spriteBackground','spriteWorkflows')}

    @mcp.tool(annotations=read,structured_output=True)
    def list_motion_presets() -> dict[str,Any]:
        """Get 11 human motion drafts, weapon compatibility and prompt variables. Not quality-validated recipes."""
        return api('/api/mcp/presets')

    @mcp.tool(annotations=read,structured_output=True)
    def list_sprites(limit:int=12) -> dict[str,Any]:
        """List only this account's sprite jobs. hasReference allows reusing its preserved source image."""
        return api('/api/mcp/jobs?limit='+str(max(1,min(50,limit))))

    @mcp.tool(annotations=read)
    def inspect_sprite_reference(source_job_id:str) -> Image:
        """View an owned job's source before choosing motion/equipment. Old jobs may return the prepared grey canvas."""
        r=api('/api/mcp/jobs/'+valid_job_id(source_job_id)+'/reference',binary=True)
        with PILImage.open(io.BytesIO(r.content)) as im:
            im.thumbnail((768,768));out=io.BytesIO();im.save(out,format='PNG')
        return Image(data=out.getvalue(),format='png')

    @mcp.tool(annotations=write,structured_output=True)
    def create_sprite_animation(request_id:str,image_base64:str='',source_job_id:str='',
        preset_id:str='quiet-idle',prompt:str='',
        equipment:Literal['unknown','gun','blade','none-or-reference-emitter','other']='unknown',
        weapon:str='',effect_color:str='pale cyan',
        action:Literal['idle','walk','run','attack','cast','hit','custom']='idle',
        facing:Literal['preserve','left','right','front','back']='preserve',
        sampling_mode:Literal['turbo-v4','quality']='turbo-v4',
        duration:int=3,width:int=768,height:int=768,frame_count:int=24,
        size_mode:Literal['explicit','auto_quality','auto_original','auto_safe','auto_fast']='explicit',
        motion_padding:Literal[0,10,20,30,40,50,58]=20,
        remove_background:bool=True,background_removal:Literal['ai','ai-smooth','flat','green','ai-sparks']='ai-smooth',
        loop:bool=True,motion_strength:Literal['low','normal','high']='low',seed:int=42,
        title:str='MCP 스프라이트') -> dict[str,Any]:
        """Submit one animation and immediately return jobId. Use a unique 8-100 char request_id; repeat the SAME ID+settings after timeout, never a new one. Supply exactly one: PNG/JPEG/WebP base64 (or data URL), or owned source_job_id. No arbitrary file paths/URLs. With preset_id, its action/loop/strength apply; equipment must match. For a custom prompt set preset_id=''. Attacks should normally loop=false. duration=3 or 5 seconds, frame_count=2..64 selected sheet frames (not source video frames). size_mode='explicit' uses width/height; auto_quality=site recommended, auto_original=larger/slower, auto_safe=medium, auto_fast=small; auto ignores width/height and uses source aspect ratio. motion_padding is percent EMPTY SPACE AROUND THE CHARACTER: 0,10,20,30,40,50,58. Increase for wide attacks or clipped weapons. Legacy MCP defaults remain 768px,3sec,24 sheet frames,20% padding; the website defaults are auto_quality,8 frames,10%. Set those explicitly to match it."""
        if not re.fullmatch(r'[A-Za-z0-9_-]{8,100}',request_id):raise ToolError('request_id는 8~100자 영문·숫자·_-입니다.')
        if bool(image_base64)==bool(source_job_id):raise ToolError('이미지 또는 source_job_id 중 하나만 지정하세요.')
        if source_job_id:
            r=api('/api/mcp/jobs/'+valid_job_id(source_job_id)+'/reference',binary=True)
            image_base64='data:image/png;base64,'+base64.b64encode(r.content).decode()
        elif not image_base64.startswith('data:'):image_base64='data:image/png;base64,'+image_base64
        if len(image_base64)>29*1024*1024:raise ToolError('이미지 크기를 줄여 주세요.')
        if size_mode!='explicit':width,height=auto_canvas(image_base64,size_mode)
        p=dict(imageData=image_base64,prompt=prompt,animationType=action,loop=loop,motionStrength=motion_strength,
            facing=facing,samplingMode=sampling_mode,duration=duration,width=width,height=height,frameCount=frame_count,
            removeBackground=remove_background,backgroundRemoval=background_removal,backgroundTolerance=24,
            motionPromptMode='image-guided',subjectType='human',workflowId='standard',blinkMode='none',
            combatEffect='none',pixelOutput=False,seed=seed,motionPadding=motion_padding,optimizeLoop=False,stabilize=False,
            resultTitle=title[:100])
        if preset_id:
            if prompt.strip():raise ToolError('프리셋 설명 또는 직접 prompt 중 하나를 선택하세요. 직접 작성할 때 preset_id를 비우세요.')
            catalog=api('/api/mcp/presets');preset=next((x for x in catalog['presets'] if x['id']==preset_id),None)
            if not preset:raise ToolError('list_motion_presets에서 프리셋 ID를 확인하세요.')
            if preset['weaponClass']!='any' and equipment!=preset['weaponClass']:raise ToolError('원화의 장비와 프리셋이 맞는지 확인하세요.')
            direction={'left':'screen left','right':'screen right','preserve':'the same direction as the reference','front':'forward in the reference view','back':'away in the reference view'}[facing]
            p['prompt']=preset['promptTemplate'].format(identity='the exact original character in the reference',
                weapon=weapon.strip() or ('the original gun in the reference' if equipment=='gun' else 'the original blade in the reference'),direction=direction,effect_color=effect_color)
            p.update({k:preset['siteSettings'][k] for k in ('animationType','loop','motionStrength')})
            p.update(motionPresetId=preset_id,motionPresetVersion=catalog['version'])
        elif not prompt.strip():raise ToolError('직접 작성할 동작 설명이 필요합니다.')
        result=api('/api/generate',p,request_id=request_id)
        return result|dict(pollAfterSeconds=20,resolvedSettings=dict(sizeMode=size_mode,width=width,height=height,
            motionPadding=motion_padding,duration=duration,frameCount=frame_count),
            note='사이트와 같은 대기열입니다. jobId로 조회하세요. 새 작업을 중복 제출하지 마세요.')

    @mcp.tool(annotations=read,structured_output=True)
    def get_sprite_job(job_id:str) -> dict[str,Any]:
        """Get one owned job's state/progress. Keep this ID while queued/generating/packing; do not resubmit."""
        return api('/api/jobs/'+valid_job_id(job_id))|dict(pollAfterSeconds=20)

    @mcp.tool(annotations=read,structured_output=True)
    def get_sprite_result(job_id:str) -> dict[str,Any]:
        """Get original MP4/raw sheet, transparent sheet, GIF, ZIP, settings and timing. Links expire in 1h; query again to refresh. A complete job can still carry a cutout warning: inspect it."""
        return api('/api/mcp/jobs/'+valid_job_id(job_id)+'/result')

    @mcp.tool(annotations=write,structured_output=True)
    def reprocess_sprite_sheet(job_id:str,frame_count:int=24,
        background_removal:Literal['ai','ai-smooth','flat','green','ai-sparks']='ai-smooth',remove_background:bool=True) -> dict[str,Any]:
        """Re-extract an owned completed video and optionally redo cutout; NO video generation/GPU job. Preserves old exports. This may take minutes; get_sprite_result lists new exports afterward."""
        return api('/api/jobs/'+valid_job_id(job_id)+'/extract',dict(frameCount=frame_count,
            backgroundRemoval=background_removal,removeBackground=remove_background))

    @mcp.tool(annotations=write,structured_output=True)
    def cancel_queued_sprite(job_id:str) -> dict[str,Any]:
        """Cancel only this account's queued job. Does not interrupt an active GPU generation."""
        return api('/api/jobs/'+valid_job_id(job_id)+'/cancel',{})

    @mcp.prompt()
    def sprite_motion_brief(action:str='idle') -> str:
        """Reference-aware sprite motion writing guide, also usable without running generation."""
        return ('Inspect the user-supplied original character image. Identify its actual weapon, holding hand, direction and art style. '
            'Write one clear English motion prompt for '+action+'. Preserve proportions and equipment. '
            'For idle use small connected joint adjustments and delayed hair/cloth settling, not chest inflation or squats. '
            'For attack connect feet, hips, shoulders and the actual weapon-holding hand. Add no powers, blood, props or extra weapons without a request. '
            'Use a compatible preset as a draft or write a custom description. Recommend settings, then submit only the requested number of jobs. '
            'Retain the returned job ID and original MP4/sheet. Review transparent edges and weapon anatomy before accepting the result.')
    return mcp


def start_background(app):
    """Run only under the machine-wide team-server lock, never from create_app/tests."""
    port=int(os.environ.get('SPRITE_MCP_PORT','7870'));app.config['MCP_PORT']=port
    server=build_server('http://127.0.0.1:'+os.environ.get('SPRITE_PORT','7866'),backend_app=app)
    def run():
        server.run(transport='streamable-http',host='127.0.0.1',port=port,
            json_response=True,stateless_http=True,max_request_body_size=30*1024*1024)
    thread=threading.Thread(target=run,name='sprite-mcp',daemon=True);thread.start()
    app.extensions['sprite_mcp_thread']=thread
    return thread
