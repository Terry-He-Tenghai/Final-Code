"""Check the delivered patch retains the user's wiring and loads locally."""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ORIGINAL = Path('/Users/tenghai/Library/Containers/com.tencent.xinWeChat/Data/Documents/xwechat_files/wxid_j2ap61o8ee8b22_696f/temp/drag')


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))['patcher']


before = read(ORIGINAL / '初步+接口(1).maxpat')
after = read(HERE / '初步+接口_M7.maxpat')
assert (ORIGINAL / 'melodyPoly(1).maxpat').read_bytes() == (HERE / 'melodyPoly.maxpat').read_bytes()
assert after['boxes'][:len(before['boxes'])] == before['boxes']
assert after['lines'][:len(before['lines'])] == before['lines']

for filename in ('初步+接口_M7.maxpat', 'm7_user_voice.maxpat', 'melodyPoly.maxpat', 'm7_pad_voice.maxpat'):
    patch = read(HERE / filename)
    identifiers = [entry['box']['id'] for entry in patch['boxes']]
    assert len(set(identifiers)) == len(identifiers), f'duplicate ID: {filename}'
    for entry in patch['lines']:
        link = entry['patchline']
        assert link['source'][0] in identifiers and link['destination'][0] in identifiers, (filename, link)
for dep in after['dependency_cache']:
    assert (HERE / dep['name']).is_file(), dep
assert (HERE / 'm7_user_receiver.js').is_file()
assert {entry['box'].get('text') for entry in after['boxes']} >= {
    'udpreceive 9000', 'js m7_user_receiver.js', 'poly~ m7_user_voice 32 @steal 0'}
voice = read(HERE / 'm7_user_voice.maxpat')
assert any(entry['box'].get('text') == 'poly~ melodyPoly 1 @steal 0' for entry in voice['boxes'])
assert 'm7-' not in (ORIGINAL / 'melodyPoly(1).maxpat').read_text(encoding='utf-8')
print('PASS: original graph preserved; Max JSON, OSC receiver, voice and dependencies valid')
