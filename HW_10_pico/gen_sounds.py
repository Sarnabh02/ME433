"""
Generates all sound effects and music for NOVA BLAST using numpy synthesis.
Run once; skips files that already exist.
"""
import os, wave
import numpy as np

SR = 44100

# ─── Utilities ────────────────────────────────────────────────────────────────
def save(path, sig):
    sig = np.clip(sig, -1.0, 1.0)
    data = (sig * 32767).astype(np.int16)
    with wave.open(path, 'w') as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(SR)
        f.writeframes(data.tobytes())

def adsr_env(n, a, d, sl, r):
    env = np.zeros(n)
    a_n = min(int(a*SR), n); d_n = min(int(d*SR), n-a_n)
    r_n = min(int(r*SR), n-a_n-d_n); s_n = n - a_n - d_n - r_n
    if a_n: env[:a_n] = np.linspace(0, 1, a_n)
    if d_n: env[a_n:a_n+d_n] = np.linspace(1, sl, d_n)
    if s_n: env[a_n+d_n:a_n+d_n+s_n] = sl
    if r_n: env[n-r_n:] = np.linspace(sl, 0, r_n)
    return env

def saw(freq, t):  return 2.0*((t*freq) % 1.0) - 1.0
def sqr(freq, t):  return np.where((t*freq % 1.0) < 0.5, 1.0, -1.0).astype(float)
def tri(freq, t):
    p = (t*freq) % 1.0
    return np.where(p < 0.5, 4*p-1, 3-4*p).astype(float)

# ─── Sound Effects ────────────────────────────────────────────────────────────
def shoot():
    dur = 0.10; n = int(SR*dur); t = np.linspace(0, dur, n)
    freq = np.exp(np.linspace(np.log(880), np.log(110), n))
    phase = np.cumsum(2*np.pi*freq/SR)
    env = np.exp(-t*28)
    return (np.sin(phase)*0.55 + np.clip(np.sin(phase), -0.5, 0.5)*0.35) * env * 0.5

def explosion():
    dur = 0.5; n = int(SR*dur); t = np.linspace(0, dur, n)
    rng = np.random.default_rng(42)
    noise = rng.uniform(-1, 1, n)
    # bandpass around 150 Hz
    spec = np.fft.rfft(noise)
    freqs = np.fft.rfftfreq(n, 1/SR)
    spec *= np.exp(-((freqs-150)**2)/(2*120**2))
    nb = np.fft.irfft(spec, n); nb /= (np.max(np.abs(nb)) + 1e-9)
    lf = np.sin(2*np.pi*55*t) * np.exp(-t*14)
    env = (1-np.exp(-t*100)) * np.exp(-t*7)
    return np.clip((nb*0.65 + lf*0.35)*env, -1, 1) * 0.9

def big_explosion():
    dur = 1.8; n = int(SR*dur); t = np.linspace(0, dur, n)
    rng = np.random.default_rng(7)
    noise = rng.uniform(-1, 1, n)
    kernel = np.ones(60)/60
    noise_lp = np.convolve(noise, kernel, 'same')
    lf1 = np.sin(2*np.pi*30*t) * np.exp(-t*2.2)
    lf2 = np.sin(2*np.pi*65*t) * np.exp(-t*4)
    env = (1-np.exp(-t*80)) * np.exp(-t*2.8)
    impact_n = int(0.08*SR)
    impact = np.sin(2*np.pi*20*t[:impact_n]) * np.linspace(1, 0, impact_n)
    sig = (noise_lp*0.5 + lf1*0.3 + lf2*0.2) * env
    sig[:impact_n] += impact*0.5
    return np.clip(sig/np.max(np.abs(sig)+1e-9)*0.95, -1, 1)

def powerup():
    dur = 0.36; n = int(SR*dur); sig = np.zeros(n)
    notes = [523.25, 659.25, 783.99, 1046.5]  # C5 E5 G5 C6
    nd = n // 4
    for i, freq in enumerate(notes):
        s = i*nd; count = min(nd, n-s)
        tl = np.linspace(0, count/SR, count)
        env = adsr_env(count, 0.003, 0.04, 0.5, 0.08)
        sig[s:s+count] = (np.sin(2*np.pi*freq*tl)*0.5 +
                          np.sin(2*np.pi*freq*2*tl)*0.25 +
                          np.sin(2*np.pi*freq*3*tl)*0.1) * env * 0.42
    return sig

