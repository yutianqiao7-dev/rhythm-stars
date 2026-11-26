"""横一列に並んだ素材の絵(Gemini のグリーンバック/マゼンタ背景)を、背景を抜いて1つずつの PNG に切り分ける。
背景抜きと仕上げは ~/.claude/tools/key_green.py のものを使い、切り分けだけ「何も無い縦の列」で区切る
(物どうしのすき間がせまくても、となりとくっつかない)。

使い方: python tools/slice_row.py 入力画像 出力名1,出力名2,... [--keepgreen] [--size N] [--blobs]
  --blobs: 縦の列で分けられないほど近いときは、つながった塊ごとに分ける
  出力名の最後に ! で左右反転、~ でいちばん大きな塊だけ残す(~! の順で両方)
  同じシートの絵は同じ縮尺でそろえ、足元の横位置を art/anchors.js に書く
出力先: art/
"""
import os
import sys
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.join(os.path.expanduser('~'), '.claude', 'tools'))
import key_green as kg  # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')


def column_runs(alpha):
    cols = (alpha > 40).sum(axis=0) > 2
    d = np.diff(np.concatenate([[0], cols.astype(int), [0]]))
    return list(zip(np.where(d == 1)[0], np.where(d == -1)[0]))


def main():
    a = sys.argv[1:]
    src, names = a[0], a[1].split(',')
    size = int(a[a.index('--size') + 1]) if '--size' in a else 300
    img = kg.matte(src, '--keepgreen' in a)
    alpha = np.asarray(img.getchannel('A'))
    if '--blobs' in a:
        return save_pieces(blob_pieces(np.asarray(img), len(names)), names, size)
    runs = column_runs(alpha)
    # 細かい破片(髪の毛の先など)は、となりの近い方にまとめて、出力名の数にそろえる
    while len(runs) > len(names):
        w = [e - s for s, e in runs]
        i = int(np.argmin(w))
        if i == 0:
            j = 1
        elif i == len(runs) - 1:
            j = i - 1
        else:
            j = i - 1 if runs[i][0] - runs[i - 1][1] < runs[i + 1][0] - runs[i][1] else i + 1
        lo, hi = min(i, j), max(i, j)
        runs[lo:hi + 1] = [(runs[lo][0], runs[hi][1])]
    # 物どうしが重なって足りないときは、いちばん幅の広い塊を、絵の少ない縦の列で2つに割る
    colsum = (alpha > 40).sum(axis=0)
    while len(runs) < len(names):
        i = int(np.argmax([e - s for s, e in runs]))
        s0, e0 = runs[i]
        a, b = s0 + (e0 - s0) // 5, e0 - (e0 - s0) // 5
        cut = a + int(np.argmin(colsum[a:b]))
        runs[i:i + 1] = [(s0, cut), (cut, e0)]
    arr = np.asarray(img)
    ps = []
    for s, e in runs:
        piece = arr.copy()
        piece[:, :s, 3] = 0
        piece[:, e:, 3] = 0
        drop_below(piece)
        ps.append(piece)
    save_pieces(ps, names, size)


def blob_pieces(arr, n):
    """--blobs: つながった塊ごとに分ける(縦の列では分けられないほど近いとき用)。
    大きな塊を左から順に物とし、小さな塊はいちばん近い物に入れる。物より完全に下にある小さな塊(影・番号)は捨てる"""
    from scipy import ndimage
    mask = arr[..., 3] > 40
    lab, m = ndimage.label(ndimage.binary_dilation(mask, iterations=2))
    idx = list(range(1, m + 1))
    sizes = ndimage.sum(mask, lab, idx)
    objs = [i for i, sz in zip(idx, sizes) if sz >= sizes.max() * 0.08]
    if len(objs) != n:
        sys.exit(f'{n} 個に分けたいのに、大きな塊が {len(objs)} 個ありました')
    box = {i: ndimage.find_objects((lab == i).astype(int))[0] for i in idx}
    cen = {i: ((box[i][1].start + box[i][1].stop) / 2, (box[i][0].start + box[i][0].stop) / 2) for i in idx}
    objs.sort(key=lambda i: cen[i][0])
    owner = {i: i for i in objs}
    for i in idx:
        if i in owner:
            continue
        hh, ww = box[i][0].stop - box[i][0].start, box[i][1].stop - box[i][1].start
        if hh < ww * 0.3:
            continue  # 平たい楕円(足元の影)は捨てる
        o = min(objs, key=lambda j: (cen[i][0] - cen[j][0]) ** 2 + (cen[i][1] - cen[j][1]) ** 2)
        if box[i][0].start >= box[o][0].stop - 4:
            continue  # 物より下にある影・番号は捨てる
        owner[i] = o
    out = []
    for o in objs:
        piece = arr.copy()
        keep = np.isin(lab, [i for i, j in owner.items() if j == o])
        piece[~keep, 3] = 0
        out.append(piece)
    return out


