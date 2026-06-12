"""
SIDEWINDER DODGE - Haptic paddle controlled (AS5600 encoder)
The paddle acts like a directional switch: tilt left of center to move
left (same as holding LEFT arrow), tilt right of center to move right
(same as holding RIGHT arrow). Centered = no movement.

Run with:  pgzrun sidewinder_dodge.py
STM32 streams:  P:XXXX  (AS5600 angle, range ~1700-3700)
"""

import math
import random
import threading
import serial

import pgzrun
import pygame

WIDTH  = 480
HEIGHT = 800
TITLE  = "SIDEWINDER DODGE"

# ── Serial port ──────────────────────────────────────────────────────────────
PORT = '/dev/cu.usbmodem2102'
BAUD = 115200

# ── Encoder calibration ──────────────────────────────────────────────────────
# Center = resting position of the paddle. Moving past CENTER+DEADZONE
# triggers "right", past CENTER-DEADZONE triggers "left".
ENC_CENTER   = 2700     # midpoint of measured 1700-3700 range
ENC_DEADZONE = 200      # how far from center before it counts as a tilt

# ── Paddle state ─────────────────────────────────────────────────────────────
paddle_raw  = ENC_CENTER
serial_lock = threading.Lock()
serial_port = None   # set once opened, used to send haptic "shock" command

# Plausible sensor range — anything outside this is an I2C glitch, reject it
RAW_LO = 1700 - 100
RAW_HI = 3700 + 100

# Small rolling window for median filtering — smooths out single-sample spikes
_history = []
_HISTORY_LEN = 5