def player_hit():
    dur = 0.30; n = int(SR*dur); t = np.linspace(0, dur, n)
    rng = np.random.default_rng(99)
    noise = rng.uniform(-1, 1, n)
    freq = np.linspace(280, 50, n)
    phase = np.cumsum(2*np.pi*freq/SR)
    env = np.exp(-t*11)
    return (np.sin(phase)*0.55 + noise*0.45) * env * 0.75

def neutralize():
    dur = 0.07; n = int(SR*dur); t = np.linspace(0, dur, n)
    rng = np.random.default_rng(13)
    noise = rng.uniform(-1, 1, n)
    freq = np.linspace(3200, 800, n)
    phase = np.cumsum(2*np.pi*freq/SR)
    env = np.exp(-t*85)
    return (np.sin(phase)*0.4 + noise*0.6) * env * 0.38

def combo():
    dur = 0.22; n = int(SR*dur); sig = np.zeros(n)
    notes = [440.0, 554.37, 659.25]  # A4 C#5 E5
    nd = n // 3
    for i, freq in enumerate(notes):
        s = i*nd; count = min(nd, n-s)
        tl = np.linspace(0, count/SR, count)
        env = np.exp(-tl*28)
        sig[s:s+count] = np.sin(2*np.pi*freq*tl) * env * 0.28
    return sig

def boss_warning():
    dur = 0.55; n = int(SR*dur); sig = np.zeros(n)
    for i, freq in enumerate([220.0, 185.0, 220.0, 277.18]):
        nd = n//4; s = i*nd; count = min(nd, n-s)
        tl = np.linspace(0, count/SR, count)
        env = adsr_env(count, 0.005, 0.05, 0.6, 0.05)
        sig[s:s+count] = (sqr(freq,tl)*0.5 + sqr(freq*2,tl)*0.2) * env * 0.35
    return sig