def save_pieces(ps, names, size):
    os.environ['KEY_OUT'] = os.path.join(ROOT, 'art')
    kg.OUT = os.environ['KEY_OUT']
    pieces = []
    for piece, nm in zip(ps, names):
        if nm.endswith('~'):  # 名前の最後に ~ を付けると、いちばん大きな塊だけ残す(スピード線などを消す)
            nm = nm[:-1]
            keep_main(piece)
        out = Image.fromarray(piece, 'RGBA')
        if nm.endswith('!'):  # 名前の最後に ! を付けると左右を反転する
            nm, out = nm[:-1], out.transpose(Image.FLIP_LEFT_RIGHT)
        out = out.crop(out.getchannel('A').point(lambda v: 255 if v > 100 else 0).getbbox())
        pieces.append((nm, out))
    # 同じシートの絵はすべて同じ縮尺にする(ポーズを切りかえても大きさが変わらないように)
    k = size / max(max(o.size) for _, o in pieces)
    os.makedirs(kg.OUT, exist_ok=True)
    for nm, o in pieces:
        p = 4
        c = Image.new('RGBA', (o.width + 2 * p, o.height + 2 * p), (0, 0, 0, 0))
        c.alpha_composite(o, (p, p))
        c = c.resize((max(1, round(c.width * k)), max(1, round(c.height * k))), Image.LANCZOS)
        c.save(os.path.join(kg.OUT, nm + '.png'))
        print(nm, c.size)
        save_anchor(nm, c)


def save_anchor(nm, img):
    """足元の真ん中(下から15%の行にある絵の横方向の中心)を art/anchors.js に書く。
    ポーズでバットなどが横に飛び出しても、足元の位置がずれないようにするため"""
    import json
    a = np.asarray(img.getchannel('A')) > 60
    h = a.shape[0]
    ys, xs = np.nonzero(a[int(h * 0.85):])
    ax = float(np.median(xs)) / a.shape[1] if len(xs) else 0.5
    path = os.path.join(ROOT, 'art', 'anchors.js')
    data = {}
    if os.path.exists(path):
        t = open(path, encoding='utf-8').read()
        data = json.loads(t[t.index('{'):t.rindex('}') + 1])
    data[nm] = round(ax, 3)
    with open(path, 'w', encoding='utf-8') as f:
        f.write('// 各絵の足元の横位置(絵の幅に対する割合)。tools/slice_row.py が書く\nwindow.ART_ANCHOR=' +
                json.dumps(data, ensure_ascii=False, sort_keys=True) + ';\n')


def keep_main(piece):
    from scipy import ndimage
    mask = piece[..., 3] > 40
    lab, n = ndimage.label(ndimage.binary_dilation(mask, iterations=3))
    if n > 1:
        sizes = ndimage.sum(mask, lab, range(1, n + 1))
        piece[lab != int(np.argmax(sizes)) + 1, 3] = 0


def drop_below(piece):
    """絵の下に書かれてしまった番号など、いちばん大きな塊より完全に下にある小さな塊を消す"""
    from scipy import ndimage
    mask = piece[..., 3] > 40
    lab, n = ndimage.label(ndimage.binary_dilation(mask, iterations=3))
    if n < 2:
        return
    sizes = ndimage.sum(mask, lab, range(1, n + 1))
    main = int(np.argmax(sizes)) + 1
    bottom = np.where((lab == main).any(axis=1))[0].max()
    for k in range(1, n + 1):
        if k == main:
            continue
        rows = np.where((lab == k).any(axis=1))[0]
        if rows.min() > bottom - 4 and sizes[k - 1] < sizes[main - 1] * 0.05:
            piece[lab == k, 3] = 0


if __name__ == '__main__':
    main()
