"""効果音の素材(sounds/*.wav)を作るスクリプト。
物の鳴り方(破裂音・胴の響き・倍音の減り方)をまねて計算で作った仮の素材。
本物の録音素材に替えたいときは、同じ名前の wav を sounds に置けば上書きされる
(このスクリプトを再実行すると上書きし直すので注意)。

使い方:  python tools/make_sfx.py   → そのあと pack-sounds.bat
"""
import os
import numpy as np
from scipy import signal
from scipy.io import wavfile

SR = 44100
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'sounds')
rng = np.random.default_rng(7)


def T(dur):
    return np.arange(int(SR * dur)) / SR


def noise(dur):
    return rng.uniform(-1, 1, int(SR * dur))


def bp(x, lo, hi, order=2):
    return signal.sosfilt(signal.butter(order, [lo, hi], 'bandpass', fs=SR, output='sos'), x)


def lp(x, f, order=2):
    return signal.sosfilt(signal.butter(order, f, 'lowpass', fs=SR, output='sos'), x)


def hp(x, f, order=2):
    return signal.sosfilt(signal.butter(order, f, 'highpass', fs=SR, output='sos'), x)


def dec(t, tau, at=0.0, attack=0.001):
    """at 秒から始まり tau で減っていく音量カーブ"""
    tt = t - at
    e = np.where(tt >= 0, np.exp(-np.maximum(tt, 0) / tau), 0.0)
    if attack > 0:
        e *= np.clip(tt / attack, 0, 1)
    return e


def osc(freq_curve):
    """周波数カーブ(配列)から正弦波を作る"""
    return np.sin(2 * np.pi * np.cumsum(freq_curve) / SR)


def bell(t, f0, tau, at=0.0, partials=((1, 1, 1), (2.0, .25, .5), (2.76, .4, .4), (4.07, .15, .2), (5.4, .12, .13))):
    y = np.zeros_like(t)
    for r, a, tf in partials:
        y += a * np.sin(2 * np.pi * f0 * r * (t - at) + rng.uniform(0, 6.28)) * dec(t, tau * tf, at, 0.002)
    return y


def fade_out(y, sec=0.01):
    n = min(len(y), int(SR * sec))
    y[-n:] *= np.linspace(1, 0, n)
    return y


def save(name, y, peak):
    y = fade_out(np.asarray(y, dtype=np.float64))
    y = y / (np.max(np.abs(y)) + 1e-9) * peak
    wavfile.write(os.path.join(OUT, name + '.wav'), SR, (y * 32767).astype(np.int16))
    print(f'  {name:16s} {len(y) / SR:.2f}s')


