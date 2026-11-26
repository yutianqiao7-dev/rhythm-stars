"""掛け声の素材(sounds/voice_*.wav)を Windows の音声合成(Microsoft Haruka)で作るスクリプト。
前後の無音を削り、少し高く・速くして、声の頭がぴったり拍に乗るようにそろえる。
VOICEVOX や自分の声で録った wav に替えたいときは、同じ名前で sounds に置けばよい。

使い方:  python tools/make_voices.py   → そのあと pack-sounds.bat
"""
import os
import subprocess
import tempfile
import numpy as np
from scipy import signal
from scipy.io import wavfile

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'sounds')

# 名前: (読ませる文, 高さの倍率, 最長の秒数)
VOICES = {
    'voice_hai':     ('はいっ', 1.18, 0.40),
    'voice_1':       ('いち', 1.18, 0.42),
    'voice_2':       ('にい', 1.18, 0.42),
    'voice_3':       ('さん', 1.18, 0.42),
    'voice_4':       ('よん', 1.18, 0.42),
    'voice_5':       ('ごお', 1.18, 0.42),
    'voice_6':       ('ろく', 1.18, 0.42),
    'voice_7':       ('なな', 1.18, 0.42),
    'voice_rest':    ('ひとやすみ', 1.12, 1.2),
    'voice_result2': ('ハイレベル!', 1.12, 1.5),
    'voice_result1': ('へいぼん', 1.08, 1.5),
    'voice_result0': ('やりなおし', 1.05, 1.5),
}

PS = r'''
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$v = $s.GetInstalledVoices() | Where-Object { $_.VoiceInfo.Culture.Name -eq 'ja-JP' } | Select-Object -First 1
if (-not $v) { Write-Error 'no ja-JP voice'; exit 1 }
$s.SelectVoice($v.VoiceInfo.Name)
$s.Rate = 2
$fmt = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(44100, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono)
foreach ($line in [IO.File]::ReadAllLines($args[0], [Text.Encoding]::UTF8)) {
  $p = $line.Split("`t")
  $s.SetOutputToWaveFile($p[1], $fmt)
  $s.Speak($p[0])
}
$s.SetOutputToNull()
'''


def process(y, sr, pitch, max_sec):
    y = y.astype(np.float64) / 32768
    # 少し高く・速く(再生速度を上げるのと同じ)
    n = int(len(y) / pitch)
    y = signal.resample_poly(y, 100, int(round(100 * pitch)))[:n]
    # 前後の無音を削る(声の頭が 0 秒目に来るようにする)
    a = np.abs(y)
    thr = 0.04 * a.max()
    on = max(0, np.argmax(a > thr) - int(sr * 0.004))
    off = len(a) - np.argmax(a[::-1] > thr * 0.5)
    y = y[on:min(off + int(sr * 0.03), on + int(sr * max_sec))]
    y[:int(sr * 0.003)] *= np.linspace(0, 1, int(sr * 0.003))
    k = min(len(y), int(sr * 0.04))
    y[-k:] *= np.linspace(1, 0, k)
    y = y / (np.abs(y).max() + 1e-9) * 0.8
    return y


def make():
    os.makedirs(OUT, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        lst = os.path.join(tmp, 'list.txt')
        ps1 = os.path.join(tmp, 'tts.ps1')
        with open(lst, 'w', encoding='utf-8') as f:
            for name, (text, _, _) in VOICES.items():
                f.write(f'{text}\t{os.path.join(tmp, name + ".wav")}\n')
        with open(ps1, 'w', encoding='utf-8-sig') as f:
            f.write(PS)
        subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', ps1, lst], check=True)
        for name, (text, pitch, max_sec) in VOICES.items():
            sr, y = wavfile.read(os.path.join(tmp, name + '.wav'))
            y = process(y, sr, pitch, max_sec)
            wavfile.write(os.path.join(OUT, name + '.wav'), sr, (y * 32767).astype(np.int16))
            print(f'  {name:14s} 「{text}」 {len(y) / sr:.2f}s')


if __name__ == '__main__':
    print('掛け声を作ります → sounds/')
    make()
