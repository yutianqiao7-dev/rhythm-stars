"""art/src/v2 の Gemini 画像から、ゲームで使う art/ の絵をまとめて作り直す。
使い方: python tools/make_art.py
"""
import os
import subprocess
import sys
from PIL import Image

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
SRC = os.path.join(ROOT, 'art', 'src', 'v2')

# 背景(縦長の画面 540x960 にあわせて切り取る)
BGS = ['title', 'batter', 'clap', 'chorus', 'star', 'frog', 'count', 'rocket', 'mochi']
BG_FILE = {'count': 'bg_count2'}  # 提灯の文字を消してもらった版

# 素材シート: (ファイル, 出力名, オプション)。! は左右反転、~ はいちばん大きな塊だけ残す
SHEETS = [
    ('sh_batter', 'bt_ready,bt_swing,bt_happy,bt_sad', []),
    ('sh_pitcher', 'pt_idle,pt_windup,pt_throw,ball~,bomb~', []),
    ('sh_clap', 'fl_idle,fl_clap,pg_idle,pg_clap,pg_happy,pg_sad', []),
    ('sh_bird', 'bd_idle,bd_sing,pb_idle!,pb_sing!,pb_happy!,pb_sad!', []),
    ('sh_bear', 'br_idle,br_happy,br_sad', []),
    ('sh_fest', 'tn_idle,tn_call,fx_ready,fx_hit,fx_happy,fx_sad', []),
    ('sh_frog2', 'fs_idle,fs_dup,fs_jump,fp_idle,fp_jump,fp_happy,fp_sad', ['--blobs']),  # 先生が2回描かれているので1つ捨てる
    ('sh_rabbit2', 'rk_idle,rk_knead,rp_up!,rp_down!,rp_happy!,rp_sad!', ['--blobs']),
    ('sh_mole', 'ml_idle,ml_press,ml_happy,ml_sad', ['--keepgreen', '--blobs']),
    ('sh_props', 'rocket,pad,usu,mochi,star,lilypad', ['--keepgreen']),
]
DROP = ['fs_dup']


def main():
    for n in BGS:
        im = Image.open(os.path.join(SRC, BG_FILE.get(n, 'bg_' + n) + '.jpg')).convert('RGB')
        s = max(540 / im.width, 960 / im.height)
        im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
        x, y = (im.width - 540) // 2, (im.height - 960) // 2
        im.crop((x, y, x + 540, y + 960)).save(os.path.join(ROOT, 'art', 'bg_' + n + '.jpg'), quality=88)
    anchors = os.path.join(ROOT, 'art', 'anchors.js')
    if os.path.exists(anchors):
        os.remove(anchors)
    for f, names, opt in SHEETS:
        subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'slice_row.py'),
                        os.path.join(SRC, f + '.jpg'), names, '--size', '360'] + opt, check=True)
    import json
    t = open(anchors, encoding='utf-8').read()
    d = json.loads(t[t.index('{'):t.rindex('}') + 1])
    for n in DROP:
        os.remove(os.path.join(ROOT, 'art', n + '.png'))
        d.pop(n, None)
    open(anchors, 'w', encoding='utf-8').write(t[:t.index('{')] + json.dumps(d, ensure_ascii=False, sort_keys=True) + ';\n')


if __name__ == '__main__':
    main()
