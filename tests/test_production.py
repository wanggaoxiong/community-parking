"""No real data, camera, cloud services or host-side ports required."""
import atexit
import json
import os
import secrets
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

_BOOT_DIR = tempfile.TemporaryDirectory()
atexit.register(_BOOT_DIR.cleanup)
os.environ.setdefault('PARKING_DATA_DIR', _BOOT_DIR.name)
os.environ.setdefault('IGNORE_RUNTIME_SETTINGS', '1')

import cv2
import numpy as np

from app.config import ConfigManager, config_manager
from app.database import Database
from app.server import (ParkingAppContext, _build_mobile_overview_payload,
                        create_http_server, create_mobile_http_server, create_voice_http_server)


class ProductionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = str(Path(tmp.name) / 'parking.db')
        env = patch.dict(os.environ, PARKING_PROCESS_ROLE='all', PARKING_DEMO_MODE='0', PARKING_STRICT_MODE='0')
        env.start()
        self.addCleanup(env.stop)
        cfg = config_manager.get()
        cfg.update(offline_timeout_seconds=600, soft_lock_ttl_seconds=40, admin_token='')
        cfg['vlm'].update(mode='local_only', api_key='', base_url='')
        cfg['voice_gateway'].update(access_token='', weixin_enabled=False)
        fixture = patch.object(config_manager, '_config', cfg)
        fixture.start()
        self.addCleanup(fixture.stop)

    def context(self, **options):
        db = Database(self.path, **options)
        ctx = ParkingAppContext(db)
        self.addCleanup(db.close)
        return ctx

    def single(self, age=0):
        # Re-open a legacy demo volume with production settings, no destructive migration.
        Database(self.path, seed_default=True).close()
        ctx = self.context(seed_default=False)
        seen = time.time() - age
        for sp in ctx.db.list_spots():
            free = sp['spot_id'] == 'B3-01'
            ctx.db.update_spot_state(sp['spot_id'], dict(last_seen_at=seen, last_engine='vision',
                status='FREE' if free else 'OCCUPIED', free_units=int(free), occupied_units=int(not free)))
        return ctx

    def serve(self, srv):
        thread = threading.Thread(target=srv.serve_forever, args=(0.05,), daemon=True)
        thread.start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        return f'http://127.0.0.1:{srv.server_port}'

    def get(self, url):
        with build_opener(ProxyHandler({})).open(url, timeout=5) as r:
            return json.load(r)

    def test_empty_production_database_and_three_ports(self):
        ctx = self.context()
        self.assertEqual(ctx.db.list_spots(), [])
        for factory, url in ((create_http_server, '/api/overview'),
                             (create_mobile_http_server, '/api/mobile/overview'),
                             (create_voice_http_server, '/api/voice/brief?include_map=1')):
            base = self.serve(factory('127.0.0.1', 0, ctx))
            data = self.get(base + url)
            self.assertEqual(data['total_effective_free'], 0)
            self.assertEqual(data['availability'], 'not_configured')
            if 'recommendation' in data:
                self.assertIsNone(data['recommendation']['primary'])
            if 'single_text' in data:
                self.assertNotIn('满', data['single_text'])
                self.assertFalse(data['map_overview']['recommendation']['has_recommendation'])

    def test_legacy_seed_not_live_and_setup_is_not_an_observation(self):
        demo = self.context(seed_default=True)
        self.assertTrue(_build_mobile_overview_payload(demo)['recommendation']['has_recommendation'])
        demo.db.close()
        live = self.context(seed_default=False)
        for engine in ('seed', 'calibration', 'scaffold', 'map_editor', 'OpenCV_Perspective_Auto',
                       'OpenCV_Auto (fallback)', 'Azure/VLM (model) + geometry'):
            live.db.update_spot_state('B3-01', {'last_engine':engine})
            ov = _build_mobile_overview_payload(live)
            self.assertEqual(ov['total_effective_free'], 0, engine)
            self.assertEqual(ov['recommendation']['availability'], 'unverified')
        self.assertEqual(len(live.db.list_spots()), 14)

    def test_reference_upload_and_benchmark_cannot_revive_live_guidance(self):
        ctx = self.single()
        cam = 'CAM_3F_WIN'
        spots = ctx.db.list_spots(camera_id=cam)
        self.assertTrue(ctx.recommender.recommend('3-1', acquire_lock=False)['has_recommendation'])
        ctx.db.save_camera_spots(cam, 'Z_BLDG3_EAST', spots, 1280, 720)
        self.assertTrue(all(sp['last_seen_at'] is None for sp in ctx.db.list_spots(camera_id=cam)))
        jpg = cv2.imencode('.jpg', np.full((720, 1280, 3), 115, np.uint8))[1].tobytes()
        bench = ctx.vision.benchmark_dual_layer_bytes(cam, jpg, sync_db=True, repeats=1)
        self.assertFalse(bench['synced_db'])
        self.assertEqual(ctx.recommender.recommend('3-1')['availability'], 'unverified')

    def test_stale_independent_of_query_order_and_recovery(self):
        ctx = self.single(age=601)
        base = self.serve(create_mobile_http_server('127.0.0.1', 0, ctx))
        for path in ('recommend', 'overview', 'recommend'):
            data = self.get(base + '/api/mobile/' + path + '?unit_id=3-1')
            rec = data.get('recommendation', data)
            self.assertFalse(rec['has_recommendation'])
            self.assertEqual(rec['availability'], 'unverified')
            self.assertIsNone(rec['recommended_route'])
        for role in ('resident','visitor','tenant'):
            brief = ctx.voice_gateway.build_voice_brief('3-1', actor_role=role, channel='web_poll')
            self.assertNotIn('满', brief['speech_text'])
            self.assertEqual(brief['availability'], 'unverified')
        ctx.db.update_spot_state('B3-01', {'last_seen_at':time.time(),'status':'FREE','free_units':1})
        recovered = self.get(base + '/api/mobile/recommend?unit_id=3-1')
        self.assertTrue(recovered['has_recommendation'])
        self.assertGreater(recovered['valid_until'], time.time())

    def test_exclude_last_and_distinguish_full_from_unverified(self):
        ctx = self.single()
        r = ctx.recommender
        first = r.recommend('3-1', acquire_lock=False)['primary']
        result = r.recommend('3-1', exclude_groups=[first.get('group_code') or first['zone_id']])
        self.assertIsNone(result['primary'])
        self.assertEqual(result['availability'], 'no_alternative')
        self.assertEqual(r.list_active_locks(), [])
        ctx.db.update_spot_state('B3-01', {'status':'OCCUPIED','free_units':0,'occupied_units':1})
        self.assertEqual(r.recommend('3-1')['availability'], 'full')
        ctx.db.update_spot_state('B3-01', {'last_seen_at':None})
        self.assertEqual(r.recommend('3-1')['availability'], 'unverified')

    def test_simultaneous_dispatch_retry_expiry_and_preview(self):
        ctx = self.single()
        r = ctx.recommender
        for count in (1, 8, 32):
            r.clear_locks()
            gate = threading.Barrier(count, timeout=10)
            def take(i):
                gate.wait()
                return r.recommend('3-1', lock_owner_key=f'car:{i}')
            with ThreadPoolExecutor(count) as pool:
                results = list(pool.map(take, range(count)))
            taken = [d['lock_created'] for d in results if d.get('lock_created')]
            self.assertEqual(len(taken), 1, count)
            self.assertEqual(len(r.list_active_locks()), 1)
            self.assertEqual(r.recommend('3-1', acquire_lock=False)['availability'], 'in_transit')
            repeat = r.recommend('3-1', lock_owner_key=taken[0]['owner_key'])
            self.assertTrue(repeat['has_recommendation'])
            self.assertEqual(len(r.list_active_locks()), 1)
            self.assertTrue(r.recommend('3-1',now=time.time()+41,lock_owner_key='late')['has_recommendation'])

    def test_voice_and_map_share_one_decision_anonymous_drivers_do_not_renew_each_other(self):
        ctx = self.single()
        base = self.serve(create_voice_http_server('127.0.0.1', 0, ctx))
        url = base + '/api/voice/brief?unit=3-1&include_map=1&acquire_lock=1'
        self.assertTrue(self.get(url + '&poll=1')['has_recommendation'])
        self.assertEqual(ctx.recommender.list_active_locks(), [])
        data = self.get(url)
        self.assertTrue(data['has_recommendation'])
        self.assertEqual(data['map_overview']['recommendation']['primary'], data['primary'])
        self.assertEqual(data['map_overview']['valid_until'], data['valid_until'])
        self.assertFalse(self.get(url)['has_recommendation'])

    def test_unrecognized_workspace_never_uses_default(self):
        ctx = self.context()
        for factory in (create_http_server, create_mobile_http_server, create_voice_http_server):
            base = self.serve(factory('127.0.0.1', 0, ctx))
            self.assertEqual(self.get(base + '/api/health')['workspace_id'], 'default')
            with self.assertRaises(HTTPError) as err:
                self.get(base + '/w/missing/api/health')
            self.assertEqual(err.exception.code, 404)
            err.exception.close()

    def test_registry_failure_does_not_publish_partial_changes(self):
        reg = self.context().ensure_workspace_registry()
        self.addCleanup(reg.stop_all_and_checkpoint)
        reg.create_workspace(dict(workspace_id='alpha', name='Alpha'))
        existing = reg.get_context('alpha')
        path = Path(self.path).parent / 'workspaces' / 'registry.json'
        before = path.read_bytes()
        with patch('app.workspaces.os.replace', side_effect=OSError('disk error')):
            with self.assertRaises(OSError):
                reg.update_workspace('alpha', {'name': 'Changed'})
            with self.assertRaises(OSError):
                reg.delete_workspace('alpha')
            with self.assertRaises(OSError):
                reg.create_workspace(dict(workspace_id='bravo', name='Bravo'))
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(reg.get_raw_profile('alpha')['name'], 'Alpha')
        self.assertIs(reg.get_context('alpha'), existing)
        self.assertFalse(reg.exists('bravo'))
        self.assertTrue(existing.db.ping())
        reg.create_workspace(dict(workspace_id='bravo', name='Bravo', template_mode='demo'))
        reg.stop_all_and_checkpoint()
        restarted = self.context().ensure_workspace_registry()
        self.addCleanup(restarted.stop_all_and_checkpoint)
        self.assertTrue(restarted.get_context('bravo').db.demo_mode)
        self.assertFalse(restarted.get_context('alpha').db.demo_mode)

    def test_missing_site_and_corrupt_registry_not_replaced(self):
        root = self.context()
        directory = Path(self.path).parent / 'workspaces'
        directory.mkdir()
        path = directory / 'registry.json'
        path.write_bytes(b'{broken')
        with self.assertRaises(RuntimeError):
            root.ensure_workspace_registry()
        self.assertIsNone(root.workspace_registry)
        self.assertEqual(path.read_bytes(), b'{broken')
        path.write_text(json.dumps({'version': 1, 'workspaces': {'alpha': {'name': 'Alpha'}}}))
        reg = root.ensure_workspace_registry()
        with self.assertRaises(RuntimeError):
            reg.get_context('alpha')
        self.assertFalse((directory / 'alpha' / 'parking.db').exists())

    def test_live_reset_invalid_unit_drift_and_failed_retry(self):
        ctx = self.single()
        with self.assertRaises(ValueError):
            ctx.db.reset_seed_data()
        r = ctx.recommender
        self.assertEqual(r.recommend('bad-unit')['availability'], 'invalid_unit')
        self.assertEqual(r.list_active_locks(), [])
        lock = r.recommend('3-1', lock_owner_key='first')['lock_created']
        with patch.object(r, 'get_zone_summaries', side_effect=RuntimeError('read failed')):
            with self.assertRaises(RuntimeError):
                r.recommend('3-1', lock_owner_key='first')
        self.assertEqual(r.list_active_locks()[0]['lock_id'], lock['lock_id'])
        r.clear_locks()
        ctx.db.save_camera_calib_health('CAM_3F_WIN', {'status': 'drifted'})
        self.assertEqual(r.recommend('3-1')['availability'], 'unverified')
        ctx.db.save_camera_calib_health('CAM_3F_WIN', {'status': 'healthy'})
        self.assertTrue(r.recommend('3-1')['has_recommendation'])

    def test_static_frame_refresh_is_local_and_stale_patch_reanalyzed(self):
        ctx = self.single()
        cam = 'CAM_3F_WIN'
        jpg = cv2.imencode('.jpg', np.full((720, 1280, 3), 115, np.uint8))[1].tobytes()
        now = time.time()
        ctx.vision.process_snapshot_bytes(cam, jpg, override_instant_confirm=True, simulated_timestamp=now)
        spots = ctx.db.list_spots(camera_id=cam)
        first, second = spots[0]['spot_id'], spots[1]['spot_id']
        ctx.db.update_spot_state(second, {'last_seen_at': now - 610})
        result = ctx.vision.process_snapshot_bytes(cam, jpg, override_instant_confirm=True,
                                                   simulated_timestamp=now + 46)
        stages = {sp['spot_id']: sp['stage_used'] for sp in result['reports']}
        self.assertEqual(stages[first], 'Stage1_FrameDiff_Skipped')
        self.assertNotEqual(stages[second], 'Stage1_FrameDiff_Skipped')
        ctx.db.touch_observed_spots(cam, [(first, now + 46), (second, now - 610)], now + 92)
        times = {s['spot_id']: s['last_seen_at'] for s in ctx.db.list_spots(camera_id=cam)}
        self.assertEqual(times[first], now + 92)
        self.assertEqual(times[second], now + 46)

    def test_configure_unit_and_create_visitor_on_empty_install(self):
        ctx = self.context()
        admin = self.serve(create_http_server('127.0.0.1', 0, ctx))
        voice = self.serve(create_voice_http_server('127.0.0.1', 0, ctx))
        for url, body in ((admin + '/api/units', {'unit_id': '5-1', 'name': '5-1', 'map_x': 40, 'map_y': 50}),
                          (voice + '/api/visitor/create', {'unit_id': '5-1', 'pass_kind': 'courier', 'duration_key': '45m'})):
            data = self.get(Request(url, data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'}))
            self.assertTrue(data['ok'])

    def test_release_mode_requires_distinct_credentials_and_never_seeds(self):
        admin, viewer, site_token = (secrets.token_hex(20) for _ in range(3))
        with patch.dict(os.environ, PARKING_STRICT_MODE='1', PARKING_ADMIN_TOKEN=admin,
                        VOICE_GATEWAY_TOKEN=admin, IGNORE_RUNTIME_SETTINGS='1'):
            with self.assertRaises(ValueError):
                ConfigManager()
            os.environ['VOICE_GATEWAY_TOKEN'] = viewer
            os.environ['PARKING_DEMO_MODE'] = '1'
            with self.assertRaises(ValueError):
                ConfigManager()
            os.environ['PARKING_DEMO_MODE'] = '0'
            cfg = ConfigManager()
            with self.assertRaises(ValueError):
                cfg.update({'clear_admin_token': True})
            self.assertEqual(cfg.get()['admin_token'], admin)
            with patch.object(config_manager, '_config', cfg.get()):
                reg = self.context().ensure_workspace_registry()
                self.addCleanup(reg.stop_all_and_checkpoint)
                for payload in ({'template_mode': 'demo', 'access_token': site_token}, {}, {'access_token': viewer}):
                    with self.assertRaises(ValueError):
                        reg.create_workspace(dict(workspace_id='alpha', name='Alpha', **payload))
                reg.create_workspace(dict(workspace_id='alpha', name='Alpha', access_token=site_token))
                with self.assertRaises(ValueError):
                    reg.update_workspace('alpha', {'clear_access_token': True})
                self.assertTrue(reg.verify_viewer_token('default', viewer))
                self.assertTrue(reg.verify_viewer_token('alpha', site_token))
                path = Path(self.path).parent / 'workspaces' / 'registry.json'
                self.assertNotIn(viewer, path.read_text())
            data = Path(self.path).parent / 'runtime_config.json'
            with patch('app.config.RUNTIME_CONFIG_PATH', data), patch.dict(os.environ, IGNORE_RUNTIME_SETTINGS='0'):
                cfg.update({'community_name': 'Test'})
                self.assertNotIn(admin, data.read_text())
                self.assertNotIn(viewer, data.read_text())
                with patch.object(cfg, '_atomic_write_json', side_effect=OSError('disk error')):
                    with self.assertRaises(OSError):
                        cfg.update({'community_name': 'Changed'})
                self.assertEqual(cfg.get()['community_name'], 'Test')
                data.write_bytes(b'{broken')
                with self.assertRaises(RuntimeError):
                    ConfigManager()

    def test_live_http_rejects_lab_clock_and_reset(self):
        ctx = self.single()
        base = self.serve(create_http_server('127.0.0.1', 0, ctx))
        for path in ('/api/reset', '/api/dev/purge-identities',
                     '/api/cameras/CAM_3F_WIN/snapshot?time_offset_seconds=4'):
            with self.assertRaises(HTTPError) as err:
                self.get(Request(base + path, data=b'{}', headers={'Content-Type': 'application/octet-stream'}))
            self.assertEqual(err.exception.code, 403)
            err.exception.close()
        self.assertEqual(len(ctx.db.list_spots()), 14)

    def test_two_sites_restart_without_first_page_visit(self):
        seen = {k:threading.Event() for k in ('alpha','bravo')}
        jpg = cv2.imencode('.jpg', np.full((240,320,3),115,np.uint8))[1].tobytes()
        class Camera(BaseHTTPRequestHandler):
            def log_message(self, *args): pass
            def do_GET(self):
                self.send_response(200)
                self.send_header('Content-Type','image/jpeg')
                self.send_header('Content-Length', str(len(jpg)))
                self.end_headers()
                self.wfile.write(jpg)
                seen[self.path[1:]].set()
        camera = ThreadingHTTPServer(('127.0.0.1',0), Camera)
        endpoint = self.serve(camera)
        reg = self.context().ensure_workspace_registry()
        for site in seen:
            reg.create_workspace(dict(workspace_id=site, name=site, template_mode='blank'))
            db = reg.get_context(site).db
            db.upsert_camera('CAM_SAME', site, db.list_zones()[0]['zone_id'], ingest_config={
                'protocol':'http_snapshot','enabled':True,'host':'127.0.0.1','port':camera.server_port,
                'auth_mode':'none','override_url':endpoint+'/'+site,'auto_fallback_rtsp':False})
        reg.stop_all_and_checkpoint()
        root = self.context()
        srv = create_http_server('127.0.0.1', 0, root)
        try:
            self.assertTrue(all(flag.wait(6) for flag in seen.values()), 'cold start did not pull every site')
            restarted = root.ensure_workspace_registry()
            restarted.create_workspace(dict(workspace_id='charlie', name='charlie'))
            contexts = [restarted.get_context(k) for k in ('alpha','bravo','charlie')]
            for c in contexts:
                self.assertTrue(c.camera_ingestor.is_running)
                self.assertTrue(c._sched_thread.is_alive())
            self.assertEqual(len({c.db.db_path for c in contexts}),3)
        finally:
            srv.server_close()
        for c in contexts:
            self.assertFalse(c.camera_ingestor.is_running)
            self.assertIsNone(c._sched_thread)
