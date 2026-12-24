"""Desktop one-click launcher for the site/MCP, sprite motion and Live2D.

Windows processes run hidden and outlive this launcher. No new jobs are added.
--all also starts the image engine. Use --no-browser for a CLI check;
worker flags are internal subprocesses.
"""
from __future__ import annotations

import argparse
import ctypes
from datetime import datetime
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
PYTHON = ROOT / '.venv' / 'Scripts' / 'python.exe'
SITE_URL = 'http://127.0.0.1:7866'
RIG_URL = 'http://127.0.0.1:8190'
MOTION_URL = 'http://127.0.0.1:8189'
IMAGE_URL = 'http://127.0.0.1:8191'


def healthy(url: str) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=2) as response:
            return response.status == 200
    except (OSError, urllib.error.URLError):
        return False


def port_open(port: int) -> bool:
    try:
        with socket.create_connection(('127.0.0.1', port), timeout=1):
            return True
    except OSError:
        return False


def available_memory() -> int:
    class MemoryStatus(ctypes.Structure):
        _fields_ = [('length', ctypes.c_ulong), ('load', ctypes.c_ulong)] + [
            (name, ctypes.c_ulonglong) for name in (
                'total_physical', 'available_physical', 'total_page', 'available_page',
                'total_virtual', 'available_virtual', 'available_extended')]
    state = MemoryStatus()
    state.length = ctypes.sizeof(state)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(state)):
        raise OSError('메모리 상태를 확인할 수 없습니다.')
    return state.available_physical


def spawn(arguments: list[str], log_name: str, environment: dict) -> subprocess.Popen:
    logs = ROOT / 'logs'
    logs.mkdir(exist_ok=True)
    with (logs / (log_name + '.stdout.log')).open('ab', buffering=0) as stdout, \
         (logs / (log_name + '.stderr.log')).open('ab', buffering=0) as stderr:
        marker = ('\n--- '+datetime.now().isoformat(timespec='seconds')+' ---\n').encode()
        stdout.write(marker); stderr.write(marker)
        return subprocess.Popen(
            [str(PYTHON), '-u', *arguments], cwd=ROOT, env=environment,
            stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
            creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP,
            close_fds=True)


def wait_ready(url: str, timeout: int, process: subprocess.Popen | None, label: str) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if healthy(url):
            return
        if process is not None and process.poll() is not None:
            # Another launcher may have won the service's own instance lock.
            if healthy(url):
                return
            raise RuntimeError(label+'가 시작 중 종료됐습니다.')
        time.sleep(1)
    raise TimeoutError(label+' 준비 시간이 초과됐습니다. 기존 실행 중인 작업은 종료하지 않았습니다.')


