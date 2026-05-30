"""
NOVA BLAST — Arcade Space Shooter
Run with:  pgzrun nova_blast.py
Controls:  ARROWS / WASD = move   SPACE / Z = shoot   P = pause
"""
import pgzrun
import pygame
import random
import math
import gen_sounds; gen_sounds.ensure_sounds(__file__)

_shoot_throttle    = 0
_neutralize_throttle = 0
_music_playing     = False

def _sfx(name):
    try: getattr(sounds, name).play()
    except Exception: pass

WIDTH  = 480
HEIGHT = 720
TITLE  = "NOVA BLAST"

# ─── Colours ──────────────────────────────────────────────────────────────────
C_BG      = (0,   0,  20)
C_CYAN    = (0,  255, 255)
C_YELLOW  = (255, 220,  0)
C_RED     = (255,  50,  50)
C_GREEN   = (0,  220,  80)
C_ORANGE  = (255, 140,  0)
C_MAGENTA = (200,  0,  200)
C_WHITE   = (255, 255, 255)
C_GREY    = (120, 120, 140)

# ─── Game state ───────────────────────────────────────────────────────────────
game_state  = "title"   # title | playing | paused | gameover
score       = 0
hi_score    = 0
wave        = 0
combo       = 0
combo_timer = 0

# ─── Entity lists ─────────────────────────────────────────────────────────────
player        = {}
bullets       = []
enemy_bullets = []
enemies       = []
particles     = []
powerups      = []
stars         = []
score_popups  = []
boss          = None

# ─── Timing helpers ───────────────────────────────────────────────────────────
t = 0   # global frame counter

# ─── Stars ────────────────────────────────────────────────────────────────────
def init_stars():
    global stars
    stars = [{"x": random.random()*WIDTH,
              "y": random.random()*HEIGHT,
              "s": random.random()*1.4+0.3,
              "sp": random.random()*1.2+0.4}
             for _ in range(130)]

# ─── Player ───────────────────────────────────────────────────────────────────
def init_player():
    global player
    player = {
        "x": WIDTH/2, "y": HEIGHT-90,
        "w": 28, "h": 34, "speed": 4.5,
        "hp": 10, "max_hp": 10,
        "shield": 0, "rapid": 0, "spread": 0, "laser": 0,
        "iframes": 0,
        "fire_timer": 0,
        "thrust_t": 0,
    }

