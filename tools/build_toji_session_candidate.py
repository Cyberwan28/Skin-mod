#!/usr/bin/env python3
"""Build a new Toji candidate from the existing v4.6 and structural clone.

This is a candidate/diagnostic artifact, not a validated in-game rig.  The
source files are read-only.  Glove, wrist-band, disk and emblem edits are
explicitly excluded.
"""
from __future__ import annotations

import hashlib
import json
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path('/home/user/Skin-mod')
sys.path.insert(0, str(ROOT / 'tools'))
import replace_shapes_in_swf as R
import export_swf_shapes_svg as E

WORK = Path('/tmp/toji-work')
BASE_PATH = WORK / 'Gfx_TechnoNinja.swf'
V4_PATH = WORK / 'Gfx_TechnoNinja_Toji.swf'
CLONE_PATH = WORK / 'Gfx_TechnoNinja_Toji_cloned.swf'
OUT_PATH = ROOT / 'review_toji_visual' / 'Gfx_TechnoNinja_Toji_session_CANDIDATE.swf'
MANIFEST_PATH = ROOT / 'review_toji_visual' / 'toji_session_candidate.json'

# These are the v4.6 edits associated with the rejected glove/bandage work.
# Keep their original shape data in the new candidate.
GLOVE_CIDS = {
    1208, 1240, 1272, 1304, 1336, 1368, 1400, 1432, 1464, 1496,
    1528, 1560, 1592, 1624, 1656, 1688, 1720, 1752, 1784, 1816,
    1848, 1880, 1922, 1962, 2028, 2060, 2092, 2124, 2156, 2188,
    2220, 2252, 2284, 2316, 2348, 2380,
    # Additional variants found by the earlier inventory.
    1222, 1530, 1532, 1534, 2042, 2046, 2074, 2078,
}
FOREARM_BAND_CIDS = {177, 209, 241, 273}
EXCLUDED_V4_CIDS = GLOVE_CIDS | FOREARM_BAND_CIDS
SHAPE_TAGS = {2, 22, 32, 83}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def payload(info: dict, cid: int) -> bytes:
    tag = info['shapes'][cid]['tag']
    return info['body'][tag['pos']:tag['pos'] + tag['len']]


def sprite_id(info: dict, tag: dict) -> int:
    return R.BitReader(info['body'], tag['pos']).u16()


def encode_tag(tag_type: int, content: bytes) -> bytes:
    if len(content) < 63:
        return struct.pack('<H', (tag_type << 6) | len(content)) + content
    return (struct.pack('<H', (tag_type << 6) | 63)
            + struct.pack('<I', len(content)) + content)


