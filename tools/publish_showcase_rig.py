"""Publish a rig folder (manifest.json, rig-v2.json, layers/, expressions/) to the public showcase.

The folder is copied to data/public-live2d/<token>/rig, so the artwork stays out of git. Entries
without a job are played by vendor/rig-viewer and managed on the admin page like any other one.

  python tools/publish_showcase_rig.py --rig <folder> --title <name> [--settings '{"hairSway": 3}'] [--skip residual]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import secrets
import shutil
import sqlite3
import time

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
FILE = re.compile(r'(layers|expressions)/[A-Za-z0-9_-]{1,80}\.png')
VIEWER_FIT = .94  # the viewer leaves this margin, so the still preview lines up with the live canvas


def read(folder: Path, name: str) -> dict:
    return json.loads((folder / name).read_text(encoding='utf-8-sig'))


def records(manifest: dict) -> list[dict]:
    items = manifest['parts'] + manifest.get('expressions', [])
    for item in items:
        if not FILE.fullmatch(item['file']):
            raise ValueError('지원하지 않는 파일 경로입니다: ' + item['file'])
    return items


def preview(folder: Path, manifest: dict) -> Image.Image:
    width, height = manifest['canvas']['width'], manifest['canvas']['height']
    order = {key: i for i, key in enumerate(manifest.get('layerOrder', []))}
    layers = [('part:' + p['id'], p) for p in manifest['parts'] if p['id'] != 'mouth_open']
    layers += [('expression:' + e['id'], e) for e in manifest.get('expressions', []) if e['id'].startswith('mouth_close')]
    layers.sort(key=lambda item: order.get(item[0], len(order)))
    canvas = Image.new('RGBA', (width, height))
    for _, item in layers:
        with Image.open(folder / item['file']) as image:
            layer = Image.new('RGBA', canvas.size)
            layer.paste(image.convert('RGBA'), (item['left'], item['top']))
        canvas.alpha_composite(layer)
    padded = Image.new('RGBA', (round(width / VIEWER_FIT), round(height / VIEWER_FIT)))
    padded.paste(canvas, ((padded.width - width) // 2, (padded.height - height) // 2))
    padded.thumbnail((1200, 1200), Image.LANCZOS)
    return padded


def publish(rig: Path, title: str, settings: dict, data: Path, skip: tuple[str, ...] = ()) -> str:
    title = title.strip()
    if not 1 <= len(title) <= 60:
        raise ValueError('제목은 1~60자로 입력하세요.')
    manifest = read(rig, 'manifest.json')
    # e.g. a "residual" layer that only holds the drop shadow of the original picture
    manifest['parts'] = [part for part in manifest['parts'] if part['id'] not in skip]
    if not read(rig, 'rig-v2.json').get('bones'):
        raise ValueError('rig-v2.json에 bones가 없습니다.')
    items, token = records(manifest), secrets.token_urlsafe(24)
    target = data / 'public-live2d' / token
    try:
        for name in ['rig-v2.json', *[item['file'] for item in items]]:
            copy = target / 'rig' / name
            copy.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(rig / name, copy)
        (target / 'rig' / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False), encoding='utf-8')
        (target / 'viewer.json').write_text(json.dumps(settings), encoding='utf-8')
        preview(rig, manifest).save(target / 'preview.png', optimize=True)
        now = time.time()
        con = sqlite3.connect(data / 'team.sqlite3', timeout=30)
        try:
            with con:
                con.execute('INSERT INTO public_live2d VALUES(?,NULL,?,?,?,NULL,NULL)', (token, title, now, now))
        finally:
            con.close()
    except BaseException:
        shutil.rmtree(target, ignore_errors=True)
        raise
    return token


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--rig', type=Path, required=True)
    parser.add_argument('--title', required=True)
    parser.add_argument('--settings', type=json.loads, default={})
    parser.add_argument('--skip', nargs='*', default=[], help='공개본에서 뺄 파츠 ID')
    parser.add_argument('--data', type=Path, default=ROOT / 'data')
    args = parser.parse_args()
    print('/live2d/' + publish(args.rig.resolve(), args.title, args.settings, args.data.resolve(), tuple(args.skip)))


if __name__ == '__main__':
    main()
