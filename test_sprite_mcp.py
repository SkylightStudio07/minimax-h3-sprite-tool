"""Security/queue regressions and real MCP transport test, isolated from GPU and production data."""
import asyncio
import base64
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import io
import json
from pathlib import Path
import socket
import sqlite3
import tempfile
import threading
import time
import unittest
from unittest.mock import patch, MagicMock

from PIL import Image
from werkzeug.security import generate_password_hash
from waitress import create_server
import httpx2
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client
import uvicorn
import team_server
import sprite_mcp
from sprite_mcp_access import MCP_PROXY_MAX_INFLIGHT


class McpTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        self.app=team_server.create_app(self.root,runner=lambda *_:None)
        self.storage=patch.object(team_server.engine,'RESULT_ROOT',self.root/'results');self.storage.start()
        with closing(sqlite3.connect(self.root/'team.sqlite3')) as con, con:
            for uid in (1,2):con.execute('INSERT INTO users VALUES(?,?,?,?,?,?,?)',(uid,'user'+str(uid),'테스트',generate_password_hash('test-password-123'),'approved','admin' if uid==1 else 'user',time.time()))
        self.user=self.user_row(1)
        self.key=self.app.extensions['sprite_mcp_access']['issue'](self.user,'test',7)
        self.headers={'Authorization':'Bearer '+self.key['token'],'X-Sprite-Request':'1','Idempotency-Key':'test-request-001'}
        self.client=self.app.test_client()
        b=io.BytesIO();Image.new('RGBA',(32,48),'red').save(b,format='PNG')
        self.image='data:image/png;base64,'+base64.b64encode(b.getvalue()).decode()
        self.payload=dict(imageData=self.image,duration=3,width=768,height=768,frameCount=8,samplingMode='quality',removeBackground=False,animationType='idle',prompt='A small idle.',loop=True)

    def tearDown(self):self.storage.stop();self.tmp.cleanup()
    def user_row(self,uid):
        with closing(sqlite3.connect(self.root/'team.sqlite3')) as con, con:
            con.row_factory=sqlite3.Row;return con.execute('SELECT * FROM users WHERE id=?',(uid,)).fetchone()
    def submit(self,headers=None,payload=None):return self.client.post('/api/generate',json=payload or self.payload,headers=headers or self.headers)
    def completed(self,uid=1):
        jid=('a' if uid==1 else 'b')*32;folder=self.root/'results'/jid;folder.mkdir(parents=True,exist_ok=True)
        Image.new('RGBA',(64,48),'red').save(folder/'sheet.png')
        p=dict(jobType='video',frameCount=2,width=32,height=48,animationType='idle',loop=True)
        r=dict(spriteSheet=f'/outputs/results/{jid}/sheet.png',frameCount=2,sheetTimingMs=[100,100])
        with closing(sqlite3.connect(self.root/'team.sqlite3')) as con, con:con.execute('INSERT INTO jobs VALUES(?,?,?,?,?,?,?)',(jid,uid,'complete',1,1,json.dumps(p),json.dumps(r)))
        return jid

    def test_auth_scope_and_cross_account_boundaries(self):
        self.assertEqual(self.client.get('/api/mcp/identity').status_code,401)
        self.assertEqual(self.client.get('/api/mcp/identity',headers={'Authorization':'Bearer invalid'}).status_code,401)
        self.assertEqual(self.client.get('/api/users',headers=self.headers).status_code,403)
        self.assertEqual(self.client.get('/api/me/mcp-tokens',headers=self.headers).status_code,403)
        other=self.completed(2)
        for suffix in ('','/result','/reference'):
            path='/api/jobs/'+other if not suffix else '/api/mcp/jobs/'+other+suffix
            self.assertEqual(self.client.get(path,headers=self.headers).status_code,404)
        self.assertEqual(self.client.get('/api/mcp/jobs',headers=self.headers).json['jobs'],[])
        read=self.app.extensions['sprite_mcp_access']['issue'](self.user,'read',7,False)
        self.assertEqual(self.submit(self.headers|{'Authorization':'Bearer '+read['token']}).status_code,403)

    def test_optional_get_streams_never_consume_web_workers(self):
        with patch('sprite_mcp_access.requests.request') as upstream:
            for method in ('GET','DELETE'):
                response=self.client.open('/mcp',method=method,headers=self.headers)
                self.assertEqual(response.status_code,405)
                self.assertEqual(response.headers['Allow'],'POST')
            upstream.assert_not_called()

    def test_post_sse_stops_at_result_without_waiting_for_keepalive_eof(self):
        def lines():
            yield b'event: message'
            yield b'data: {"jsonrpc":"2.0","method":"notifications/progress","params":{}}'
            yield b''
            yield b'data: {"jsonrpc":"2.0","id":17,"result":{"ok":true}}'
            yield b''
            raise AssertionError('Proxy waited for stream EOF after receiving its result')
        response=MagicMock();response.__enter__.return_value=response
        response.headers={'Content-Type':'text/event-stream'};response.status_code=200
        response.iter_lines.return_value=lines()
        with patch('sprite_mcp_access.requests.request',return_value=response) as upstream:
            result=self.client.post('/mcp',json={'jsonrpc':'2.0','id':17,'method':'tools/call','params':{'name':'list_motion_presets'}},headers=self.headers)
            self.assertEqual(result.status_code,200);self.assertEqual(result.json['result'],{'ok':True})
            self.assertTrue(upstream.call_args.kwargs['stream'])
            response.__exit__.assert_called_once()

    def test_long_mcp_requests_leave_room_for_the_website(self):
        entered=threading.Barrier(MCP_PROXY_MAX_INFLIGHT+1);release=threading.Event()
        def blocked(*args,**kwargs):
            entered.wait(timeout=5);release.wait(timeout=5)
            response=MagicMock();response.__enter__.return_value=response
            response.status_code=200;response.headers={'Content-Type':'application/json'};response.iter_content.return_value=iter([b'{}'])
            return response
        def call():
            with self.app.test_client() as client:return client.post('/mcp',json={'id':1,'method':'tools/list'},headers=self.headers).status_code
        with patch('sprite_mcp_access.requests.request',side_effect=blocked),ThreadPoolExecutor(max_workers=MCP_PROXY_MAX_INFLIGHT) as pool:
            futures=[pool.submit(call) for _ in range(MCP_PROXY_MAX_INFLIGHT)]
            try:
                entered.wait(timeout=5)
                self.assertEqual(self.client.post('/mcp',json={'id':2,'method':'tools/list'},headers=self.headers).status_code,429)
                self.assertEqual(self.client.get('/api/gallery?size=1').status_code,200)
            finally:release.set()
            self.assertEqual([f.result(timeout=5) for f in futures],[200]*MCP_PROXY_MAX_INFLIGHT)

    def test_chunked_json_stops_at_complete_document_without_waiting_for_eof(self):
        def chunks():
            yield b'{"jsonrpc":"2.0","id":17,'
            yield b'"result":{"ok":true}}'
            raise AssertionError('Proxy waited for JSON connection EOF')
        response=MagicMock();response.__enter__.return_value=response
        response.headers={'Content-Type':'application/json'};response.status_code=200;response.iter_content.return_value=chunks()
        with patch('sprite_mcp_access.requests.request',return_value=response):
            result=self.client.post('/mcp',json={'jsonrpc':'2.0','id':17,'method':'tools/list'},headers=self.headers)
            self.assertEqual(result.status_code,200);self.assertEqual(result.json['result'],{'ok':True})
            response.__exit__.assert_called_once()

    def test_idempotent_submission_and_conflicting_reuse(self):
        first=self.submit();self.assertEqual(first.status_code,202,first.json)
        second=self.submit();self.assertEqual(second.json['jobId'],first.json['jobId']);self.assertTrue(second.json['reused'])
        self.assertEqual(self.submit(payload=self.payload|{'prompt':'Different motion'}).status_code,409)
        self.assertEqual(self.submit(self.headers|{'Idempotency-Key':''}).status_code,400)
        with closing(sqlite3.connect(self.root/'team.sqlite3')) as con, con:self.assertEqual(con.execute('SELECT count(*) FROM jobs').fetchone()[0],1)

    def test_simultaneous_retries_only_enqueue_once(self):
        def send(_):
            with self.app.test_client() as client:return client.post('/api/generate',json=self.payload,headers=self.headers).json['jobId']
        with ThreadPoolExecutor(max_workers=2) as pool:ids=list(pool.map(send,range(2)))
        self.assertEqual(ids[0],ids[1])

    def test_auto_canvas_matches_site_sizes_and_keeps_extreme_aspect_valid(self):
        for mode,expected in [('auto_fast',(416,608)),('auto_safe',(544,832)),('auto_quality',(640,960)),('auto_original',(256,256))]:
            self.assertEqual(sprite_mcp.auto_canvas(self.image,mode),expected)
        data=io.BytesIO();Image.new('RGB',(6000,30),'red').save(data,format='PNG')
        width,height=sprite_mcp.auto_canvas(base64.b64encode(data.getvalue()).decode(),'auto_quality')
        self.assertTrue(256<=width<=2048 and 256<=height<=2048)
        self.assertEqual(width%32,0);self.assertEqual(height%32,0);self.assertLessEqual(width*height,1100000)

    def test_revoke_expiry_and_password_change(self):
        for change in ('revoked','expires','password'):
            key=self.app.extensions['sprite_mcp_access']['issue'](self.user,'key',7)
            with closing(sqlite3.connect(self.root/'team.sqlite3')) as con, con:
                if change=='password':con.execute('UPDATE users SET password=? WHERE id=1',(generate_password_hash('new-password-123'),))
                else:con.execute(f'UPDATE mcp_tokens SET {change}=? WHERE id=?',(1,key['id']))
            self.assertEqual(self.client.get('/api/mcp/identity',headers={'Authorization':'Bearer '+key['token']}).status_code,401)

    def test_signed_downloads_gif_bundle_tamper_and_revocation(self):
        jid=self.completed();result=self.client.get('/api/mcp/jobs/'+jid+'/result',headers=self.headers)
        self.assertEqual(result.status_code,200,result.json)
        links=result.json['downloads']
        from urllib.parse import urlsplit
        paths={k:urlsplit(v).path for k,v in links.items()}
        sheet=self.client.get(paths['spriteSheet']);self.assertEqual(sheet.status_code,200);sheet.close()
        gif=self.client.get(paths['gif']);self.assertEqual(gif.status_code,200);self.assertTrue(gif.data.startswith(b'GIF'));gif.close()
        bundle=self.client.get(paths['bundle']);self.assertEqual(bundle.status_code,200);self.assertTrue(bundle.data.startswith(b'PK'));bundle.close()
        self.assertEqual(self.client.get(paths['spriteSheet']+'tamper').status_code,401)
        with closing(sqlite3.connect(self.root/'team.sqlite3')) as con, con:con.execute('UPDATE mcp_tokens SET revoked=1 WHERE id=?',(self.key['id'],))
        self.assertEqual(self.client.get(paths['spriteSheet']).status_code,401)

    def test_real_mcp_http_tools_submit_once_and_reject_wrong_equipment(self):
        # One web worker proves token checks AND tools do not recursively wait
        # for the worker that is already proxying the same MCP request.
        web=create_server(self.app,host='127.0.0.1',port=0,threads=1)
        base='http://127.0.0.1:'+str(web.effective_port)
        web_thread=threading.Thread(target=web.run,daemon=True);web_thread.start()
        sock=socket.socket();sock.bind(('127.0.0.1',0));port=sock.getsockname()[1];sock.close()
        self.app.config['MCP_PORT']=port
        mcp=sprite_mcp.build_server(base,base,backend_app=self.app)
        asgi=mcp.streamable_http_app(json_response=True,stateless_http=True,max_request_body_size=30*1024*1024)
        server=uvicorn.Server(uvicorn.Config(asgi,host='127.0.0.1',port=port,log_level='error',access_log=False))
        thread=threading.Thread(target=server.run,daemon=True);thread.start()
        async def run():
            async with httpx2.AsyncClient(headers={'Authorization':'Bearer '+self.key['token']}) as http:
                # Modern clients do not initialize a legacy session and mirror
                # the tool name in Mcp-Name. The proxy must preserve it, while
                # the SDK must still reject a genuinely mismatched header.
                envelope={'jsonrpc':'2.0','id':701,'method':'tools/call','params':{
                    'name':'list_motion_presets','arguments':{},'_meta':{
                    'io.modelcontextprotocol/protocolVersion':'2026-07-28',
                    'io.modelcontextprotocol/clientCapabilities':{},
                    'io.modelcontextprotocol/clientInfo':{'name':'modern-client-regression','version':'1'}}}}
                headers={'Accept':'application/json, text/event-stream','MCP-Protocol-Version':'2026-07-28',
                    'Mcp-Method':'tools/call','Mcp-Name':'list_motion_presets'}
                meta=envelope['params']['_meta']
                discovery=await http.post(base+'/mcp',json={'jsonrpc':'2.0','id':700,'method':'server/discover','params':{'_meta':meta}},
                    headers=headers|{'Mcp-Method':'server/discover'})
                capabilities=discovery.json()['result']['capabilities']
                for kind in ('tools','prompts','resources'):
                    self.assertFalse(capabilities.get(kind,{}).get('listChanged',False))
                self.assertFalse(capabilities.get('resources',{}).get('subscribe',False))
                # A stale client may still try the previously advertised
                # subscription channel; it must fail quickly, never hold a slot.
                listen=await http.post(base+'/mcp',json={'jsonrpc':'2.0','id':702,'method':'subscriptions/listen',
                    'params':{'notifications':{},'_meta':meta}},headers=headers|{'Mcp-Method':'subscriptions/listen'})
                self.assertEqual(listen.json()['error']['code'],-32601)
                modern=await http.post(base+'/mcp',json=envelope,headers=headers)
                self.assertNotIn('error',modern.json(),modern.json())
                self.assertFalse(modern.json()['result'].get('isError',False))
                mismatch=await http.post(base+'/mcp',json=envelope,headers=headers|{'Mcp-Name':'wrong_tool'})
                self.assertIn('mcp-name',mismatch.json()['error']['message'])
                async with streamable_http_client(base+'/mcp',http_client=http) as (read,write):
                    async with ClientSession(read,write) as session:
                        await session.initialize()
                        tools=await session.list_tools();self.assertEqual(len(tools.tools),9)
                        presets=await session.call_tool('list_motion_presets',{})
                        self.assertFalse(presets.is_error);self.assertEqual(len(presets.structured_content['presets']),11)
                        bad=await session.call_tool('create_sprite_animation',dict(request_id='mcp-test-0001',image_base64=self.image,preset_id='gun-single-shot',equipment='blade'))
                        self.assertTrue(bad.is_error)
                        args=dict(request_id='mcp-test-0001',image_base64=self.image,preset_id='quiet-idle',remove_background=False,sampling_mode='quality')
                        first=await session.call_tool('create_sprite_animation',args);self.assertFalse(first.is_error,first)
                        second=await session.call_tool('create_sprite_animation',args);self.assertEqual(first.structured_content['jobId'],second.structured_content['jobId'])
                        self.assertEqual(first.structured_content['resolvedSettings']['motionPadding'],20)
                        auto=await session.call_tool('create_sprite_animation',args|dict(request_id='mcp-size-auto-01',size_mode='auto_quality',
                            width=512,height=512,motion_padding=10,frame_count=8,duration=5))
                        self.assertFalse(auto.is_error,auto)
                        auto_id=auto.structured_content['jobId']
                        with closing(sqlite3.connect(self.root/'team.sqlite3')) as con:
                            saved=json.loads(con.execute('SELECT payload FROM jobs WHERE id=?',(auto_id,)).fetchone()[0])
                        self.assertEqual((saved['width'],saved['height'],saved['motionPadding'],saved['frameCount'],saved['duration']),(640,960,10,8,5))
                        wide=await session.call_tool('create_sprite_animation',args|dict(request_id='mcp-padding-wide-01',motion_padding=58))
                        self.assertFalse(wide.is_error,wide)
                        with closing(sqlite3.connect(self.root/'team.sqlite3')) as con:
                            saved=json.loads(con.execute('SELECT payload FROM jobs WHERE id=?',(wide.structured_content['jobId'],)).fetchone()[0])
                        self.assertEqual(saved['motionPadding'],58)
                        invalid=await session.call_tool('create_sprite_animation',args|dict(request_id='mcp-padding-bad-01',motion_padding=15))
                        self.assertTrue(invalid.is_error)
        try:
            for _ in range(100):
                if server.started:break
                time.sleep(.05)
            asyncio.run(run())
        finally:
            server.should_exit=True;thread.join(timeout=10);web.close();web_thread.join(timeout=5)


if __name__=='__main__':unittest.main()