def start(no_browser: bool, everything: bool = False) -> None:
    import msvcrt
    steps = 4 if everything else 3
    from dotenv import load_dotenv
    load_dotenv(ROOT / '.env', override=False)
    if not PYTHON.is_file():
        raise FileNotFoundError('실행 파일을 찾을 수 없습니다: '+str(PYTHON))
    (ROOT / 'data').mkdir(exist_ok=True)
    # Separate from the server's own lifetime lock: repeated double clicks must
    # not launch two rigging boot processes during a cold start.
    with (ROOT / 'data' / 'site-live2d-launch.lock').open('a+b') as lock:
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            print('이미 다른 창에서 시작하고 있어요. 준비가 끝날 때까지 기다려 주세요.', flush=True)
            return
        try:
            environment = os.environ.copy()
            environment.update(SPRITE_SKIP_COMFY='1', SPRITE_HTTPS='1', SPRITE_PORT='7866', PYTHONUTF8='1')
            print(f'[1/{steps}] 사이트 서버를 확인하고 있어요…', flush=True)
            if not healthy(SITE_URL+'/api/gallery?size=1'):
                process = None if port_open(7866) else spawn(['team_server.py'], 'oneclick-site', environment)
                wait_ready(SITE_URL+'/api/gallery?size=1', 45, process, '사이트 서버')
            print('사이트 서버 준비 완료', flush=True)

            print(f'[2/{steps}] 스프라이트 모션 엔진을 확인하고 있어요…', flush=True)
            if not healthy(MOTION_URL+'/system_stats'):
                process = spawn([str(Path(__file__).resolve()), '--motion-worker'], 'oneclick-motion', environment)
                wait_ready(MOTION_URL+'/system_stats', 160, process, '모션 엔진')
            print('스프라이트 모션 엔진 준비 완료', flush=True)

            print(f'[3/{steps}] Live2D 엔진을 확인하고 있어요. 처음에는 약 2분 걸릴 수 있어요…', flush=True)
            if not healthy(RIG_URL+'/system_stats'):
                process = None
                if not port_open(8190):
                    if available_memory() < 2 * 1024**3:
                        raise RuntimeError('여유 메모리가 2GB 미만입니다. 사용하지 않는 앱을 저장 후 닫고 다시 눌러 주세요.')
                    process = spawn([str(Path(__file__).resolve()), '--rigging-worker'], 'oneclick-live2d', environment)
                wait_ready(RIG_URL+'/system_stats', 150, process, 'Live2D 엔진')
            print('Live2D 엔진 준비 완료', flush=True)
            if everything:
                print('[4/4] 원화 이미지 엔진을 확인하고 있어요…', flush=True)
                if not healthy(IMAGE_URL+'/system_stats'):
                    process = None
                    if not port_open(8191):
                        if available_memory() < 2 * 1024**3:
                            raise RuntimeError('여유 메모리가 2GB 미만입니다. 사용하지 않는 앱을 저장 후 닫고 다시 눌러 주세요.')
                        process = spawn([str(Path(__file__).resolve()), '--image-worker'], 'oneclick-image', environment)
                    wait_ready(IMAGE_URL+'/system_stats', 150, process, '원화 이미지 엔진')
                print('원화 이미지 엔진 준비 완료', flush=True)
            names = '사이트·스프라이트·Live2D·원화 엔진이' if everything else '사이트·스프라이트·Live2D가'
            print('\n'+names+' 모두 켜졌어요. 이 창은 닫아도 됩니다.', flush=True)
            if not no_browser:
                public = os.environ.get('SPRITE_PUBLIC_ORIGIN', 'https://bcsd-nai.mywire.org:18444').rstrip('/')
                webbrowser.open(public+('/' if everything else '/#/create/rig'))
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--no-browser', action='store_true')
    parser.add_argument('--all', action='store_true', help='원화 이미지 엔진까지 모두 켭니다.')
    parser.add_argument('--image-worker', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--rigging-worker', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--motion-worker', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    try:
        if args.motion_worker:
            sys.path.insert(0, str(ROOT))
            import idle_tool
            idle_tool.start_comfy()
        elif args.rigging_worker:
            sys.path.insert(0, str(ROOT))
            import rigging_engine
            rigging_engine.start_comfy()
        elif args.image_worker:
            sys.path.insert(0, str(ROOT))
            import image_soya
            image_soya.start_server()
        else:
            start(args.no_browser, args.all)
        return 0
    except Exception as error:
        print('\n켜는 중 문제가 생겼어요: '+str(error), file=sys.stderr, flush=True)
        print('오류 로그: '+str(ROOT/'logs'/'oneclick-site.stderr.log'), file=sys.stderr, flush=True)
        print('Live2D 로그: '+str(ROOT/'logs'/'oneclick-live2d.stderr.log'), file=sys.stderr, flush=True)
        print('원화 로그: '+str(ROOT/'logs'/'oneclick-image.stderr.log'), file=sys.stderr, flush=True)
        print('모션 로그: '+str(ROOT/'logs'/'oneclick-motion.stderr.log'), file=sys.stderr, flush=True)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
