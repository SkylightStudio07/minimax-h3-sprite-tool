"""Motion cold-start regressions. Real queue/worker, mocked engines; no GPU inference."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from werkzeug.security import generate_password_hash
import team_server as server


class VideoQueueStartupTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.data=Path(self.tmp.name)
        self.license_patch=patch.object(server.engine,'LICENSE_MARKER',self.data/'license-ok');self.license_patch.start();(self.data/'license-ok').touch()
        self.app=server.create_app(self.data,rigging_runner=lambda *_:None)
        self.thread=None;self.original_update=server.engine.update_job
        self.jid='e'*32
        with closing(sqlite3.connect(self.data/'team.sqlite3')) as con,con:
            con.execute('INSERT INTO users VALUES(?,?,?,?,?,?,?)',(1,'motion-test','test',generate_password_hash('test-password-123'),'approved','admin',time.time()))
            con.execute('INSERT INTO jobs VALUES(?,?,?,?,?,?,?)',(self.jid,1,'queued',1,1,
                json.dumps(dict(jobType='video',imageData='private-test-pixels')),json.dumps(dict(message='모션 대기 중'))))

    def tearDown(self):
        self.stop();server.engine.update_job=self.original_update;self.license_patch.stop();self.tmp.cleanup()

    def stop(self):
        self.app.stop_worker()
        if self.thread:self.thread.join(timeout=4);self.assertFalse(self.thread.is_alive())

    def row(self):
        with closing(sqlite3.connect(self.data/'team.sqlite3')) as con:
            state,result=con.execute('SELECT state,result FROM jobs WHERE id=?',(self.jid,)).fetchone()
        return state,json.loads(result)

    def wait_state(self,wanted):
        deadline=time.monotonic()+4
        while time.monotonic()<deadline:
            state,result=self.row()
            if state==wanted:return result
            time.sleep(.02)
        self.fail(f'Expected {wanted}, got {self.row()}')

    @staticmethod
    def empty_queue(*args,**kwargs):
        return SimpleNamespace(raise_for_status=lambda:None,json=lambda:dict(queue_running=[],queue_pending=[]))

    def test_cold_engine_starts_and_reports_preparation_before_running(self):
        entered=threading.Event();release=threading.Event();ready=threading.Event();done=threading.Event()
        def boot():
            entered.set();release.wait(4);ready.set()
        def run(jid,p):
            self.assertTrue(ready.is_set());server.engine.update_job(jid,state='complete',message='done');done.set()
        with (patch.object(server.engine,'comfy_online',side_effect=ready.is_set),patch.object(server.engine,'start_comfy',side_effect=boot) as start,
             patch.object(server.engine,'run_job',side_effect=run),patch.object(server.engine.requests,'get',side_effect=self.empty_queue)):
            try:
                self.thread=self.app.start_worker();self.assertTrue(entered.wait(3))
                state,result=self.row();self.assertEqual(state,'queued');self.assertIn('모션 엔진을 켜고',result['message'])
                release.set();self.assertTrue(done.wait(3));self.wait_state('complete');start.assert_called_once()
            finally:release.set();self.stop()

    def test_failed_start_is_an_error_instead_of_infinite_queued(self):
        with (patch.object(server.engine,'comfy_online',return_value=False),patch.object(server.engine,'start_comfy',side_effect=RuntimeError('runtime missing')),
             patch.object(server.engine,'run_job') as runner,patch.object(server.engine.requests,'get',side_effect=self.empty_queue)):
            try:
                self.thread=self.app.start_worker();result=self.wait_state('error')
                self.assertIn('준비하지 못했어요',result['message']);runner.assert_not_called()
            finally:self.stop()

    def test_cancel_during_startup_stays_cancelled_and_never_runs(self):
        entered=threading.Event();release=threading.Event();returned=threading.Event()
        def boot():entered.set();release.wait(4);returned.set()
        client=self.app.test_client();headers={'X-Sprite-Request':'1'}
        self.assertEqual(client.post('/api/login',json=dict(username='motion-test',password='test-password-123'),headers=headers).status_code,200)
        with (patch.object(server.engine,'comfy_online',return_value=False),patch.object(server.engine,'start_comfy',side_effect=boot),
             patch.object(server.engine,'run_job') as runner,patch.object(server.engine.requests,'get',side_effect=self.empty_queue)):
            try:
                self.thread=self.app.start_worker();self.assertTrue(entered.wait(3))
                self.assertEqual(client.post('/api/jobs/'+self.jid+'/cancel',json={},headers=headers).status_code,200)
                release.set();self.assertTrue(returned.wait(3));self.stop()
                self.assertEqual(self.row()[0],'cancelled');runner.assert_not_called()
            finally:release.set();self.stop()

    def test_other_gpu_job_waits_with_reason_then_resumes(self):
        busy=threading.Event();busy.set();observed=threading.Event();done=threading.Event()
        def queue(url,**kwargs):
            if url==server.rigging.COMFY_URL+'/queue' and busy.is_set():
                observed.set();return SimpleNamespace(raise_for_status=lambda:None,json=lambda:dict(queue_running=[['external-job']],queue_pending=[]))
            return self.empty_queue()
        def run(jid,p):server.engine.update_job(jid,state='complete',message='done');done.set()
        with (patch.object(server.engine,'comfy_online',return_value=True),patch.object(server.engine,'start_comfy') as start,
             patch.object(server.engine,'run_job',side_effect=run),patch.object(server.engine.requests,'get',side_effect=queue)):
            try:
                self.thread=self.app.start_worker();self.assertTrue(observed.wait(3))
                deadline=time.monotonic()+2
                while '다른 생성' not in self.row()[1]['message'] and time.monotonic()<deadline:time.sleep(.02)
                self.assertIn('다른 생성',self.row()[1]['message']);self.assertFalse(done.is_set())
                busy.clear();self.assertTrue(done.wait(3));start.assert_not_called()
            finally:self.stop()


if __name__=='__main__':unittest.main()