def draw_ship(p):
    if p["iframes"] > 0 and (p["iframes"] // 4) % 2 == 1:
        return
    x, y = int(p["x"]), int(p["y"])
    surf = screen.surface

    # Thruster flame
    fl = int(16 + math.sin(p["thrust_t"])*5)
    for i in range(fl, 0, -3):
        alpha = i / fl
        c = (int(0*alpha), int(100*alpha), int(255*alpha))
        pygame.draw.polygon(surf, c, [
            (x-5, y+12), (x, y+12+i), (x+5, y+12)
        ])
    # Side thrusters
    fl2 = fl // 2
    for i in range(fl2, 0, -3):
        alpha = i / max(fl2,1)
        c = (0, int(80*alpha), int(200*alpha))
        pygame.draw.polygon(surf, c, [(x-13, y+6), (x-9, y+6+i), (x-7, y+6)])
        pygame.draw.polygon(surf, c, [(x+7,  y+6), (x+11, y+6+i),(x+13, y+6)])

    # Wings
    pygame.draw.polygon(surf, (0, 50, 100), [
        (x-14, y+6), (x-22, y+14), (x-15, y+12)
    ])
    pygame.draw.polygon(surf, (0, 50, 100), [
        (x+14, y+6), (x+22, y+14), (x+15, y+12)
    ])

    # Hull
    hull_pts = [
        (x,    y-16),
        (x+13, y+6),
        (x+9,  y+12),
        (x-9,  y+12),
        (x-13, y+6),
    ]
    pygame.draw.polygon(surf, (20, 80, 160), hull_pts)
    pygame.draw.polygon(surf, C_CYAN, hull_pts, 2)

    # Centre stripe
    pygame.draw.line(surf, (60,140,220), (x, y-16), (x, y+12), 2)

    # Cockpit
    pygame.draw.ellipse(surf, (0, 180, 220, 120),
                        pygame.Rect(x-5, y-10, 10, 12))
    pygame.draw.ellipse(surf, C_CYAN,
                        pygame.Rect(x-5, y-10, 10, 12), 1)

    # Shield ring
    if p["shield"] > 0:
        pulse = int(80 + 60*math.sin(t*0.12))
        pygame.draw.circle(surf, (0, pulse, 255), (x, y), 27, 2)

def move_player():
    spd = player["speed"]
    hw, hh = player["w"]//2, player["h"]//2
    if keyboard.left  or keyboard.a: player["x"] = max(hw+2, player["x"]-spd)
    if keyboard.right or keyboard.d: player["x"] = min(WIDTH-hw-2, player["x"]+spd)
    if keyboard.up    or keyboard.w: player["y"] = max(hh+2, player["y"]-spd*0.7)
    if keyboard.down  or keyboard.s: player["y"] = min(HEIGHT-hh-2, player["y"]+spd*0.7)
    player["thrust_t"] += 0.18
    if player["iframes"] > 0: player["iframes"] -= 1

# ─── Shooting ─────────────────────────────────────────────────────────────────
def shoot():
    global _shoot_throttle
    rate = 6 if player["rapid"] > 0 else 14
    player["fire_timer"] += 1
    if player["fire_timer"] < rate:
        return
    player["fire_timer"] = 0
    _shoot_throttle += 1
    if _shoot_throttle % 3 == 1:
        _sfx('shoot')
    x, y = player["x"], player["y"]-16

    if player["laser"] > 0:
        bullets.append({"x":x, "y":y, "dx":0, "dy":-22, "w":5, "h":45, "kind":"laser"})
    elif player["spread"] > 0:
        for ang in [-18, -9, 0, 9, 18]:
            r = math.radians(ang)
            bullets.append({"x":x, "y":y, "dx":math.sin(r)*14, "dy":-14,
                             "w":4, "h":9, "kind":"spread"})
    else:
        bullets.append({"x":x-8, "y":y, "dx":0, "dy":-16, "w":3, "h":12, "kind":"normal"})
        bullets.append({"x":x+8, "y":y, "dx":0, "dy":-16, "w":3, "h":12, "kind":"normal"})

def draw_bullets():
    surf = screen.surface
    for b in bullets:
        bx, by = int(b["x"]), int(b["y"])
        if b["kind"] == "laser":
            for i in range(b["h"], 0, -4):
                alpha = i / b["h"]
                c = (255, int(200*alpha), 0)
                pygame.draw.line(surf, c, (bx, by-i), (bx, by-i+4), 5)
        elif b["kind"] == "spread":
            pygame.draw.circle(surf, C_GREEN, (bx, by), 4)
            pygame.draw.circle(surf, (180,255,200), (bx, by), 2)
        else:
            pygame.draw.ellipse(surf, C_CYAN,
                                pygame.Rect(bx-2, by-6, 4, 12))
            pygame.draw.ellipse(surf, C_WHITE,
                                pygame.Rect(bx-1, by-4, 2, 6))

# ─── Particles ────────────────────────────────────────────────────────────────
def spawn_explosion(x, y, color, count=20, size=5):
    for _ in range(count):
        angle = random.random()*math.pi*2
        speed = random.random()*4+1
        particles.append({
            "x": x, "y": y,
            "dx": math.cos(angle)*speed,
            "dy": math.sin(angle)*speed,
            "r": random.random()*size+1,
            "life": 1.0,
            "decay": random.random()*0.03+0.02,
            "color": color,
        })

def spawn_spark(x, y):
    global _neutralize_throttle
    _neutralize_throttle += 1
    if _neutralize_throttle % 2 == 1:
        _sfx('neutralize')
    for _ in range(10):
        angle = random.random()*math.pi*2
        speed = random.random()*5+2
        particles.append({
            "x": x, "y": y,
            "dx": math.cos(angle)*speed,
            "dy": math.sin(angle)*speed,
            "r": random.random()*2+1,
            "life": 1.0, "decay": 0.1,
            "color": (255, 255, 100),
        })

def spawn_hit(x, y):
    for _ in range(8):
        particles.append({
            "x": x, "y": y,
            "dx": (random.random()-0.5)*7,
            "dy": (random.random()-0.5)*7,
            "r": random.random()*2.5+0.5,
            "life": 1.0, "decay": 0.08, "color": C_WHITE,
        })

def draw_particles():
    surf = screen.surface
    for p in particles:
        a = max(0.0, p["life"])
        r = max(1, int(p["r"]*a))
        c = tuple(int(ch*a) for ch in p["color"])
        try:
            pygame.draw.circle(surf, c, (int(p["x"]), int(p["y"])), r)
        except Exception:
            pass

# ─── Enemies ──────────────────────────────────────────────────────────────────
ENEMY_TYPES = {
    "drone":  {"hp":1, "pts":100, "w":24, "h":20, "color":(220,40,40),  "speed":1.2, "shoot_rate":0.0020, "bspeed":3.0},
    "tank":   {"hp":4, "pts":300, "w":30, "h":28, "color":(240,120,0),  "speed":0.7, "shoot_rate":0.0040, "bspeed":2.5},
    "swift":  {"hp":1, "pts":200, "w":20, "h":18, "color":(180,0,220),  "speed":2.5, "shoot_rate":0.0010, "bspeed":4.0},
    "bomber": {"hp":3, "pts":250, "w":34, "h":26, "color":(200,0,60),   "speed":0.5, "shoot_rate":0.0080, "bspeed":2.0},
}

def draw_enemy(e):
    surf = screen.surface
    x, y = int(e["x"]), int(e["y"])
    fl  = 1 if (e.get("iframes",0) > 0 and (e.get("iframes",0)//3) % 2 == 1) else 0
    c   = (255,255,255) if fl else e["color"]
    dim = tuple(max(0, ch//3) for ch in e["color"])

    kind = e["kind"]
    if kind == "drone":
        pygame.draw.polygon(surf, dim, [(x,y-10),(x+12,y+8),(x,y+3),(x-12,y+8)])
        pygame.draw.polygon(surf, c,   [(x,y-10),(x+12,y+8),(x,y+3),(x-12,y+8)], 2)
        pygame.draw.circle(surf, (255,120,120), (x, y+6), 4)
    elif kind == "tank":
        pygame.draw.rect(surf, dim, pygame.Rect(x-14,y-13,28,26))
        pygame.draw.rect(surf, c,   pygame.Rect(x-14,y-13,28,26), 2)
        pygame.draw.circle(surf, (255,200,0), (x,y), 5)
        pygame.draw.line(surf, c, (x-8,y-13),(x+8,y-13),2)
        pygame.draw.line(surf, c, (x-8,y+13),(x+8,y+13),2)
    elif kind == "swift":
        pygame.draw.polygon(surf, dim, [(x,y-9),(x+8,y+8),(x,y+4),(x-8,y+8)])
        pygame.draw.polygon(surf, c,   [(x,y-9),(x+8,y+8),(x,y+4),(x-8,y+8)], 2)
        pygame.draw.line(surf, c, (x-8,y+2),(x+8,y+2),1)
    elif kind == "bomber":
        pygame.draw.circle(surf, dim, (x,y), 13)
        pygame.draw.circle(surf, c,   (x,y), 13, 2)
        pygame.draw.circle(surf, (255,180,0), (x,y), 6)
        pygame.draw.circle(surf, C_WHITE, (x,y), 3)

    # HP bar for multi-HP enemies
    if e["max_hp"] > 1:
        bw = e["w"]
        pygame.draw.rect(surf, (60,0,0),   pygame.Rect(x-bw//2, y-e["h"]//2-7, bw, 3))
        hp_w = int(bw * e["hp"] / e["max_hp"])
        pygame.draw.rect(surf, (220,0,0),  pygame.Rect(x-bw//2, y-e["h"]//2-7, hp_w, 3))

    if e.get("iframes",0) > 0:
        e["iframes"] -= 1

def spawn_wave():
    global wave, boss
    wave += 1
    if wave % 5 == 0:
        spawn_boss()
        return
    type_names = ["drone","swift","tank","bomber"]
    rows = min(3 + wave//3, 6)
    cols = min(5 + wave//4, 9)
    type_idx = min(wave//3, len(type_names)-1)
    mix = wave > 6
    for r in range(rows):
        for c in range(cols):
            tname = random.choice(type_names[:type_idx+1]) if mix else type_names[min(r, type_idx)]
            td = ENEMY_TYPES[tname]
            ex = 50 + c*(WIDTH-100)/max(cols-1,1)
            ey = -90 - r*70
            enemies.append({
                "x": ex, "y": ey,
                "kind": tname,
                "hp": td["hp"], "max_hp": td["hp"],
                "pts": td["pts"],
                "w": td["w"], "h": td["h"],
                "color": td["color"],
                "speed": td["speed"],
                "shoot_rate": td["shoot_rate"],
                "bspeed": td["bspeed"],
                "dx": (random.random()-0.5)*1.5,
                "phase": random.random()*math.pi*2,
                "alive": True,
                "iframes": 0,
            })

# ─── Boss ─────────────────────────────────────────────────────────────────────
def spawn_boss():
    global boss
    _sfx('boss_warning')
    tier = wave // 5
    hp = 40 + tier*35
    boss_colors = [(200,0,200),(220,200,0),(220,40,40),(0,200,200)]
    boss = {
        "x": WIDTH/2, "y": -100,
        "w": 110, "h": 80,
        "hp": hp, "max_hp": hp,
        "phase": 0.0, "move_t": 0.0,
        "color": boss_colors[min(tier-1, 3)],
        "shoot_timer": 0,
        "alive": True,
        "tier": tier,
    }

def draw_boss():
    if not boss:
        return
    surf = screen.surface
    x, y = int(boss["x"]), int(boss["y"])
    c = boss["color"]
    dim = tuple(ch//3 for ch in c)

    # Body
    body = [(x,y-38),(x+52,y+10),(x+42,y+38),(x-42,y+38),(x-52,y+10)]
    pygame.draw.polygon(surf, dim, body)
    pygame.draw.polygon(surf, c,   body, 3)

    # Centre glow
    pulse_r = int(14 + 4*math.sin(t*0.1))
    pygame.draw.circle(surf, c,      (x,y), pulse_r)
    pygame.draw.circle(surf, C_WHITE,(x,y), pulse_r//2)

    # Cannons
    for ox in (-30, 0, 30):
        pygame.draw.rect(surf, (80,80,90), pygame.Rect(x+ox-4, y+22, 8, 18))
        pygame.draw.circle(surf, C_RED, (x+ox, y+40), 5)

    # Eyes
    for ex in (-16, 16):
        pygame.draw.circle(surf, (180,0,0),(x+ex, y-10), 8)
        pygame.draw.circle(surf, C_WHITE,  (x+ex, y-10), 3)

    # HP bar
    bw = 300; bh = 14
    bx = WIDTH//2 - bw//2; by = 10
    pygame.draw.rect(surf, (60,0,0),   pygame.Rect(bx, by, bw, bh))
    hp_w = int(bw * boss["hp"]/boss["max_hp"])
    # gradient-ish: left red → right green
    for i in range(hp_w):
        ratio = i/max(bw,1)
        rc = (int(220*(1-ratio)+0*ratio), int(0*(1-ratio)+200*ratio), 0)
        pygame.draw.line(surf, rc, (bx+i, by), (bx+i, by+bh-1))
    pygame.draw.rect(surf, C_WHITE, pygame.Rect(bx, by, bw, bh), 1)
    screen.draw.text(f"BOSS  WAVE {wave}", center=(WIDTH//2, 17),
                     color=C_WHITE, fontsize=15)

def boss_shoot():
    if not boss:
        return
    boss["shoot_timer"] += 1
    rate = max(14, 40 - boss["tier"]*4)
    if boss["shoot_timer"] % rate != 0:
        return
    pattern = int(boss["phase"]) % 3
    bx, by = boss["x"], boss["y"]+40
    if pattern == 0:
        for i in range(-2, 3):
            ang = math.pi/2 + i*0.22
            enemy_bullets.append({"x":bx,"y":by,"dx":math.cos(ang)*4,"dy":math.sin(ang)*4,"r":6,"color":boss["color"]})
    elif pattern == 1:
        ang = math.atan2(player["y"]-bx, player["x"]-bx)
        ang = math.atan2(player["y"]-boss["y"], player["x"]-boss["x"])
        for i in range(-1,2):
            enemy_bullets.append({"x":bx,"y":by,"dx":math.cos(ang+i*0.18)*3.5,"dy":math.sin(ang+i*0.18)*3.5,"r":6,"color":(255,220,0)})
    else:
        for i in range(8):
            ang = (i/8)*math.pi*2
            enemy_bullets.append({"x":boss["x"],"y":boss["y"],"dx":math.cos(ang)*2.2,"dy":math.sin(ang)*2.2,"r":5,"color":(200,0,200)})

# ─── Power-ups ────────────────────────────────────────────────────────────────
PU_COLORS = {"shield":C_CYAN,"rapid":C_YELLOW,"spread":C_GREEN,"laser":C_ORANGE,"life":(255,80,80)}
PU_ICONS  = {"shield":"S","rapid":"R","spread":"W","laser":"L","life":"♥"}
PU_TYPES  = list(PU_COLORS.keys())

def spawn_powerup(x, y):
    if random.random() > 0.25:
        return
    ptype = random.choice(PU_TYPES)
    powerups.append({"x":x,"y":y,"type":ptype,"dy":1.5,"angle":0.0})

def draw_powerups():
    surf = screen.surface
    for p in powerups:
        x, y = int(p["x"]), int(p["y"])
        c = PU_COLORS[p["type"]]
        ang = p["angle"]
        pts = []
        for i in range(6):
            a = ang + (i/6)*math.pi*2
            r = 12 if i%2==0 else 7
            pts.append((x+int(math.cos(a)*r), y+int(math.sin(a)*r)))
        dim = tuple(ch//3 for ch in c)
        pygame.draw.polygon(surf, dim, pts)
        pygame.draw.polygon(surf, c,   pts, 2)
        screen.draw.text(PU_ICONS[p["type"]], center=(x,y),
                         color=C_WHITE, fontsize=13)

def apply_powerup(ptype):
    _sfx('powerup')
    if ptype == "shield": player["shield"] = 300
    elif ptype == "rapid":  player["rapid"]  = 300
    elif ptype == "spread": player["spread"] = 300
    elif ptype == "laser":  player["laser"]  = 300
    elif ptype == "life" and player["hp"] < 10: player["hp"] += 1

# ─── Collision helpers ────────────────────────────────────────────────────────
def aabb(ax,ay,aw,ah, bx,by,bw,bh):
    return abs(ax-bx)<(aw+bw)/2 and abs(ay-by)<(ah+bh)/2

def rect_circle(rx,ry,rw,rh, cx,cy,cr):
    nx = max(rx-rw/2, min(cx, rx+rw/2))
    ny = max(ry-rh/2, min(cy, ry+rh/2))
    return (nx-cx)**2+(ny-cy)**2 < cr**2

# ─── Player hit ───────────────────────────────────────────────────────────────
def player_hit():
    global combo, game_state
    if player["iframes"] > 0:
        return
    if player["shield"] > 0:
        player["shield"] = 0
        player["iframes"] = 90
        _sfx('player_hit')
        spawn_explosion(player["x"], player["y"], C_CYAN, 15, 3)
        return
    _sfx('player_hit')
    player["hp"] -= 1
    player["iframes"] = 120
    combo = 0
    spawn_explosion(player["x"], player["y"], (0, 180, 255), 30, 5)
    if player["hp"] <= 0:
        _sfx('big_explosion')
        spawn_explosion(player["x"], player["y"], C_YELLOW, 60, 8)
        player["x"] = -9999  # hide ship

# ─── HUD ─────────────────────────────────────────────────────────────────────
def draw_hud():
    screen.draw.text(f"SCORE {score:08d}", topleft=(10,8), color=C_CYAN, fontsize=17)
    screen.draw.text(f"HI    {hi_score:08d}", topright=(WIDTH-10,8), color=C_CYAN, fontsize=17)
    screen.draw.text(f"WAVE {wave}", center=(WIDTH//2,17), color=C_YELLOW, fontsize=16)

    # Lives — one cone per HP
    surf = screen.surface
    for i in range(player["hp"]):
        lx = 14 + i*16
        pygame.draw.polygon(surf, C_CYAN, [
            (lx,   HEIGHT-40),
            (lx+6, HEIGHT-28),
            (lx-6, HEIGHT-28),
        ])

    # Combo
    if combo > 1:
        alpha = min(combo_timer/60.0, 1.0)*255
        fs = min(14+combo*2, 30)
        screen.draw.text(f"x{combo} COMBO!", topright=(WIDTH-10, HEIGHT-40),
                         color=C_YELLOW, fontsize=fs)

    # Active power-ups
    actives = []
    if player["shield"] > 0: actives.append((f"SHIELD {math.ceil(player['shield']/60)}s", C_CYAN))
    if player["rapid"]  > 0: actives.append((f"RAPID  {math.ceil(player['rapid']/60)}s",  C_YELLOW))
    if player["spread"] > 0: actives.append((f"SPREAD {math.ceil(player['spread']/60)}s", C_GREEN))
    if player["laser"]  > 0: actives.append((f"LASER  {math.ceil(player['laser']/60)}s",  C_ORANGE))
    for i,(label,c) in enumerate(actives):
        screen.draw.text(label, topleft=(10, HEIGHT-60-i*16), color=c, fontsize=11)

# ─── Score popups ─────────────────────────────────────────────────────────────
def draw_score_popups():
    for p in score_popups:
        fs = int(11 + (1-p["life"])*4)
        screen.draw.text(f"+{p['pts']}", center=(int(p['x']), int(p['y'])),
                         color=C_YELLOW, fontsize=fs)

# ─── Main update ─────────────────────────────────────────────────────────────
def update():
    global game_state, score, hi_score, combo, combo_timer, t, boss, wave

    t += 1

    # Scroll stars always
    for s in stars:
        s["y"] += s["sp"]
        if s["y"] > HEIGHT: s["y"] = 0

    if game_state != "playing":
        return

    # ── Player ──────────────────────────────────────────────────────────────
    move_player()

    for key in ("shield","rapid","spread","laser"):
        if player[key] > 0: player[key] -= 1

    if combo_timer > 0:
        combo_timer -= 1
        if combo_timer == 0: combo = 0

    if keyboard.space or keyboard.z:
        shoot()

    # ── Player bullets ──────────────────────────────────────────────────────
    dead_bullets = []
    for b in bullets:
        b["x"] += b["dx"]; b["y"] += b["dy"]
        if b["y"] < -60 or b["y"] > HEIGHT+60 or b["x"] < -60 or b["x"] > WIDTH+60:
            dead_bullets.append(b)
    for b in dead_bullets: bullets.remove(b)

    # ── Bullet neutralization: player bullets cancel enemy bullets ──────────
    neutralized_eb = set()
    neutralized_pb = set()
    for pi, pb in enumerate(bullets):
        for ei, eb in enumerate(enemy_bullets):
            if ei in neutralized_eb: continue
            dist = math.hypot(pb["x"]-eb["x"], pb["y"]-eb["y"])
            if dist < eb["r"] + max(pb["w"], pb["h"])/2:
                neutralized_eb.add(ei)
                spawn_spark(pb["x"], pb["y"])
                if pb["kind"] != "laser":   # laser punches through
                    neutralized_pb.add(pi)
                    break
    bullets[:]       = [b for i,b in enumerate(bullets)       if i not in neutralized_pb]
    enemy_bullets[:] = [b for i,b in enumerate(enemy_bullets) if i not in neutralized_eb]

    # ── Enemy bullets ───────────────────────────────────────────────────────
    dead_eb = []
    for b in enemy_bullets:
        b["x"] += b["dx"]; b["y"] += b["dy"]
        if b["x"]<0 or b["x"]>WIDTH or b["y"]<0 or b["y"]>HEIGHT+40:
            dead_eb.append(b); continue
        if player["hp"]>0 and rect_circle(player["x"],player["y"],player["w"],player["h"],
                                           b["x"],b["y"],b["r"]):
            player_hit()
            spawn_hit(b["x"],b["y"])
            dead_eb.append(b)
    for b in dead_eb:
        if b in enemy_bullets: enemy_bullets.remove(b)

    # ── Enemies ─────────────────────────────────────────────────────────────
    for e in enemies:
        e["y"] += e["speed"]
        e["x"] += math.sin(e["phase"] + e["y"]*0.02)*1.5 + e["dx"]*0.3
        e["x"] = max(e["w"]/2+5, min(WIDTH-e["w"]/2-5, e["x"]))
        if e["y"] > HEIGHT+50: e["alive"] = False; continue
        if random.random() < e["shoot_rate"] and e["y"] > 0:
            ang = math.atan2(player["y"]-e["y"], player["x"]-e["x"])
            sp = e["bspeed"]
            enemy_bullets.append({"x":e["x"],"y":e["y"]+8,"dx":math.cos(ang)*sp,"dy":math.sin(ang)*sp,"r":4,"color":e["color"]})
        if player["hp"]>0 and aabb(player["x"],player["y"],player["w"],player["h"],
                                   e["x"],e["y"],e["w"],e["h"]):
            player_hit(); e["hp"]-=2
            if e["hp"]<=0: e["alive"]=False

    # Bullet vs enemy
    dead_b2 = []
    for b in bullets:
        hit = False
        for e in enemies:
            if not e["alive"]: continue
            if aabb(b["x"],b["y"],b["w"],b["h"], e["x"],e["y"],e["w"],e["h"]):
                e["hp"] -= 1; e["iframes"] = 5
                spawn_hit(b["x"],b["y"])
                hit = True
                if e["hp"] <= 0:
                    e["alive"] = False
                    combo += 1; combo_timer = 120
                    pts = e["pts"] * max(1, combo)
                    score += pts
                    _sfx('explosion')
                    if combo % 5 == 0: _sfx('combo')
                    spawn_explosion(e["x"],e["y"],e["color"],22,5)
                    spawn_powerup(e["x"],e["y"])
                    score_popups.append({"x":e["x"],"y":e["y"],"pts":pts,"life":1.0})
                break
        # bullet vs boss
        if not hit and boss and boss["alive"]:
            if aabb(b["x"],b["y"],b["w"],b["h"], boss["x"],boss["y"],boss["w"],boss["h"]):
                boss["hp"] -= 3 if b["kind"]=="laser" else 1
                spawn_hit(b["x"],b["y"]); hit=True
                if boss["hp"] <= 0:
                    boss["alive"] = False
                    score += 2000 * wave
                    _sfx('big_explosion')
                    spawn_explosion(boss["x"],boss["y"],boss["color"],80,12)
                    spawn_explosion(boss["x"],boss["y"],C_WHITE,40,8)
                    boss = None
                    update._wave_scheduled = True
                    clock.schedule(_next_wave, 2.0)
        if hit: dead_b2.append(b)
    for b in dead_b2:
        if b in bullets: bullets.remove(b)

    enemies[:] = [e for e in enemies if e["alive"]]

    # Wave clear
    if enemies and not enemies and not boss:
        clock.schedule(spawn_wave, 1.5)
    if len(enemies) == 0 and not boss:
        # schedule next wave only once
        pass  # handled by flag below

    # Boss
    if boss and boss["alive"]:
        boss["move_t"] += 0.01
        boss["phase"]  += 0.004
        boss["x"] = WIDTH/2 + math.sin(boss["move_t"])*160
        if boss["y"] < 130: boss["y"] += 1.5
        boss_shoot()

    # Powerups
    dead_pu = []
    for p in powerups:
        p["y"] += p["dy"]; p["angle"] += 0.05
        if p["y"] > HEIGHT+20: dead_pu.append(p); continue
        if aabb(player["x"],player["y"],player["w"],player["h"],
                p["x"],p["y"], 24, 24):
            apply_powerup(p["type"])
            spawn_explosion(p["x"],p["y"],PU_COLORS[p["type"]],15,3)
            dead_pu.append(p)
    for p in dead_pu:
        if p in powerups: powerups.remove(p)

    # Particles
    particles[:] = [p for p in particles if p["life"] > 0]
    for p in particles:
        p["x"] += p["dx"]; p["y"] += p["dy"]
        p["dy"] += 0.04; p["dx"] *= 0.97
        p["life"] -= p["decay"]

    # Score popups
    score_popups[:] = [p for p in score_popups if p["life"] > 0]
    for p in score_popups:
        p["y"] -= 0.8; p["life"] -= 0.02

    # Player dead?
    if player["hp"] <= 0 and player["iframes"] <= 0:
        if score > hi_score: hi_score = score
        game_state = "gameover"

    # Wave clear check (debounced with a flag on the state)
    if len(enemies) == 0 and not boss and game_state == "playing":
        if not getattr(update, "_wave_scheduled", False):
            update._wave_scheduled = True
            clock.schedule(_next_wave, 1.8)

def _next_wave():
    update._wave_scheduled = False
    if game_state == "playing":
        spawn_wave()

# ─── Draw ─────────────────────────────────────────────────────────────────────
def draw():
    surf = screen.surface
    surf.fill(C_BG)

    # Nebula blobs
    nb = pygame.Surface((WIDTH,HEIGHT), pygame.SRCALPHA)
    cx1 = int(WIDTH*0.3 + math.sin(t*0.003)*50)
    pygame.draw.circle(nb, (50,0,80,22), (cx1,int(HEIGHT*0.4)), 200)
    pygame.draw.circle(nb, (0,25,70,18), (int(WIDTH*0.7),int(HEIGHT*0.6+math.cos(t*0.003)*40)), 170)
    surf.blit(nb,(0,0))

    # Stars
    for s in stars:
        v = int(s["s"]*120)
        pygame.draw.rect(surf, (v,v,v), pygame.Rect(int(s["x"]),int(s["y"]),max(1,int(s["s"])),max(1,int(s["s"]))))

    if game_state in ("playing","paused"):
        draw_particles()
        for e in enemies: draw_enemy(e)
        draw_boss()
        draw_powerups()
        draw_bullets()

        # Enemy bullets
        for b in enemy_bullets:
            pygame.draw.circle(surf, b["color"], (int(b["x"]),int(b["y"])), int(b["r"]))
            inner = max(1, int(b["r"])//2)
            pygame.draw.circle(surf, C_WHITE, (int(b["x"]),int(b["y"])), inner)

        if player["hp"] > 0: draw_ship(player)
        draw_score_popups()
        draw_hud()

        if game_state == "paused":
            overlay = pygame.Surface((WIDTH,HEIGHT), pygame.SRCALPHA)
            overlay.fill((0,0,0,140))
            surf.blit(overlay,(0,0))
            screen.draw.text("PAUSED", center=(WIDTH//2, HEIGHT//2-20),
                             color=C_CYAN, fontsize=48)
            screen.draw.text("Press P to resume", center=(WIDTH//2, HEIGHT//2+30),
                             color=C_GREY, fontsize=16)

    elif game_state == "title":
        draw_title()
    elif game_state == "gameover":
        draw_gameover()

def draw_title():
    surf = screen.surface
    blink = (t//30) % 2 == 0
    screen.draw.text("NOVA",  center=(WIDTH//2, HEIGHT//2-110), color=C_CYAN,   fontsize=70)
    screen.draw.text("BLAST", center=(WIDTH//2, HEIGHT//2- 45), color=C_YELLOW, fontsize=70)
    screen.draw.text("ARROWS / WASD  ─  Move",  center=(WIDTH//2, HEIGHT//2+22), color=C_GREY, fontsize=14)
    screen.draw.text("SPACE / Z  ─  Shoot",     center=(WIDTH//2, HEIGHT//2+42), color=C_GREY, fontsize=14)
    screen.draw.text("P  ─  Pause",             center=(WIDTH//2, HEIGHT//2+62), color=C_GREY, fontsize=14)
    screen.draw.text("Power-ups:  S=Shield  R=Rapid  W=Spread  L=Laser  ♥=Life",
                     center=(WIDTH//2, HEIGHT//2+90), color=(80,100,120), fontsize=11)
    if blink:
        screen.draw.text("PRESS  SPACE  TO  START", center=(WIDTH//2, HEIGHT//2+135),
                         color=C_CYAN, fontsize=18)
    if hi_score > 0:
        screen.draw.text(f"HI-SCORE  {hi_score:08d}", center=(WIDTH//2, HEIGHT//2+168),
                         color=C_YELLOW, fontsize=14)
    # small demo ship
    surf2 = screen.surface
    px = WIDTH//2; py = HEIGHT//2-160
    pygame.draw.polygon(surf2, (0,60,130), [(px,py-12),(px+9,py+5),(px-9,py+5)])
    pygame.draw.polygon(surf2, C_CYAN,     [(px,py-12),(px+9,py+5),(px-9,py+5)], 1)

def draw_gameover():
    overlay = pygame.Surface((WIDTH,HEIGHT), pygame.SRCALPHA)
    overlay.fill((0,0,0,160))
    screen.surface.blit(overlay,(0,0))
    screen.draw.text("GAME OVER", center=(WIDTH//2, HEIGHT//2-70), color=C_RED,    fontsize=52)
    screen.draw.text(f"SCORE  {score:08d}",    center=(WIDTH//2, HEIGHT//2-10), color=C_YELLOW, fontsize=24)
    screen.draw.text(f"HI     {hi_score:08d}", center=(WIDTH//2, HEIGHT//2+22), color=C_CYAN,   fontsize=18)
    screen.draw.text(f"WAVE   {wave}",         center=(WIDTH//2, HEIGHT//2+50), color=C_GREY,   fontsize=16)
    blink = (t//30) % 2 == 0
    if blink:
        screen.draw.text("PRESS  SPACE  TO  PLAY  AGAIN", center=(WIDTH//2, HEIGHT//2+95),
                         color=C_WHITE, fontsize=16)

# ─── Input events ─────────────────────────────────────────────────────────────
def on_key_down(key):
    global game_state, score, wave, combo, combo_timer, boss

    if key == keys.P:
        if game_state == "playing":  game_state = "paused"
        elif game_state == "paused": game_state = "playing"

    if key == keys.SPACE and game_state in ("title","gameover"):
        start_game()

def start_game():
    global game_state, score, wave, combo, combo_timer, boss, _music_playing
    global bullets, enemy_bullets, enemies, particles, powerups, score_popups
    score=0; wave=0; combo=0; combo_timer=0; boss=None
    bullets=[]; enemy_bullets=[]; enemies=[]; particles=[]; powerups=[]; score_popups=[]
    update._wave_scheduled = False
    init_player()
    init_stars()
    game_state = "playing"
    try:
        music.play('bg')
        music.set_volume(0.45)
        _music_playing = True
    except Exception:
        pass
    spawn_wave()

# ─── Boot ─────────────────────────────────────────────────────────────────────
init_stars()
pgzrun.go()
