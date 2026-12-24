"""Narrow, revocable API credentials for the sprite MCP adapter. No browser session impersonation."""
import hashlib
import io
import json
import os
import re
import secrets
import time
import threading
import zipfile
from pathlib import Path
from urllib.parse import urlsplit

from flask import Response, jsonify, request, send_file
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
import requests

TERMINAL = ('complete', 'error', 'cancelled')
SCOPES = ('sprites:read', 'sprites:write')
MCP_PROXY_MAX_INFLIGHT = 4
PUBLIC_ORIGIN = 'https://bcsd-nai.mywire.org:18444'


def setup(app, db, root, engine):
    signer = URLSafeTimedSerializer(app.config['SECRET_KEY'], salt='sprite-mcp-download-v1')
    # Reserve web workers for the UI even if an MCP client holds a long request.
    proxy_slots = threading.BoundedSemaphore(MCP_PROXY_MAX_INFLIGHT)
    with db() as con:
        con.executescript('''
        CREATE TABLE IF NOT EXISTS mcp_tokens(id TEXT PRIMARY KEY,user_id INTEGER,name TEXT,
          digest TEXT UNIQUE,scopes TEXT,created REAL,expires REAL,revoked REAL,pwv TEXT);
        CREATE TABLE IF NOT EXISTS mcp_requests(user_id INTEGER,request_id TEXT,fingerprint TEXT,
          job_id TEXT,created REAL,PRIMARY KEY(user_id,request_id));
        ''')

    def fingerprint(user):
        return hashlib.sha256(('sprite-session:'+user['password']).encode()).hexdigest()[:24]

    def issue(user, name, days=30, write=True):
        if type(days) is not int or not 1 <= days <= 90:
            raise ValueError('연결키 유효 기간은 1~90일입니다.')
        if not isinstance(name,str) or not 1 <= len(name.strip()) <= 60:
            raise ValueError('연결 이름을 1~60자로 적어 주세요.')
        token='slm_'+secrets.token_urlsafe(36)
        tid=secrets.token_hex(12);now=time.time()
        scopes=list(SCOPES if write else SCOPES[:1])
        with db() as con:
            if con.execute('SELECT count(*) FROM mcp_tokens WHERE user_id=? AND revoked IS NULL AND expires>?',
                           (user['id'],now)).fetchone()[0] >= 10:
                raise ValueError('사용 중인 연결키는 10개까지입니다. 기존 연결을 해제해 주세요.')
            con.execute('INSERT INTO mcp_tokens VALUES(?,?,?,?,?,?,?,?,?)',
                (tid,user['id'],name.strip(),hashlib.sha256(token.encode()).hexdigest(),json.dumps(scopes),now,now+days*86400,None,fingerprint(user)))
        return dict(id=tid,token=token,expires=now+days*86400,scopes=scopes)

    def verify(token):
        if not isinstance(token,str) or not token.startswith('slm_') or len(token)>200:return None
        with db() as con:
            row=con.execute('''SELECT t.*,u.state,u.role,u.username,u.password,u.name AS user_name
              FROM mcp_tokens t JOIN users u ON u.id=t.user_id WHERE t.digest=?''',
              (hashlib.sha256(token.encode()).hexdigest(),)).fetchone()
        if not row or row['revoked'] or row['expires'] <= time.time() or row['state']!='approved':return None
        if not secrets.compare_digest(row['pwv'],fingerprint(row)):return None
        return dict(row)

    def owned(jid, uid):
        with db() as con:row=con.execute('SELECT * FROM jobs WHERE id=? AND user_id=?',(jid,uid)).fetchone()
        if row and json.loads(row['payload']).get('jobType','video')=='video':return row
        return None

    def authenticate():
        """Called only when Authorization is present, before the ordinary cookie decorator."""
        header=request.headers.get('Authorization','')
        key=verify(header[7:]) if header.startswith('Bearer ') else None
        if not key:return jsonify(error='유효한 MCP 연결키가 필요합니다.'),401
        method,path=request.method,request.path
        scope='sprites:read' if method=='GET' else 'sprites:write'
        allowed=(method=='GET' and path in ('/api/status','/api/mcp/identity','/api/mcp/jobs','/api/mcp/presets')) or (method=='POST' and path=='/api/generate')
        match=re.fullmatch(r'/api/jobs/([0-9a-f]{32})(/(?:extract|cancel|sheet\.gif))?',path)
        asset=re.fullmatch(r'/api/mcp/jobs/([0-9a-f]{32})/(?:result|reference)',path)
        jid=(match or asset).group(1) if (match or asset) else None
        if match:
            allowed=method=='GET' and match.group(2) in (None,'/sheet.gif') or method=='POST' and match.group(2) in ('/extract','/cancel')
        if asset:allowed=method=='GET'
        if not allowed or scope not in json.loads(key['scopes']):return jsonify(error='이 연결키로 사용할 수 없는 기능입니다.'),403
        if jid and not owned(jid,key['user_id']):return jsonify(error='본인의 스프라이트를 찾을 수 없습니다.'),404
        request.mcp_token=key
        request.team_user=dict(id=key['user_id'],role=key['role'],name=key['user_name'],username=key['username'])
        return None

    def download_url(key,jid,kind):
        ticket=signer.dumps(dict(key=key['id'],uid=key['user_id'],jid=jid,kind=kind))
        return os.environ.get('SPRITE_PUBLIC_ORIGIN',PUBLIC_ORIGIN).rstrip('/')+'/mcp-download/'+ticket

    def result_files(row):
        result=json.loads(row['result'] or '{}');jid=row['id'];folder=(engine.RESULT_ROOT/jid).resolve()
        if not folder.is_relative_to(engine.RESULT_ROOT.resolve()):raise ValueError('결과 경로를 확인하세요.')
        files={}
        for kind in ('video','rawVideo','spriteSheet','transparentSheet','gameSheet','gameAtlas'):
            relative=result.get(kind)
            if isinstance(relative,str) and relative.startswith(f'/outputs/results/{jid}/'):
                name=relative.split('/')[-1];path=(folder/name).resolve()
                if path.parent==folder and path.is_file():files[kind]=path
        for kind,relative in result.get('exportSheets',{}).items():
            if isinstance(relative,str) and relative.startswith(f'/outputs/results/{jid}/'):
                path=(folder/relative.split('/')[-1]).resolve()
                if path.parent==folder and path.is_file():files[kind]=path
        return files

    def register(auth):
        @app.get('/api/me/mcp-tokens')
        @auth()
        def list_tokens():
            with db() as con:rows=con.execute('SELECT id,name,scopes,created,expires,revoked FROM mcp_tokens WHERE user_id=? ORDER BY created DESC',(request.team_user['id'],)).fetchall()
            return jsonify(tokens=[dict(r)|{'scopes':json.loads(r['scopes'])} for r in rows],endpoint=os.environ.get('SPRITE_PUBLIC_ORIGIN',PUBLIC_ORIGIN).rstrip('/')+'/mcp')

        @app.post('/api/me/mcp-tokens')
        @auth()
        def create_token():
            p=request.get_json();write=p.get('allowGeneration',True)
            if type(write) is not bool:raise ValueError('생성 허용 여부를 확인하세요.')
            with db() as con:user=con.execute('SELECT * FROM users WHERE id=?',(request.team_user['id'],)).fetchone()
            return jsonify(issue(user,p.get('name','노트북'),p.get('days',30),write)),201

        @app.post('/api/me/mcp-tokens/<tid>/revoke')
        @auth()
        def revoke_token(tid):
            with db() as con:con.execute('UPDATE mcp_tokens SET revoked=? WHERE id=? AND user_id=?',(time.time(),tid,request.team_user['id']))
            return jsonify(ok=True)

        @app.get('/api/mcp/identity')
        @auth()
        def identity():
            key=getattr(request,'mcp_token',None)
            if not key:return jsonify(error='MCP 연결키로 요청하세요.'),401
            return jsonify(userId=key['user_id'],tokenId=key['id'],scopes=json.loads(key['scopes']),expires=key['expires'])

        @app.get('/api/mcp/presets')
        @auth()
        def presets():return jsonify(json.loads((root/'web/assets/sprite-motion-presets.json').read_text(encoding='utf-8')))

        @app.get('/api/mcp/jobs')
        @auth()
        def mcp_jobs():
            try:limit=min(50,max(1,int(request.args.get('limit',12))))
            except ValueError:raise ValueError('개수는 정수입니다.')
            with db() as con:rows=con.execute('''SELECT * FROM jobs WHERE user_id=? AND COALESCE(json_extract(payload,'$.jobType'),'video')='video'
              ORDER BY created DESC LIMIT ?''',(request.team_user['id'],limit)).fetchall()
            return jsonify(jobs=[dict(jobId=r['id'],state=r['state'],created=r['created'],title=json.loads(r['payload']).get('resultTitle'),
                action=json.loads(r['payload']).get('animationType'),message=json.loads(r['result'] or '{}').get('message'),
                hasReference=(engine.RESULT_ROOT/r['id']/'reference_prepared.png').is_file()) for r in rows])

        @app.get('/api/mcp/jobs/<jid>/reference')
        @auth()
        def mcp_reference(jid):
            if not owned(jid,request.team_user['id']):return jsonify(error='스프라이트를 찾을 수 없습니다.'),404
            folder=(engine.RESULT_ROOT/jid).resolve()
            if not folder.is_relative_to(engine.RESULT_ROOT.resolve()):raise ValueError('원화 경로를 확인하세요.')
            source=folder/'reference_source.png';prepared=False
            if not source.is_file():source=folder/'reference_prepared.png';prepared=True
            if not source.is_file():return jsonify(error='보존된 원화가 없습니다. 이미지를 첨부하세요.'),404
            response=send_file(source,mimetype='image/png');response.headers['X-Sprite-Prepared-Reference']=str(prepared).lower()
            return response

        @app.get('/api/mcp/jobs/<jid>/result')
        @auth()
        def mcp_result(jid):
            row=owned(jid,request.team_user['id'])
            if not row:return jsonify(error='스프라이트를 찾을 수 없습니다.'),404
            p=json.loads(row['payload']);r=json.loads(row['result'] or '{}')
            key=getattr(request,'mcp_token',None)
            files=result_files(row) if row['state']=='complete' else {}
            kinds=list(files)
            if 'spriteSheet' in files:kinds+=['gif','bundle']
            return jsonify(jobId=jid,state=row['state'],message=r.get('message'),warning=r.get('warning'),
                settings={k:v for k,v in p.items() if k not in ('imageData','maskData')},frameCount=r.get('frameCount'),
                sheetTimingMs=r.get('sheetTimingMs'),expiresIn=3600,
                downloads={k:download_url(key,jid,k) for k in kinds} if key else {},
                resultPage=os.environ.get('SPRITE_PUBLIC_ORIGIN',PUBLIC_ORIGIN).rstrip('/')+'/#/jobs/'+jid)

        @app.get('/mcp-download/<ticket>')
        def download(ticket):
            try:claim=signer.loads(ticket,max_age=3600)
            except (BadSignature,SignatureExpired):return jsonify(error='다운로드 링크가 만료되었거나 잘못됐습니다. MCP에서 결과를 다시 조회하세요.'),401
            with db() as con:
                key=con.execute('SELECT t.*,u.password,u.state FROM mcp_tokens t JOIN users u ON u.id=t.user_id WHERE t.id=?',(claim['key'],)).fetchone()
            if not key or key['revoked'] or key['expires']<=time.time() or key['state']!='approved' or not secrets.compare_digest(key['pwv'],fingerprint(key)):
                return jsonify(error='연결이 해제되었습니다.'),401
            row=owned(claim['jid'],key['user_id'])
            if not row or row['state']!='complete':return jsonify(error='완료된 결과가 없습니다.'),404
            files=result_files(row);kind=claim['kind']
            if kind in files:return send_file(files[kind],as_attachment=True,conditional=True)
            if kind=='gif':
                # Reuse the site's timing/alpha-aware encoder with a trusted user context.
                request.team_user=dict(id=key['user_id'],role='user')
                return app.view_functions['job_sheet_gif'].__wrapped__(row['id'])
            if kind=='bundle':
                output=io.BytesIO()
                with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as archive:
                    for name,path in files.items():archive.write(path,path.name)
                    archive.writestr('settings.json',json.dumps({k:v for k,v in json.loads(row['payload']).items() if k not in ('imageData','maskData')},ensure_ascii=False,indent=2))
                    archive.writestr('timing.json',json.dumps({k:json.loads(row['result']).get(k) for k in ('frameCount','sheetTimingMs','gameExport')},indent=2))
                output.seek(0)
                return send_file(output,mimetype='application/zip',as_attachment=True,download_name='sprite-'+row['id'][:8]+'.zip')
            return jsonify(error='결과 파일이 없습니다.'),404

        @app.route('/mcp',methods=['GET','POST','DELETE'])
        def proxy():
            # Stateless, JSON-only MCP has no server notification stream or
            # session to delete. A legacy client's optional GET event stream
            # would otherwise occupy a synchronous web worker indefinitely.
            # The MCP HTTP transport explicitly allows 405 when GET streaming
            # is not supported; clients continue using ordinary POST requests.
            if request.method!='POST':
                return Response('This stateless MCP endpoint accepts POST only.',405,{'Allow':'POST'})
            origin=request.headers.get('Origin')
            allowed={request.host_url.rstrip('/'),os.environ.get('SPRITE_PUBLIC_ORIGIN',PUBLIC_ORIGIN).rstrip('/')}
            if origin and origin.rstrip('/') not in allowed:return jsonify(error='허용되지 않은 요청 출처입니다.'),403
            if not request.headers.get('Authorization','').startswith('Bearer '):
                return Response('MCP bearer token required',401,{'WWW-Authenticate':'Bearer'})
            # Modern MCP mirrors tool/prompt/resource names and annotated
            # arguments in transport headers. Forward them unchanged so the SDK
            # can validate header/body agreement; do not invent or repair them.
            headers={k:v for k,v in request.headers.items() if k.lower() in (
                'authorization','content-type','accept','mcp-protocol-version',
                'mcp-method','mcp-name','mcp-session-id') or k.lower().startswith('mcp-param-')}
            if not proxy_slots.acquire(blocking=False):
                return Response('MCP is busy. Retry shortly.',429,{'Retry-After':'2'})
            try:
                with requests.request(request.method,'http://127.0.0.1:'+str(app.config.get('MCP_PORT',7870))+'/mcp',
                    headers=headers,data=request.get_data(),timeout=(5,600),allow_redirects=False,stream=True) as response:
                    content_type=response.headers.get('Content-Type','')
                    body=request.get_json(silent=True) or {}
                    if not isinstance(body,dict):body={}
                    params=body.get('params')
                    app.logger.info('MCP response method=%s name=%s status=%s contentType=%s',
                        str(body.get('method',''))[:80],str(params.get('name','') if isinstance(params,dict) else '')[:100],
                        response.status_code,content_type)
                    if content_type.lower().startswith('text/event-stream'):
                        # Some client/protocol paths return a POST SSE response
                        # even on a JSON-configured server. Read the matching
                        # JSON-RPC result, then close the stream. Waiting for EOF
                        # instead can wait forever on keepalive comments.
                        if 'id' not in body:return Response(status=202)
                        data_lines=[];size=0;deadline=time.monotonic()+600
                        for line in response.iter_lines(chunk_size=1024):
                            if time.monotonic()>deadline:raise requests.Timeout('MCP response deadline')
                            size+=len(line)
                            if size>30*1024*1024:raise requests.RequestException('MCP response too large')
                            if line.startswith(b'data:'):data_lines.append(line[5:].lstrip())
                            elif not line and data_lines:
                                try:message=json.loads(b'\n'.join(data_lines))
                                except (ValueError,UnicodeError):message=None
                                data_lines=[]
                                if isinstance(message,dict) and message.get('id')==body['id'] and ('result' in message or 'error' in message):
                                    return Response(json.dumps(message),response.status_code,content_type='application/json')
                        return jsonify(error='MCP 응답이 결과 없이 종료됐습니다. 같은 작업 ID로 다시 확인하세요.'),502
                    if 'application/json' in content_type.lower():
                        # A chunked JSON response can also keep its connection
                        # alive after its one complete document. Do not wait
                        # for EOF once the JSON-RPC reply has arrived.
                        chunks=[];size=0;deadline=time.monotonic()+600
                        for chunk in response.iter_content(chunk_size=1024):
                            if time.monotonic()>deadline:raise requests.Timeout('MCP response deadline')
                            chunks.append(chunk);size+=len(chunk)
                            if size>30*1024*1024:raise requests.RequestException('MCP response too large')
                            try:message=json.loads(b''.join(chunks))
                            except (ValueError,UnicodeError):continue
                            if isinstance(message,dict):
                                return Response(json.dumps(message),response.status_code,content_type='application/json')
                        return Response(b''.join(chunks),response.status_code,content_type=content_type)
                    return Response(response.content,response.status_code,{k:v for k,v in response.headers.items() if k.lower() in ('content-type','www-authenticate','mcp-protocol-version','mcp-session-id')})
            except requests.RequestException:return jsonify(error='MCP 응답을 받지 못했습니다. 같은 작업 ID로 다시 확인하세요.'),503
            finally:proxy_slots.release()

    return dict(authenticate=authenticate,register=register,issue=issue,verify=verify)
