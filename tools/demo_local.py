#!/usr/bin/env python3
"""Two disposable, loopback-only communities. Simulates state, not camera accuracy."""
import argparse
import json
import os
import sys
import tempfile
import threading
import time
from contextlib import ExitStack
from pathlib import Path
from urllib.request import ProxyHandler, build_opener


HOST = '127.0.0.1'
SITES = {'a': '演示 · 春江苑', 'b': '演示 · 秋水庭'}
SCENES = {'free': 'available', 'full': 'full', 'offline': 'unverified'}


def simulate(ctx, scene):
    if not ctx.db.demo_mode:
        raise RuntimeError('只允许对演示工作区模拟状态')
    ctx.recommender.clear_locks()
    now = time.time()
    for spot in ctx.db.list_spots():
        free = scene != 'full' and spot['spot_id'] == 'B3-01'
        ctx.db.update_spot_state(spot['spot_id'], {
            'status': 'FREE' if free else 'OCCUPIED', 'free_units': int(free),
            'occupied_units': int(spot['capacity']) - int(free), 'last_engine': 'seed',
            'pending_status': None, 'pending_free_units': None, 'pending_since': None,
            'last_reason': '本机演示，不是真实抓拍', 'last_seen_at': now - (601 if scene == 'offline' else 0),
        })


def run(tmp, check):
    # Set before importing app modules. Do not open the checkout's data or start camera/network workers.
    for key in list(os.environ):
        if key.startswith(('PARKING_', 'VOICE_', 'PUBLIC_', 'VLM_', 'AZURE_', 'OPENCLAW_', 'PROPERTY_', 'SPOT_')):
            del os.environ[key]
    os.environ.update(PARKING_DATA_DIR=tmp, IGNORE_RUNTIME_SETTINGS='1', PARKING_PROCESS_ROLE='web',
                      PARKING_DEMO_MODE='0', PYTHONDONTWRITEBYTECODE='1')
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from app.config import DATA_DIR, config_manager
    from app.database import Database
    from app.server import (ParkingAppContext, create_http_server, create_mobile_http_server,
                            create_voice_http_server)
    if DATA_DIR != Path(tmp).resolve():
        raise RuntimeError('临时数据目录未生效，停止演示')
    config_manager.update({'vlm': {'mode': 'local_only'}, 'offline_timeout_seconds': 600,
                           'voice_gateway': {'llm_qa_enabled': False, 'asr_enabled': False}})
    with ExitStack() as stack:
        root = ParkingAppContext(Database())
        reg = root.ensure_workspace_registry()
        # Admin owns registry shutdown; close it after the two read-facing servers.
        urls = {}
        for name, factory in (('管理', create_http_server), ('手机', create_mobile_http_server),
                              ('语音', create_voice_http_server)):
            srv = factory(HOST, 0, root)
            stack.callback(srv.server_close)
            threading.Thread(target=srv.serve_forever, args=(0.05,), daemon=True).start()
            stack.callback(srv.shutdown)
            urls[name] = f'http://{HOST}:{srv.server_port}'
        print('仅本机模拟，非实拍。数据退出后清除。默认站未配置，管理入口：', urls['管理'])
        for sid, label in SITES.items():
            reg.create_workspace({'workspace_id': sid, 'name': label, 'template_mode': 'demo',
                                  'default_unit_id': '3-1'})
            simulate(reg.get_context(sid), 'free' if sid == 'a' else 'full')
            print(f"{sid} {label}：手机 {urls['手机']}/w/{sid}/  语音 {urls['语音']}/w/{sid}/")
        if check:
            opener = build_opener(ProxyHandler({}))
            for scene in ('free', 'full', 'offline', 'free'):
                simulate(reg.get_context('a'), scene)
                for sid, expected in (('a', SCENES[scene]), ('b', 'full')):
                    for role, path in (('手机', 'mobile/overview?unit_id=3-1'),
                                       ('语音', 'voice/brief?unit=3-1&poll=1&include_map=1')):
                        with opener.open(f'{urls[role]}/w/{sid}/api/{path}', timeout=5) as response:
                            body = json.load(response)
                        if not body['demo_mode'] or body['workspace_id'] != sid or body['availability'] != expected:
                            raise RuntimeError(f'{sid} {role} 应为 {expected}，实际为 {body["availability"]}')
                print(f'通过：A = {scene}，B = full，手机与语音一致。')
            return
        print('a free = 最后一个空位；a full = 全满；a offline = 采集超时；b 同理。10 分钟后需重新模拟。')
        while True:
            line = input('输入小区和场景，或 q 退出 > ').strip().lower()
            if line in ('q', 'quit', 'exit'):
                break
            parts = line.split()
            if len(parts) != 2 or parts[0] not in SITES or parts[1] not in SCENES:
                print('格式：[a|b] [free|full|offline]')
                continue
            simulate(reg.get_context(parts[0]), parts[1])
            print('已更新，请刷新页面或等待轮询。')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='自动跑双站点三种状态和恢复，然后退出')
    args = parser.parse_args()
    try:
        with tempfile.TemporaryDirectory(prefix='parking-demo-') as tmp:
            run(tmp, args.check)
    except (KeyboardInterrupt, EOFError):
        pass