def serial_reader():
    global paddle_raw, serial_port
    try:
        ser = serial.Serial(PORT, BAUD, timeout=0.1)
        print(f"Opened {PORT}")
        with serial_lock:
            serial_port = ser
    except Exception as e:
        print(f"Serial error: {e}")
        return
    while True:
        try:
            line = ser.readline().decode(errors='replace').strip()

            # Drain backlog — keep only the most recent line
            while ser.in_waiting > 0:
                extra = ser.readline().decode(errors='replace').strip()
                if extra:
                    line = extra

            if line.startswith('P:'):
                val = int(line[2:])

                # Reject implausible I2C glitch values
                if val < RAW_LO or val > RAW_HI:
                    continue

                _history.append(val)
                if len(_history) > _HISTORY_LEN:
                    _history.pop(0)

                med = sorted(_history)[len(_history)//2]

                with serial_lock:
                    paddle_raw = med
        except Exception:
            pass

def send_shock():
    """Send 'H' to STM32 to trigger a brief haptic buzz on the paddle."""
    with serial_lock:
        sp = serial_port
    if sp is not None:
        try:
            sp.write(b'H')
        except Exception:
            pass

# Start serial thread
t_serial = threading.Thread(target=serial_reader, daemon=True)
t_serial.start()

# ── Colors ───────────────────────────────────────────────────────────────────
C_BG_TOP        = (12, 24, 42)
C_BG_BOT        = (2, 8, 16)
C_GRID          = (30, 70, 110)
C_PLAYER        = (255, 220, 120)
C_PLAYER_ACCENT = (255, 150, 50)
C_HAZARD        = (255, 80, 90)
C_HAZARD2       = (120, 220, 255)
C_TEXT          = (240, 245, 255)
C_SHIELD        = (110, 255, 210)

# ── Game state ────────────────────────────────────────────────────────────────
state           = "title"
t               = 0
survival_frames = 0
score           = 0
best_score      = 0
combo           = 0
combo_timer     = 0

player    = {}
hazards   = []
particles = []
stars     = []
pickup    = None


def reset_game():
    global survival_frames, score, combo, combo_timer
    global hazards, particles, stars, pickup
    survival_frames = 0; score = 0; combo = 0; combo_timer = 0
    hazards = []; particles = []; stars = []; pickup = None
    init_player(); init_stars()

def init_player():
    global player
    player = {"x": WIDTH/2, "y": HEIGHT-110, "r": 15,
               "speed": 6.2, "shield": 0, "hit_flash": 0}

def init_stars():
    global stars
    stars = [{"x": random.random()*WIDTH, "y": random.random()*HEIGHT,
               "sp": random.random()*1.8+0.5, "r": random.random()*1.6+0.4}
              for _ in range(140)]

def spawn_particle(x, y, color, count=8, speed=2.5, life=26):
    for _ in range(count):
        a = random.random()*math.tau; s = random.random()*speed+0.3
        particles.append({"x":x,"y":y,"dx":math.cos(a)*s,"dy":math.sin(a)*s,
                           "life":life,"max_life":life,"color":color,
                           "r":random.random()*2.2+1.0})

def spawn_hazard():
    elapsed = survival_frames/60.0
    speed_scale = min(3.8, 1.0+elapsed*0.05)
    kind_roll = random.random()
    if kind_roll < 0.56:   kind = "orb"
    elif kind_roll < 0.86: kind = "zig"
    else:                  kind = "bar"
    if kind == "orb":
        r = random.randint(10,20)
        hazards.append({"kind":kind,"x":random.randint(r+8,WIDTH-r-8),"y":-30,"r":r,
                         "vy":random.uniform(2.9,4.0)*speed_scale,"twist":random.uniform(-0.03,0.03)})
    elif kind == "zig":
        r = random.randint(9,16)
        hazards.append({"kind":kind,"x":random.randint(40,WIDTH-40),
                         "base_x":random.randint(40,WIDTH-40),"y":-30,"r":r,
                         "vy":random.uniform(2.6,3.6)*speed_scale,
                         "phase":random.random()*math.tau,"amp":random.randint(40,95),
                         "freq":random.uniform(0.03,0.055)})
    else:
        w = random.randint(85,145)
        hazards.append({"kind":kind,"x":random.randint(15,WIDTH-w-15),"y":-40,
                         "w":w,"h":random.randint(15,24),"vy":random.uniform(3.0,4.0)*speed_scale})

def spawn_shield_pickup():
    global pickup
    pickup = {"x":random.randint(30,WIDTH-30),"y":-20,"r":11,
               "vy":random.uniform(2.3,2.9),"phase":0}

def start_run():
    global state
    reset_game(); state = "playing"

def update_stars():
    for s in stars:
        s["y"] += s["sp"]
        if s["y"] > HEIGHT+2: s["y"] = -2; s["x"] = random.random()*WIDTH

def move_player():
    with serial_lock:
        raw = paddle_raw

    move_left  = keyboard.left or keyboard.a
    move_right = keyboard.right or keyboard.d

    # Paddle acts as a directional switch, same as holding an arrow key
    if raw < ENC_CENTER - ENC_DEADZONE:
        move_left = True
    elif raw > ENC_CENTER + ENC_DEADZONE:
        move_right = True

    if move_left:
        player["x"] -= player["speed"]
    if move_right:
        player["x"] += player["speed"]

    player["x"] = max(player["r"]+5, min(WIDTH-player["r"]-5, player["x"]))

def near_miss_bonus(h):
    global score, combo, combo_timer
    if h.get("counted"): return
    px, py = player["x"], player["y"]
    if h["y"] < py-5: return
    gap = abs(h["x"]-px)
    if h["kind"] == "bar": gap = abs((h["x"]+h["w"]/2)-px)
    if gap < 34:
        h["counted"] = True; combo = min(12,combo+1); combo_timer = 100
        score += 40+combo*7
        spawn_particle(px, py+6, (255,240,150), count=9, speed=2.8, life=20)

def collide_circle(cx,cy,cr,px,py,pr):
    return (cx-px)**2+(cy-py)**2 <= (cr+pr)**2

def collide_rect(rx,ry,rw,rh,px,py,pr):
    cx = max(rx,min(px,rx+rw)); cy = max(ry,min(py,ry+rh))
    return (px-cx)**2+(py-cy)**2 <= pr**2

def handle_hit(hx,hy):
    global state, best_score, combo
    spawn_particle(hx,hy,(255,120,120),count=20,speed=4.1,life=34)
    player["hit_flash"] = 12
    if player["shield"] > 0: player["shield"] -= 1; combo = 0; return
    state = "gameover"
    if score > best_score: best_score = score
    send_shock()

def update_hazards():
    px,py,pr = player["x"],player["y"],player["r"]
    i = len(hazards)-1
    while i >= 0:
        h = hazards[i]; h["y"] += h["vy"]
        if h["kind"] == "orb":
            h["x"] += math.sin(t*0.03+h["y"]*h["twist"])*0.9
            if collide_circle(h["x"],h["y"],h["r"],px,py,pr): handle_hit(h["x"],h["y"])
        elif h["kind"] == "zig":
            h["phase"] += h["freq"]
            h["x"] = h["base_x"]+math.sin(h["phase"])*h["amp"]
            h["x"] = max(h["r"]+4,min(WIDTH-h["r"]-4,h["x"]))
            if collide_circle(h["x"],h["y"],h["r"],px,py,pr): handle_hit(h["x"],h["y"])
        else:
            if collide_rect(h["x"],h["y"],h["w"],h["h"],px,py,pr):
                handle_hit(h["x"]+h["w"]/2,h["y"]+h["h"]/2)
        near_miss_bonus(h)
        if h["y"] > HEIGHT+60: hazards.pop(i)
        i -= 1

def update_pickup():
    global pickup, score
    if not pickup: return
    pickup["y"] += pickup["vy"]; pickup["phase"] += 0.12
    pickup["x"] += math.sin(pickup["phase"])*1.2
    if collide_circle(pickup["x"],pickup["y"],pickup["r"],player["x"],player["y"],player["r"]):
        player["shield"] = min(2,player["shield"]+1); score += 120
        spawn_particle(pickup["x"],pickup["y"],C_SHIELD,count=16,speed=3.0,life=28)
        pickup = None; return
    if pickup["y"] > HEIGHT+30: pickup = None

def update_particles():
    i = len(particles)-1
    while i >= 0:
        p = particles[i]; p["x"]+=p["dx"]; p["y"]+=p["dy"]; p["dy"]+=0.02
        p["life"] -= 1
        if p["life"] <= 0: particles.pop(i)
        i -= 1

def update_scoring():
    global score, combo_timer, combo
    score += 1+combo
    if combo_timer > 0: combo_timer -= 1
    else: combo = max(0,combo-1)

def draw_background():
    surf = screen.surface
    for y in range(HEIGHT):
        a = y/HEIGHT
        r = int(C_BG_TOP[0]*(1-a)+C_BG_BOT[0]*a)
        g = int(C_BG_TOP[1]*(1-a)+C_BG_BOT[1]*a)
        b = int(C_BG_TOP[2]*(1-a)+C_BG_BOT[2]*a)
        pygame.draw.line(surf,(r,g,b),(0,y),(WIDTH,y))
    grid_shift = (t*3)%40
    for x in range(0,WIDTH+1,40):
        pygame.draw.line(surf,C_GRID,(x,0),(x,HEIGHT),1)
    for y in range(-40,HEIGHT+40,40):
        pygame.draw.line(surf,C_GRID,(0,y+grid_shift),(WIDTH,y+grid_shift),1)
    for s in stars:
        pygame.draw.circle(surf,(180,210,255),(int(s["x"]),int(s["y"])),int(s["r"]))

def draw_player():
    surf = screen.surface
    x,y = int(player["x"]),int(player["y"]); r = player["r"]
    pulse = 1.0+0.08*math.sin(t*0.25)
    pygame.draw.circle(surf,C_PLAYER,(x,y),int(r*pulse))
    pygame.draw.circle(surf,C_PLAYER_ACCENT,(x,y),r-5)
    pygame.draw.circle(surf,(255,255,230),(x+3,y-3),4)
    if player["shield"] > 0:
        pygame.draw.circle(surf,C_SHIELD,(x,y),r+8+int(2*math.sin(t*0.18)),2)
    if player["hit_flash"] > 0 and (player["hit_flash"]//2)%2==0:
        pygame.draw.circle(surf,(255,255,255),(x,y),r+3,2)

def draw_hazards():
    surf = screen.surface
    for h in hazards:
        if h["kind"] == "bar":
            rect = pygame.Rect(int(h["x"]),int(h["y"]),int(h["w"]),int(h["h"]))
            pygame.draw.rect(surf,C_HAZARD2,rect,border_radius=5)
            pygame.draw.rect(surf,(220,250,255),rect,2,border_radius=5)
        else:
            c = C_HAZARD if h["kind"]=="orb" else C_HAZARD2
            pygame.draw.circle(surf,c,(int(h["x"]),int(h["y"])),h["r"])
            pygame.draw.circle(surf,(255,245,245),(int(h["x"]),int(h["y"])),max(2,h["r"]//3))

def draw_pickup():
    if not pickup: return
    x,y,r = int(pickup["x"]),int(pickup["y"]),pickup["r"]
    pygame.draw.circle(screen.surface,C_SHIELD,(x,y),r)
    pygame.draw.circle(screen.surface,(230,255,245),(x,y),r-4)
    pygame.draw.circle(screen.surface,C_SHIELD,(x,y),r-7)

def draw_particles():
    surf = screen.surface
    for p in particles:
        a = p["life"]/p["max_life"]
        c = (int(p["color"][0]*a),int(p["color"][1]*a),int(p["color"][2]*a))
        pygame.draw.circle(surf,c,(int(p["x"]),int(p["y"])),int(p["r"]))

def draw_hud():
    with serial_lock:
        raw = paddle_raw
    screen.draw.text(f"SCORE {score}",     (16,14),       color=C_TEXT,          fontsize=34)
    screen.draw.text(f"BEST {best_score}", (16,50),       color=(190,220,255),   fontsize=24)
    screen.draw.text(f"COMBO x{max(1,combo)}", (WIDTH-190,16), color=(255,240,150), fontsize=26)
    screen.draw.text(f"SHIELD {player['shield']}", (WIDTH-190,46), color=C_SHIELD, fontsize=22)

    # Show encoder value and which direction it's triggering
    if raw < ENC_CENTER - ENC_DEADZONE:
        dirtxt, dirc = "LEFT", (255,150,150)
    elif raw > ENC_CENTER + ENC_DEADZONE:
        dirtxt, dirc = "RIGHT", (150,255,150)
    else:
        dirtxt, dirc = "CENTER", (150,180,150)
    screen.draw.text(f"ENC {raw}  {dirtxt}", (16,HEIGHT-28), color=dirc, fontsize=18)

def draw_title():
    screen.draw.text("SIDEWINDER",  center=(WIDTH//2,220), fontsize=72, color=(235,246,255))
    screen.draw.text("DODGE",       center=(WIDTH//2,290), fontsize=72, color=(255,210,120))
    screen.draw.text("Tilt paddle left/right to move",
                     center=(WIDTH//2,380), fontsize=28, color=(210,230,255))
    screen.draw.text("SPACE to start",
                     center=(WIDTH//2,440), fontsize=36, color=(255,245,170))
    screen.draw.text("LEFT/RIGHT or A/D also work",
                     center=(WIDTH//2,485), fontsize=22, color=(170,200,220))
    screen.draw.text(f"BEST SCORE {best_score}",
                     center=(WIDTH//2,540), fontsize=30, color=(170,255,220))

def draw_gameover():
    screen.draw.text("CRASHED",        center=(WIDTH//2,290), fontsize=78, color=(255,130,130))
    screen.draw.text(f"SCORE {score}", center=(WIDTH//2,365), fontsize=46, color=(250,250,255))
    screen.draw.text(f"BEST {best_score}", center=(WIDTH//2,410), fontsize=34, color=(180,220,255))
    screen.draw.text("SPACE to play again", center=(WIDTH//2,505), fontsize=34, color=(255,240,165))

def update():
    global t, survival_frames

    t += 1
    update_stars()

    if state != "playing": return

    survival_frames += 1
    move_player()
    if player["hit_flash"] > 0: player["hit_flash"] -= 1

    elapsed = survival_frames/60.0
    spawn_interval = max(10, int(30-elapsed*0.55))
    if t % spawn_interval == 0: spawn_hazard()
    if pickup is None and t % 420 == 0: spawn_shield_pickup()

    update_hazards()
    update_pickup()
    update_particles()
    update_scoring()

def draw():
    draw_background()
    draw_hazards()
    draw_pickup()
    draw_player()
    draw_particles()
    if state == "title":        draw_title()
    elif state == "playing":    draw_hud()
    elif state == "gameover":   draw_hud(); draw_gameover()

def on_key_down(key):
    if key == keys.SPACE and state in ("title", "gameover"):
        start_run()

reset_game()
pgzrun.go()