# ─── Background Music (synthesised) ──────────────────────────────────────────
def bg_music():
    BPM   = 138
    beat  = SR * 60 / BPM
    BAR   = beat * 4
    BARS  = 8
    N     = int(BAR * BARS)
    sig   = np.zeros(N)
    t_all = np.arange(N) / SR
    rng   = np.random.default_rng(55)

    # helper: stamp a note into sig
    def stamp(beat_pos, freq, dur_beats, osc, amp, a=0.005, d=0.04, sl=0.55, r=0.06):
        s = int(beat_pos * beat)
        n = int(dur_beats * beat)
        e = min(s+n, N)
        if s >= N: return
        count = e - s
        tl = np.arange(count)/SR
        env = adsr_env(count, a, d, sl, r)
        sig[s:e] += osc(freq, tl) * env * amp

    # ── Kick (4-on-the-floor) ─────────────────────────────────────────────────
    kd = int(0.18*SR)
    kt = np.linspace(0, 0.18, kd)
    kfreq = np.exp(np.linspace(np.log(200), np.log(38), kd))
    kphase = np.cumsum(2*np.pi*kfreq/SR)
    kick = np.sin(kphase) * np.exp(-kt*28) * 0.82
    kick[:int(0.003*SR)] *= np.linspace(0,1,int(0.003*SR))
    for b in range(int(BARS*4)):
        s = int(b*beat); e = min(s+kd, N)
        sig[s:e] += kick[:e-s]

    # ── Snare (2 & 4) ─────────────────────────────────────────────────────────
    sd = int(0.22*SR)
    st = np.linspace(0, 0.22, sd)
    snare = (rng.uniform(-1,1,sd)*0.7 + np.sin(2*np.pi*175*st)*0.3) * np.exp(-st*18) * 0.48
    for b in range(int(BARS*4)):
        if b % 4 in (1, 3):
            s = int(b*beat); e = min(s+sd, N)
            sig[s:e] += snare[:e-s]

    # ── Hi-hat (16th notes) ───────────────────────────────────────────────────
    hd = int(0.04*SR)
    hn = rng.uniform(-1, 1, hd)
    hh_c = hn * np.exp(-np.linspace(0,.04,hd)*90) * 0.22
    hh_o = hn * np.exp(-np.linspace(0,.04,hd)*28) * 0.16
    for sixteenth in range(int(BARS*16)):
        s = int(sixteenth * beat/4); e = min(s+hd, N)
        h = hh_o if sixteenth % 4 in (1,3) else hh_c
        sig[s:e] += h[:e-s]

    # ── Bass line (A minor pentatonic) ────────────────────────────────────────
    A2=110.0; C3=130.81; E2=82.41; G2=98.0; D3=146.83; E3=164.81
    bass_2bar = [  # (beat_offset, freq, dur)
        (0, A2, 0.45), (1, A2, 0.45), (2, C3, 0.45), (3, E2, 0.45),
        (4, A2, 1.4),                  (6, G2, 1.4),
        (8, A2, 0.45), (9, C3, 0.45), (10, D3, 0.45), (11, E3, 0.45),
        (12, A2, 0.9), (13, C3, 0.45),(14, G2, 0.45), (15, A2, 0.9),
    ]
    for beat_off, freq, dur in bass_2bar:
        for rep in range(BARS // 4):
            stamp(rep*16 + beat_off, freq, dur, saw, 0.16, a=0.005, d=0.06, sl=0.55, r=0.04)

    # ── Lead melody ───────────────────────────────────────────────────────────
    A4=440.0; C5=523.25; D5=587.33; E5=659.25; G5=784.0; F5=698.46; A5=880.0
    melody = [
        (0,E5,0.9),(1,D5,0.45),(1.5,C5,0.45),(2,A4,0.9),(3,C5,0.9),
        (4,E5,0.45),(4.5,G5,0.45),(5,E5,0.45),(5.5,D5,0.45),(6,C5,1.4),(7.5,A4,0.45),
        (8,E5,0.45),(8.5,D5,0.45),(9,C5,0.9),(10,A4,0.45),(10.5,C5,0.45),(11,D5,0.9),
        (12,E5,1.4),(13.5,G5,0.45),(14,F5,0.45),(14.5,E5,0.45),(15,D5,0.7),(15.75,C5,0.2),
    ]
    for beat_off, freq, dur in melody:
        for rep in range(BARS // 4):
            stamp(rep*16 + beat_off, freq, dur, tri, 0.11, a=0.01, d=0.05, sl=0.5, r=0.08)

    # ── Atmosphere pad (A minor chord sustain) ────────────────────────────────
    for freq, amp in [(220,0.035),(330,0.025),(440,0.018),(550,0.012)]:
        lfo = 1 + 0.018*np.sin(2*np.pi*4.7*t_all)
        fade = 0.5*(1 - np.cos(np.pi*np.minimum(t_all/0.6, 1.0)))
        sig += tri(freq, t_all) * fade * amp * lfo

    # ── Normalize ─────────────────────────────────────────────────────────────
    peak = np.max(np.abs(sig))
    return (sig / peak * 0.88) if peak > 0 else sig

# ─── Entry point ──────────────────────────────────────────────────────────────
def ensure_sounds(game_file):
    base   = os.path.dirname(os.path.abspath(game_file))
    s_dir  = os.path.join(base, 'sounds')
    m_dir  = os.path.join(base, 'music')
    os.makedirs(s_dir, exist_ok=True)
    os.makedirs(m_dir, exist_ok=True)

    effects = {
        'shoot':        shoot,
        'explosion':    explosion,
        'big_explosion':big_explosion,
        'powerup':      powerup,
        'player_hit':   player_hit,
        'neutralize':   neutralize,
        'combo':        combo,
        'boss_warning': boss_warning,
    }
    for name, fn in effects.items():
        path = os.path.join(s_dir, f'{name}.wav')
        if not os.path.exists(path):
            print(f'  generating {name}.wav ...')
            save(path, fn())

    music_path = os.path.join(m_dir, 'bg.wav')
    if not os.path.exists(music_path):
        print('  generating bg music ...')
        save(music_path, bg_music())

if __name__ == '__main__':
    print('Generating sounds...')
    ensure_sounds(__file__)
    print('Done.')