def make():
    os.makedirs(OUT, exist_ok=True)

    # ---- プレイヤーが叩いた音 ----
    t = T(0.35)  # バットでカキーン
    crack = hp(noise(0.35), 1500) * dec(t, 0.003)
    modes = sum(a * np.sin(2 * np.pi * f * t + rng.uniform(0, 6)) * dec(t, tau)
                for f, a, tau in [(950, 1, .05), (1620, .7, .035), (2480, .5, .025), (3900, .3, .015)])
    body = 0.6 * np.sin(2 * np.pi * 140 * t) * dec(t, 0.04)
    tail = 0.3 * bp(noise(0.35), 2000, 6000) * dec(t, 0.03)
    save('hit_batter', crack * 1.2 + modes * 0.8 + body + tail, 0.95)

    t = T(0.25)  # 手拍子(何回かの破裂がほぼ同時に重なる)
    n = noise(0.25)
    env = sum(dec(t, 0.0025, at) for at in (0, 0.009, 0.018)) + dec(t, 0.05, 0.026)
    save('hit_clap', hp(bp(n * env, 900, 2600), 400), 0.9)

    t = T(0.3)  # お手本の手拍子(低め・響き多め)
    n = noise(0.3)
    env = dec(t, 0.003, 0) + dec(t, 0.003, 0.006) + dec(t, 0.07, 0.012)
    save('cue_clap', bp(n * env, 650, 1700) + 0.3 * np.sin(2 * np.pi * 220 * t) * dec(t, 0.02), 0.7)

    t = T(0.8)  # 星をキャッチ(鉄琴)
    tap = 0.4 * hp(noise(0.8), 3000) * dec(t, 0.005)
    save('hit_star', bell(t, 1318.5, 0.6) + tap, 0.6)

    t = T(0.4)  # カエルのびよん
    f = 300 + 260 * (1 - np.exp(-t / 0.05)) + 60 * np.sin(2 * np.pi * 18 * t) * np.exp(-t / 0.15)
    y = (osc(f) + 0.25 * osc(2 * f)) * dec(t, 0.12, 0, 0.003)
    save('hit_frog', y, 0.65)

    t = T(0.7)  # 和太鼓のドン
    f = 95 * (1 + 0.25 * np.exp(-t / 0.02))
    y = osc(f) * dec(t, 0.35) + 0.4 * osc(f * 1.59) * dec(t, 0.15) + 0.2 * osc(f * 2.14) * dec(t, 0.08)
    stick = 0.5 * lp(noise(0.7), 3000) * dec(t, 0.004)
    save('hit_count', y + stick, 0.8)

    t = T(0.35)  # もちつきのぺったん
    thud = osc(70 + 50 * np.exp(-t / 0.02)) * dec(t, 0.08)
    slap = 0.8 * bp(noise(0.35), 400, 1500) * dec(t, 0.025) + 0.3 * bp(noise(0.35), 600, 2000) * dec(t, 0.015, 0.03)
    save('hit_mochi', thud + slap, 0.75)

    t = T(0.6)  # 歌い終わりのチャイム
    save('hit_chorus', bell(t, 1046.5, 0.4), 0.55)

    t = T(1.3)  # ロケット発射
    n = noise(1.3)
    sweep = np.zeros_like(t)
    for i, (lo, hi) in enumerate([(300, 600), (600, 1200), (1200, 2400), (2400, 4800)]):
        sweep += bp(n, lo, hi) * dec(t, 0.12, i * 0.12, 0.04)
    rumble = lp(noise(1.3), 150, 4) * dec(t, 0.5, 0, 0.05) * 3
    whine = 0.15 * osc(150 * (6 ** np.clip(t / 0.6, 0, 1))) * dec(t, 0.4, 0, 0.05)
    save('hit_rocket', sweep + rumble + whine, 0.7)

    t = T(1.2)  # ボム爆発
    n = noise(1.2)
    cut = 3000 * np.exp(-t / 0.15) + 200
    boom = np.zeros_like(t)
    for c in (2400, 1200, 600, 300):  # 帯ごとに減り方を変えて「低い音ほど長く残る」
        boom += lp(n, c) * dec(t, 0.35 * (300 / c) ** 0.4)
    sub = osc(60 * np.exp(-t / 0.5) + 30) * dec(t, 0.3)
    crackle = (rng.random(len(t)) > 0.997) * rng.uniform(-1, 1, len(t)) * dec(t, 0.3, 0.05)
    save('explode', boom * 0.6 + sub + crackle * 0.6, 0.85)

    t = T(0.55)  # ミス(ぼよーん)
    f = 330 * (1 / 3) ** np.clip(t / 0.45, 0, 1) * (1 + 0.06 * np.sin(2 * np.pi * 8 * t))
    save('miss', osc(f) * dec(t, 0.3, 0, 0.01) + 0.3 * osc(f * 2) * dec(t, 0.15, 0, 0.01), 0.55)

    t = T(0.16)  # 空ぶり(ヒュッ)
    n = noise(0.16)
    y = sum(bp(n, c * .7, c * 1.4) * np.clip(1 - np.abs(t - at) / 0.05, 0, 1)
            for c, at in [(2500, .04), (1600, .08), (900, .12)])
    save('whiff', y * np.hanning(len(t)), 0.4)

    t = T(0.5)  # ブブー
    def buzz(f, a, b):
        sq = sum(np.sin(2 * np.pi * f * k * t) / k for k in (1, 3, 5, 7, 9))
        return sq * (1 + 0.3 * np.sin(2 * np.pi * 30 * t)) * ((t >= a) & (t < b)) * np.clip((t - a) / 0.005, 0, 1)
    save('buzz', lp(buzz(220, 0, 0.13) + buzz(165, 0.17, 0.48), 2500), 0.5)

    # ---- お手本・合図の音 ----
    t = T(0.22)  # ボールを投げる(シュッ)
    n = noise(0.22)
    y = sum(bp(n, c * .7, c * 1.4) * np.clip(1 - np.abs(t - at) / 0.06, 0, 1)
            for c, at in [(800, .04), (1600, .09), (3000, .14)])
    save('cue_throw', y + 0.3 * osc(500 * (1.8 ** (t / 0.22))) * np.hanning(len(t)), 0.45)

    t = T(0.5)  # ボムを投げる(重い風切り + 導火線のジジジ)
    n = noise(0.5)
    whoosh = bp(n, 150, 400) * np.hanning(len(t)) * 2
    fuse = hp(noise(0.5), 4000) * (rng.random(len(t)) ** 6) * 4 * dec(t, 0.4, 0, 0.02)
    save('cue_bombthrow', whoosh + fuse, 0.7)

    t = T(0.6)  # 星が落ちてくる(キラキラ下がる)
    y = sum(bell(t, f, 0.12, at) for f, at in zip([2093, 1760, 1568, 1318.5, 1046.5], np.arange(5) * 0.07))
    shimmer = 0.2 * hp(noise(0.6), 6000) * (1 + np.sin(2 * np.pi * 25 * t)) * dec(t, 0.2, 0, 0.02)
    save('cue_starfall', y + shimmer, 0.4)

    t = T(0.36)  # 笛のピッピッ
    blip = ((t < 0.14) | ((t >= 0.19) & (t < 0.33))).astype(float)
    blip = lp(blip, 60)
    f = 2300 + 40 * np.sin(2 * np.pi * 40 * t)
    breath = 0.3 * bp(noise(0.36), 2000, 2700)
    save('cue_go', (osc(f) + breath) * blip, 0.4)

    t = T(0.4)  # 休み(すべり笛が下がる)
    f = 1600 * (700 / 1600) ** np.clip(t / 0.35, 0, 1) * (1 + 0.01 * np.sin(2 * np.pi * 6 * t))
    save('cue_rest', osc(f) * np.hanning(len(t)) ** 0.3, 0.35)

    t = T(0.28)  # 生地をこねる(むにゅ)
    n = lp(noise(0.28), 700)
    bubbles = 0.6 + 0.4 * lp(rng.uniform(-1, 1, len(t)), 40) * 8
    env = np.clip(t / 0.03, 0, 1) * np.exp(-np.maximum(t - 0.03, 0) / 0.08)
    save('cue_knead', n * bubbles * env + 0.3 * np.sin(2 * np.pi * 110 * t) * env, 0.45)

    t = T(0.7)  # 区切りのピンポン
    save('cue_section', bell(t, 1046.5, 0.3) + bell(t, 1318.5, 0.4, 0.12), 0.4)

    t = T(0.12)  # メニューのポコッ
    f = 900 * (1 + 0.3 * np.exp(-t / 0.01))
    save('menu', osc(f) * dec(t, 0.03) + 0.2 * hp(noise(0.12), 3000) * dec(t, 0.002), 0.45)


if __name__ == '__main__':
    print('効果音を作ります → sounds/')
    make()