def write_swf(info: dict, body: bytes, path: Path) -> None:
    header = info['sig'] + bytes([info['ver']]) + struct.pack('<I', 8 + len(body))
    if info['sig'] == b'CWS':
        data = header + zlib.compress(body, 9)
    elif info['sig'] == b'FWS':
        data = header + body
    else:
        raise ValueError(f'unsupported SWF signature: {info["sig"]!r}')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def main() -> int:
    base = R.parse_swf(str(BASE_PATH))
    v4 = R.parse_swf(str(V4_PATH))
    clone = R.parse_swf(str(CLONE_PATH))

    changed_v4 = {
        cid for cid in base['shapes']
        if cid in v4['shapes'] and payload(base, cid) != payload(v4, cid)
    }
    if len(changed_v4) != 84:
        raise AssertionError(f'unexpected v4.6 shape count: {len(changed_v4)}')
    allowed_v4 = changed_v4 - EXCLUDED_V4_CIDS
    if len(allowed_v4) != 36:
        raise AssertionError(f'unexpected allowed v4.6 shape count: {len(allowed_v4)}')

    # Start with the structural clone, then replace only the permitted base
    # shape tags with their v4.6 counterparts.  Clone sprite tags and all
    # cloned shape IDs remain untouched.
    clone_v4_payloads = {cid: payload(v4, cid) for cid in allowed_v4}
    out_body = bytearray(clone['body'][:clone['header_len']])
    replaced = []
    for tag in clone['tags']:
        raw = tag['raw']
        if tag['type'] in SHAPE_TAGS:
            br = R.BitReader(clone['body'], tag['pos'])
            cid = br.u16()
            if cid in allowed_v4:
                # Preserve the tag type and character ID; only the payload is
                # taken from v4.6.  Re-encoding also keeps tag lengths valid.
                raw = encode_tag(tag['type'], clone_v4_payloads[cid])
                replaced.append(cid)
        out_body += raw

    if sorted(replaced) != sorted(allowed_v4):
        raise AssertionError('not all permitted v4.6 shapes were replaced')
    write_swf(clone, bytes(out_body), OUT_PATH)

    # Re-read the actual output and verify both the hybrid and the exclusions.
    check = R.parse_swf(str(OUT_PATH))
    if len(check['tags']) != len(clone['tags']):
        raise AssertionError('tag count changed unexpectedly')
    if len(check['shapes']) != len(clone['shapes']):
        raise AssertionError('shape count changed unexpectedly')
    for cid in allowed_v4:
        if payload(check, cid) != clone_v4_payloads[cid]:
            raise AssertionError(f'v4.6 payload mismatch for shape {cid}')
        tag = check['shapes'][cid]['tag']
        E.decode_shape(check['body'], tag['pos'], tag['type'])
    for cid in EXCLUDED_V4_CIDS:
        if cid in check['shapes'] and cid in base['shapes']:
            if payload(check, cid) != payload(base, cid):
                raise AssertionError(f'excluded shape {cid} was modified')

    # Every sprite replacement made by the structural clone remains
    # byte-identical to the clone.  Compare against the base to count only
    # the 37 actual replacements, not all 1,217 sprites in the file.
    base_sprites = {
        sprite_id(base, t): t['raw'] for t in base['tags'] if t['type'] == 39
    }
    clone_sprites = {
        sprite_id(clone, t): t['raw'] for t in clone['tags'] if t['type'] == 39
    }
    changed_clone_sprites = {
        sid: raw for sid, raw in clone_sprites.items()
        if sid not in base_sprites or base_sprites[sid] != raw
    }
    if len(changed_clone_sprites) != 37:
        raise AssertionError(f'unexpected cloned sprite count: {len(changed_clone_sprites)}')
    for sid, raw in clone_sprites.items():
        matches = [t for t in check['tags']
                   if t['type'] == 39 and sprite_id(check, t) == sid]
        if len(matches) != 1 or matches[0]['raw'] != raw:
            raise AssertionError(f'cloned sprite {sid} changed')

    # Decode the newly cloned shapes as an additional structural check.
    cloned_shape_ids = sorted(set(check['shapes']) - set(base['shapes']))
    for cid in cloned_shape_ids:
        tag = check['shapes'][cid]['tag']
        E.decode_shape(check['body'], tag['pos'], tag['type'])

    manifest = {
        'status': 'CANDIDATE_DIAGNOSTIC_NOT_VALIDATED_DO_NOT_INSTALL',
        'output': str(OUT_PATH),
        'output_sha256': sha256(OUT_PATH),
        'output_bytes': OUT_PATH.stat().st_size,
        'base_sha256': sha256(BASE_PATH),
        'v46_sha256': sha256(V4_PATH),
        'clone_sha256': sha256(CLONE_PATH),
        'construction': '37 structural sprite clones + 36 permitted v4.6 shape replacements',
        'cloned_sprite_count': len(changed_clone_sprites),
        'cloned_shape_count': len(cloned_shape_ids),
        'v46_replaced_shape_ids': sorted(allowed_v4),
        'excluded_glove_or_bandage_shape_ids': sorted(EXCLUDED_V4_CIDS),
        'tags': len(check['tags']),
        'shapes': len(check['shapes']),
        'structural_reread': True,
        'decoded_v46_shapes': len(allowed_v4),
        'decoded_cloned_shapes': len(cloned_shape_ids),
        'in_game_rig_validated': False,
        'notes': [
            'No glove, wrist-band, disk or emblem edit is included.',
            'loaded:true or a structural parse is not in-game validation.',
            'The source v4.6 and clone files were not modified.',
        ],
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
