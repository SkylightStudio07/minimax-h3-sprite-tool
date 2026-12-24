import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from PIL import Image
from werkzeug.security import generate_password_hash

sys.path.insert(0, str(Path(__file__).resolve().parent / 'tools'))
import publish_showcase_rig as showcase
import team_server as server

HEADERS = {'X-Sprite-Request': '1'}


class ShowcaseRigTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(temp.cleanup)
        self.data = Path(temp.name) / 'data'
        self.rig = Path(temp.name) / 'rig'
        (self.rig / 'layers').mkdir(parents=True)
        (self.rig / 'expressions').mkdir()
        for name, colour in (('layers/face', 'red'), ('layers/residual', 'black'), ('expressions/eye_close', 'blue')):
            Image.new('RGBA', (20, 20), colour).save(self.rig / (name + '.png'))
        part = dict(left=10, top=10, width=20, height=20)
        self.manifest = dict(canvas=dict(width=94, height=94),
                             parts=[part | dict(id=i, file=f'layers/{i}.png') for i in ('residual', 'face')],
                             expressions=[part | dict(id='eye_close', file='expressions/eye_close.png')])
        self.write_manifest()
        (self.rig / 'rig-v2.json').write_text(json.dumps(dict(bones=[dict(name='head', x=20, y=20)])), encoding='utf-8')
        with patch.dict('os.environ', {'SPRITE_SKIP_COMFY': '1'}):
            self.app = server.create_app(self.data, runner=lambda *_: None)
        self.guest, self.admin = self.app.test_client(), self.app.test_client()
        con = sqlite3.connect(self.data / 'team.sqlite3')
        con.execute('INSERT INTO users VALUES(?,?,?,?,?,?,?)',
                    (1, 'owner', '관리자', generate_password_hash('owner-password-1'), 'approved', 'admin', time.time()))
        con.commit(); con.close()
        self.assertEqual(self.admin.post('/api/login', json=dict(username='owner', password='owner-password-1'), headers=HEADERS).status_code, 200)

    def write_manifest(self):
        (self.rig / 'manifest.json').write_text(json.dumps(self.manifest), encoding='utf-8')

    def get(self, path, client=None):
        response = (client or self.guest).get(path)
        self.addCleanup(response.close)
        return response

    def test_published_rig_plays_without_login_and_can_be_taken_down(self):
        token = showcase.publish(self.rig, '</script>아네리', dict(hairSway=3), self.data, ('residual',))
        item, = self.get('/api/public-live2d').json['items']
        self.assertEqual(item['title'], '</script>아네리')
        page = self.get(f'/live2d/{token}/player').text
        self.assertIn('SPRITE_LAB_RIG', page); self.assertIn('"hairSway": 3', page); self.assertNotIn('</script>아네리', page)
        self.assertEqual(self.get('/live2d-viewer.js').status_code, 200)
        self.assertEqual(self.get(item['preview']).status_code, 200)
        manifest = self.get(f'/live2d/{token}/rig/manifest.json').json
        self.assertEqual([p['id'] for p in manifest['parts']], ['face'])
        self.assertEqual(self.get(f'/live2d/{token}/rig/layers/face.png').status_code, 200)
        for bad in ('layers/residual.png', '../viewer.json', 'layers/..%2f..%2fviewer.json', 'notes.txt'):
            self.assertEqual(self.get(f'/live2d/{token}/rig/{bad}').status_code, 404, bad)

        row, = self.get('/api/admin/public-live2d', self.admin).json['items']
        self.assertIsNone(row['jobId']); self.assertFalse(row['stale'])
        path = f'/api/admin/public-live2d/{token}/unpublish'
        self.assertEqual(self.guest.post(path, json={}, headers=HEADERS).status_code, 401)
        self.assertEqual(self.admin.post(path, json={}, headers=HEADERS).status_code, 200)
        self.assertEqual(self.get('/api/public-live2d').json['items'], [])
        for name in ('player', 'preview.png', 'rig/layers/face.png'):
            self.assertEqual(self.get(f'/live2d/{token}/{name}').status_code, 404)

    def test_bad_rig_leaves_nothing_behind(self):
        self.manifest['parts'][0]['file'] = '../secret.png'; self.write_manifest()
        with self.assertRaises(ValueError):
            showcase.publish(self.rig, '아네리', {}, self.data)
        self.assertEqual(list((self.data / 'public-live2d').iterdir()), [])
        self.assertEqual(self.get('/api/public-live2d').json['items'], [])


if __name__ == '__main__':
    unittest.main()
