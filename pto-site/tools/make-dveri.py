#!/usr/bin/env python3
"""Два рилса «Храмовые двери, Елпатьево»: tools/video/dveri.html → MP4 1080×1920, 60 кадров/с, 42 с.

    ?v=litceh — от лица заказчика, Литейного цеха №1 (тёмный металл и расплав, ре минор);
    ?v=xpto   — тот же монтаж в синем стиле X-PTO (ре мажор).

Шаги: отрезки видео (tools/video/reels/dveri.json) режутся в кадры по 60 в секунду; музыка пишется
нотами здесь же и играется сэмплами SoundFont MuseScore General (MIT) — смены сцен стоят на долях
(120 ударов, такт = 2 с), в монтаже удар на каждой смене кадра; кадры снимает tools/make-video.py,
звук — −14 LUFS одним множителем.

Нужны: ffmpeg, fluidsynth и SoundFont (apt install fluidsynth musescore-general-soundfont),
python-пакеты playwright и mido.

    python3 tools/make-dveri.py --v litceh --out litceh.mp4
    python3 tools/make-dveri.py --v xpto --frames 2 7 12 18 25 30 36 40 --out kadr.png
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
REEL = TOOLS / "video" / "reels" / "dveri"
CFG = json.loads((TOOLS / "video" / "reels" / "dveri.json").read_text(encoding="utf-8"))
SOUNDFONTS = ["/usr/share/sounds/sf3/MuseScore_General_Full.sf3", "/usr/share/sounds/sf3/MuseScore_General.sf3",
              "/usr/share/sounds/sf2/FluidR3_GM.sf2"]


def ffmpeg_bin():
    ff = os.environ.get("FFMPEG") or shutil.which("ffmpeg")
    if not ff:
        sys.exit("Не найден ffmpeg: укажите путь в переменной FFMPEG")
    return ff


def cut_clips(ff):
    """Кадры отрезков: исходники уже 60 кадров/с, поэтому только растяжка по времени и кадрирование."""
    fps = CFG["fps"]
    for c in CFG["clips"]:
        out = REEL / "_frames" / c["name"]
        n = round((c["until"] - c["at"]) * fps)
        stamp = out / "stamp.json"
        key = json.dumps(c, sort_keys=True)
        if stamp.exists() and stamp.read_text() == key and len(list(out.glob("*.jpg"))) >= n:
            continue
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir(parents=True)
        k = (c["until"] - c["at"]) / (c["to"] - c["from"])
        w, h = c["w"], c["h"]
        vf = (f"setpts=(PTS-STARTPTS)*{k:.5f},fps={fps},"
              f"scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,crop={w}:{h},"
              f"unsharp=5:5:0.5:5:5:0,eq=contrast=1.05:saturation=1.05")
        subprocess.run([ff, "-y", "-loglevel", "error", "-ss", f"{c['from']}", "-t", f"{c['to'] - c['from'] + 0.2}",
                        "-i", str(REEL / c["src"]), "-vf", vf, "-frames:v", str(n), "-q:v", "2",
                        str(out / "%04d.jpg")], check=True)
        got = len(list(out.glob("*.jpg")))
        if got < n:
            sys.exit(f"Клип {c['name']}: {got} кадров из {n}")
        stamp.write_text(key)
        print(f"  клип {c['name']}: {n} кадров")


# ---------------------------------------------------------------- музыка
BPM = 120          # доля 0,5 с, такт 2 с; 21 такт = 42 с
NOTE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def midi(n):
    name, octave = n[:-1], int(n[-1])
    return 12 * (octave + 1) + NOTE[name[0]] + name.count("#") - name.count("b")


CHORDS = {
    "Dm": ["D", "F", "A"], "Bb": ["Bb", "D", "F"], "F": ["F", "A", "C"], "C": ["C", "E", "G"], "Gm": ["G", "Bb", "D"],
    "A": ["A", "C#", "E"], "A7": ["A", "C#", "E", "G"], "D": ["D", "F#", "A"], "Bm": ["B", "D", "F#"],
    "G": ["G", "B", "D"], "Em": ["E", "G", "B"], "F#m": ["F#", "A", "C#"],
}
# по аккорду на полтакта; разделы: 0–1 заставка, 2–4 о заказчике, 5–7 храм, 8–10 двери, 11–13 цифры,
# 14–16 монтаж, 17–18 портал (удар на 34 с), 19–20 финал
HARM = {
    "litceh": [("Dm", "Dm"), ("Bb", "A"), ("Dm", "Bb"), ("F", "C"), ("Gm", "A"), ("Dm", "Bb"), ("F", "C"), ("Gm", "A"),
               ("Dm", "F"), ("Bb", "C"), ("Gm", "A"), ("Dm", "Bb"), ("F", "C"), ("Gm", "A7"), ("Dm", "Dm"), ("Bb", "Bb"),
               ("A", "A7"), ("Dm", "Bb"), ("Gm", "A"), ("Dm", "Bb"), ("Dm", "Dm")],
    "xpto":   [("D", "D"), ("G", "A"), ("D", "Bm"), ("G", "A"), ("Em", "A"), ("D", "Bm"), ("G", "A"), ("Em", "A7"),
               ("D", "F#m"), ("G", "A"), ("Em", "A"), ("D", "Bm"), ("G", "A"), ("Em", "A7"), ("Bm", "Bm"), ("G", "G"),
               ("A", "A7"), ("D", "Bm"), ("G", "A"), ("D", "G"), ("D", "D")],
}
# тема: «нота:доли», по такту на строку; звучит в разделах «храм», «двери» и в финале
THEME = {
    "litceh": ["D5:1.5 E5:.5 F5:1 A5:1", "Bb5:1 A5:1 G5:1 E5:1", "F5:1.5 G5:.5 A5:1 D5:1", "D5:1 E5:1 F5:1 G5:1",
               "A5:1.5 G5:.5 F5:1 D5:1", "E5:2 C#5:2"],
    "xpto":   ["F#5:1.5 G5:.5 A5:1 D6:1", "B5:1 A5:1 G5:1 E5:1", "F#5:1.5 E5:.5 D5:1 F#5:1", "G5:1 F#5:1 E5:1 A5:1",
               "B5:1.5 A5:.5 G5:1 F#5:1", "E5:2 C#5:2"],
}
GM = {"strings": 48, "slow": 49, "cello": 42, "bass": 43, "horn": 60, "brass": 61, "trumpet": 56, "timp": 47,
      "taiko": 116, "bells": 14, "harp": 46, "glock": 9, "choir": 52, "piano": 0}


def section(bar):
    return ("intro" if bar < 2 else "about" if bar < 5 else "church" if bar < 8 else "door" if bar < 11
            else "specs" if bar < 14 else "montage" if bar < 17 else "portal" if bar < 19 else "end")


def compose(v):
    notes, cc = [], []
    minor = v == "litceh"
    ch = {"mel": (0, GM["horn"] if minor else GM["strings"]), "pad": (1, GM["slow"]), "acc": (2, GM["strings"]),
          "vc": (3, GM["cello"]), "cb": (4, GM["bass"]), "hn": (5, GM["brass"]), "tp": (6, GM["timp"]),
          "tk": (7, GM["taiko"]), "bl": (8, GM["bells"] if minor else GM["glock"]), "hp": (10, GM["harp"]),
          "ch": (11, GM["choir"]), "tr": (12, GM["trumpet"])}

    def add(key, n, start, dur, vel):
        c, p = ch[key]
        notes.append((c, p, n if isinstance(n, int) else midi(n), start, dur, max(1, min(127, int(vel)))))

    def tones(name, low, high):
        out = []
        for nm in CHORDS[name]:
            for o in range(1, 8):
                m = midi(nm + str(o))
                if low <= m <= high:
                    out.append(m)
        return sorted(out)

    def root(name):
        r = midi(CHORDS[name][0] + "2")
        return r - 12 if r > midi("B2") else r

    # тема — в «храме» и «дверях» (такты 5–10), в финале её начало
    for start_bar, lines in ((5, THEME[v]), (19, THEME[v][:2])):
        pos = start_bar * 4.0
        for line in lines:
            for tok in line.split():
                name, d = tok.split(":")
                d = float(d)
                if name != "r":
                    vel = 92 if start_bar == 5 else 80
                    add("mel", name, pos, d * .96, vel)
                    if not minor and start_bar == 19:
                        add("bl", midi(name) + 12, pos, .5, 70)
                pos += d

    for bar, halves in enumerate(HARM[v]):
        sec = section(bar)
        for hi, chord in enumerate(halves):
            s = bar * 4 + hi * 2
            r2 = root(chord)
            mid = tones(chord, midi("F3"), midi("D5"))[:4]
            if sec == "intro":
                for m in mid: add("pad", m, s, 2.05, 60 + bar * 14)
                add("cb", r2, s, 2.05, 70); add("vc", r2 + 12, s, 2.05, 66)
                if minor and hi == 0:
                    add("tk", midi("C3"), s, 1.0, 96 if bar == 0 else 110)
                    add("bl", midi("D5"), s + (1 if bar == 0 else 0), 3.0, 82)
                if not minor:
                    for i, m in enumerate(tones(chord, midi("D4"), midi("D6"))[:8]):
                        add("hp", m, s + i * .25, 1.8 - i * .15, 66 + i * 3)
                if bar == 1 and hi == 1:
                    for i in range(8): add("tp", midi("A2"), s + i * .25, .22, 50 + i * 8)
            elif sec in ("about", "church", "door", "specs"):
                drive = {"about": 0, "church": 1, "door": 2, "specs": 3}[sec]
                for i in range(4):                       # остинато восьмыми
                    add("vc", r2 + 12, s + i * .5, .42, (80 if i % 2 == 0 else 66) + drive * 4)
                add("cb", r2, s, 1.95, 72 + drive * 3)
                for m in mid[:3]: add("pad", m, s, 2.0, 50 + drive * 4)
                if drive >= 1:
                    for i in range(4):
                        for m in mid[:3]: add("acc", m, s + i * .5, .4, (58 if i % 2 == 0 else 48) + drive * 3)
                if drive >= 2: add("hn", tones(chord, midi("A3"), midi("A4"))[0], s, 2.0, 64 + drive * 4)
                if hi == 0: add("tp", r2 + 12 if r2 + 12 <= midi("F3") else r2, s, .5, 70 + drive * 6)
                if hi == 0 and drive >= 1: add("tk", midi("C3"), s, .8, 72 + drive * 6)
                if not minor and hi == 0 and sec == "specs":
                    add("bl", tones(chord, midi("D6"), midi("D7"))[0], s, .5, 64)
            elif sec == "montage":
                for i in range(8):                       # шестнадцатые, нарастание
                    for m in mid[:3]: add("acc", m, s + i * .25, .22, 54 + (bar - 14) * 10 + i)
                add("cb", r2, s, 2.0, 84); add("vc", r2 + 12, s, 2.0, 84)
                for m in tones(chord, midi("A3"), midi("E4"))[:2]: add("hn", m, s, 2.0, 74 + (bar - 14) * 8)
                add("tk", midi("C3"), s, .8, 118)        # удар на каждой смене кадра (раз в секунду)
                add("tp", r2 + 12 if r2 + 12 <= midi("F3") else r2, s, .5, 100)
                if minor: add("bl", midi("A5") if hi else midi("D6"), s, 1.5, 70)
                if bar == 16 and hi == 1:
                    for i in range(16): add("tp", midi("A2"), s + i * .125, .12, 60 + i * 4)
            elif sec == "portal":
                if bar == 17 and hi == 0:               # 34 с: тутти
                    tonic = "Dm" if minor else "D"
                    for m in tones(tonic, midi("D3"), midi("D6")): add("acc", m, s, 1.4, 120)
                    for m in tones(tonic, midi("D4"), midi("A5")): add("hn", m, s, 1.6, 116)
                    for m in tones(tonic, midi("D4"), midi("F#5" if not minor else "F5")): add("ch", m, s, 4.0, 90)
                    add("tk", midi("C3"), s, 1.0, 127); add("tp", midi("D3"), s, 1.0, 124)
                    add("cb", midi("D2"), s, 2.0, 110); add("vc", midi("D3"), s, 2.0, 110)
                    add("tr", midi("D5"), s, 1.2, 110 if not minor else 96)
                    add("bl", midi("D5"), s, 4.0, 100)
                else:
                    for m in mid: add("pad", m, s, 2.05, 62)
                    add("cb", r2, s, 2.0, 66)
                    for m in tones(chord, midi("D4"), midi("F5"))[:3]: add("ch", m, s, 2.0, 66)
                    for i, m in enumerate(tones(chord, midi("D4"), midi("B5"))[:6]): add("hp", m, s + i * .33, 1.6, 54)
            else:                                       # финал
                last = bar == 20 and hi == 1
                dur = 4.5 if last else 2.05
                for m in mid: add("pad", m, s, dur, 64)
                add("cb", r2, s, dur, 64); add("vc", r2 + 12, s, dur, 64)
                for m in tones(chord, midi("A3"), midi("F4"))[:2]: add("hn", m, s, dur, 58)
                for i, m in enumerate(tones(chord, midi("D3"), midi("D6"))[:10]): add("hp", m, s + i * .12, dur - i * .12, 62)
                if hi == 0 and bar == 19: add("tk", midi("C3"), s, .8, 100)
                if last:
                    add("tp", midi("D3"), s, 1.0, 70)
                    add("bl", midi("D6") if not minor else midi("D5"), s, 4.0, 80)

    vol = {0: 100, 1: 84, 2: 76, 3: 96, 4: 96, 5: 84, 6: 100, 7: 104, 8: 80, 10: 92, 11: 80, 12: 90}
    for c, val in vol.items():
        cc += [(c, 7, val, 0.0), (c, 91, 88, 0.0), (c, 93, 24, 0.0)]
    for i in range(33):                                  # заставка из тишины
        for c in (1, 3, 4): cc.append((c, 11, int(56 + 71 * i / 32), i * 0.125))
    for i in range(25):                                  # нарастание в монтаже 28–34 с
        for c in (2, 3, 4, 5): cc.append((c, 11, int(88 + 39 * i / 24), 56 + i * 0.5))
    return notes, cc


def write_midi(v, path):
    import mido
    notes, cc = compose(v)
    tpb, ev, progs = 480, [], {}
    for c, p, n, s, d, vel in notes:
        progs[c] = p
        ev.append((s, 1, mido.Message("note_on", channel=c, note=n, velocity=vel)))
        ev.append((s + d, 0, mido.Message("note_off", channel=c, note=n, velocity=0)))
    for c, num, val, s in cc:
        ev.append((s, -1, mido.Message("control_change", channel=c, control=num, value=val)))
    head = [mido.MetaMessage("set_tempo", tempo=int(60_000_000 / BPM), time=0)]
    for c, p in sorted(progs.items()):
        head.append(mido.Message("program_change", channel=c, program=p, time=0))
    ev.sort(key=lambda e: (e[0], e[1]))
    tr, last = mido.MidiTrack(head), 0
    for s, _, m in ev:
        tick = int(round(s * tpb))
        m.time = tick - last
        last = tick
        tr.append(m)
    mf = mido.MidiFile(ticks_per_beat=tpb)
    mf.tracks.append(tr)
    mf.save(path)


def render_music(ff, v, out):
    fs = shutil.which("fluidsynth")
    sf = next((s for s in SOUNDFONTS if Path(s).exists()), None)
    if not fs or not sf:
        sys.exit("Нужны fluidsynth и SoundFont: apt install fluidsynth musescore-general-soundfont")
    tmp = Path(tempfile.mkdtemp(prefix="xpto-dveri-"))
    mid, raw, shaped = tmp / "music.mid", tmp / "raw.wav", tmp / "shaped.wav"
    write_midi(v, mid)
    subprocess.run([fs, "-ni", "-q", "-g", "0.55", "-r", "48000", "-o", "synth.reverb.room-size=0.8",
                    "-o", "synth.reverb.damp=0.3", "-o", "synth.reverb.width=0.9", "-o", "synth.reverb.level=0.6",
                    "-o", "synth.chorus.active=0", "-F", str(raw), sf, str(mid)], check=True, stdout=subprocess.DEVNULL)
    dur = CFG["duration"]
    subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(raw), "-af",
                    f"atrim=0:{dur},afade=t=in:d=0.05,afade=t=out:st={dur - 1.5}:d=1.5,"
                    "equalizer=f=60:t=q:w=1:g=2,equalizer=f=250:t=q:w=1.2:g=-2,equalizer=f=9000:t=h:w=4000:g=2",
                    str(shaped)], check=True)
    log = subprocess.run([ff, "-hide_banner", "-i", str(shaped), "-af", "ebur128", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    lufs = float([l for l in log.splitlines() if l.strip().startswith("I:")][-1].split()[1])
    subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(shaped), "-af",
                    f"volume={-14 - lufs:.2f}dB,alimiter=limit=0.84:attack=3:release=60:level=disabled",
                    "-ar", "48000", str(out)], check=True)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--v", choices=["litceh", "xpto"], required=True, help="вариант оформления")
    ap.add_argument("--out", help="MP4 (или PNG для --frames, WAV для --music-only)")
    ap.add_argument("--frames", type=float, nargs="*", help="только контрольные кадры (секунды) в PNG")
    ap.add_argument("--music-only", action="store_true")
    args = ap.parse_args()
    out = args.out or str(ROOT / f"rils-dveri-{args.v}.mp4")
    ff = ffmpeg_bin()
    page = f"/tools/video/dveri.html?v={args.v}&capture"
    if args.music_only:
        render_music(ff, args.v, out)
        print(f"Музыка: {out}")
        return 0
    cut_clips(ff)
    if args.frames is not None:
        return subprocess.run([sys.executable, str(TOOLS / "make-video.py"), "--page", page, "--out", out,
                               "--frames", *map(str, args.frames)]).returncode
    music = Path(tempfile.mkdtemp(prefix="xpto-dveri-")) / "music.wav"
    render_music(ff, args.v, music)
    return subprocess.run([sys.executable, str(TOOLS / "make-video.py"), "--page", page, "--fps", str(CFG["fps"]),
                           "--duration", str(CFG["duration"]), "--music", str(music), "--out", out]).returncode


if __name__ == "__main__":
    sys.exit(main())
