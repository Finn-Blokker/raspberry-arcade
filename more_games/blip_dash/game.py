"""
BLIP DASH - a one-button hopper for the ICT-Academie Arcade.

Blip is a tiny neon drone. Tap button 2 to give it a hop and steer it
through the gaps in the laser gates. Touch a beam or the floor and it pops.
Green SHIFT gates are special: push the stick up or down to slide their gap
out of the way (all SHIFT gates on screen move together).
Everything (drone, gates, sounds) is made in code: no picture files needed.
"""
import array
import math
import random

import pygame

# --- shown in the arcade's list ---
TITLE = "BLIP DASH"
AUTHOR = "ICT ACADEMIE"
DESCRIPTION = "HOP WITH B2, SLIDE GREEN GATES WITH THE STICK"
SCORE_NAME = "GATES"

W, H = 540, 960
FLOOR = H - 90           # top of the floor strip
BLIP_X = 150             # Blip stays at this x, the world moves
BLIP_R = 17              # Blip's hit circle
GRAVITY = 1850.0
HOP = -600.0
GATE_W = 76
GATE_GAP_X = 310         # distance between gates
SHIFT_SPEED = 300.0      # how fast the stick slides a SHIFT gate (px/s)

BG = (8, 6, 26)
CYAN = (60, 240, 255)
PINK = (255, 60, 170)
YELLOW = (255, 225, 80)
PURPLE = (150, 80, 255)
GREEN = (80, 255, 140)
WHITE = (240, 240, 255)


# ---------------------------------------------------------------- sounds
def _make_sound(freq_from, freq_to, length, volume=0.35, noise=False):
    """Build a short beep (or crunch) in memory. Returns None without audio."""
    init = pygame.mixer.get_init()
    if not init:
        return None
    rate, size, channels = init
    if abs(size) != 16:
        return None
    n = int(rate * length)
    data = array.array("h")
    phase = 0.0
    rnd = random.Random(7)
    for i in range(n):
        t = i / n
        env = (1.0 - t) ** 2 * min(1.0, i / 80.0)
        if noise:
            v = rnd.uniform(-1, 1)
        else:
            freq = freq_from + (freq_to - freq_from) * t
            phase += freq / rate
            v = 1.0 if (phase % 1.0) < 0.5 else -1.0      # square wave: arcade beep
        s = int(v * env * volume * 32767)
        for _ in range(channels):
            data.append(s)
    try:
        return pygame.mixer.Sound(buffer=data.tobytes())
    except Exception:
        return None


SOUNDS = {}


def _sounds():
    if not SOUNDS:
        SOUNDS["hop"] = _make_sound(380, 760, 0.09, 0.22)
        SOUNDS["gate"] = _make_sound(880, 1320, 0.14, 0.25)
        SOUNDS["pop"] = _make_sound(0, 0, 0.45, 0.35, noise=True)
    return SOUNDS


def _play(name):
    snd = _sounds().get(name)
    if snd is not None:
        snd.play()


# ---------------------------------------------------------------- game
class Game:
    def __init__(self):
        self.score = 0
        self.game_over = False
        self.state = "ready"          # ready -> fly -> crash
        self.y = H * 0.42
        self.vy = 0.0
        self.t = 0.0
        self.crash_timer = 0.0
        self.scroll = 0.0             # how far the world has moved
        self.gates = []               # [x, gap_center, gap_size, passed, shift]
        self.next_gate = W + 120
        self.trail = []               # [x, y, life]
        self.sparks = []              # [x, y, vx, vy, life, colour]
        self.flash = 0.0
        self.rnd = random.Random()
        self.stars = [(self.rnd.uniform(0, W), self.rnd.uniform(0, FLOOR),
                       self.rnd.choice((0.15, 0.3, 0.55))) for _ in range(70)]
        self.big = pygame.font.Font(None, 120)
        self.mid = pygame.font.Font(None, 54)
        self.small = pygame.font.Font(None, 36)
        _sounds()

    # ---- helpers
    def speed(self):
        return min(330.0, 210.0 + self.score * 4.0)

    def gap_size(self):
        return max(185.0, 255.0 - self.score * 2.5)

    def add_gate(self):
        gap = self.gap_size()
        top = 110 + gap / 2
        bottom = FLOOR - 70 - gap / 2
        # keep the next gap within reach of the last one
        if self.gates:
            last = self.gates[-1][1]
            top, bottom = max(top, last - 260), min(bottom, last + 260)
        lo, hi = 110 + gap / 2, FLOOR - 70 - gap / 2
        # from gate 3 on, some gates are SHIFT gates: their gap starts somewhere
        # awkward and the player slides it into place with the stick
        shift = self.score >= 2 and self.rnd.random() < 0.35
        if shift:
            cy = self.rnd.choice((lo, hi))
        else:
            cy = self.rnd.uniform(top, bottom)
        self.gates.append([float(self.next_gate), cy, gap, False, shift])
        self.next_gate += GATE_GAP_X

    def hits(self):
        if self.y + BLIP_R >= FLOOR:
            return True
        for x, cy, gap, _, _ in self.gates:
            for rect in (pygame.Rect(x, -50, GATE_W, cy - gap / 2 + 50),
                         pygame.Rect(x, cy + gap / 2, GATE_W, FLOOR - (cy + gap / 2))):
                nx = max(rect.left, min(BLIP_X, rect.right))
                ny = max(rect.top, min(self.y, rect.bottom))
                if (BLIP_X - nx) ** 2 + (self.y - ny) ** 2 < (BLIP_R - 2) ** 2:
                    return True
        return False

    def crash(self):
        self.state = "crash"
        self.crash_timer = 1.3
        self.flash = 1.0
        _play("pop")
        for _ in range(40):
            a = self.rnd.uniform(0, math.tau)
            s = self.rnd.uniform(80, 420)
            self.sparks.append([BLIP_X, self.y, math.cos(a) * s, math.sin(a) * s,
                                self.rnd.uniform(0.5, 1.1),
                                self.rnd.choice((CYAN, PINK, YELLOW, WHITE))])

    # ---- arcade calls these
    def update(self, dt, pressed, held):
        self.t += dt
        hop = "button2" in pressed
        self.flash = max(0.0, self.flash - dt * 3)

        if self.state == "ready":
            self.y = H * 0.42 + math.sin(self.t * 4) * 12
            self.scroll += 90 * dt
            if hop:
                self.state = "fly"
                self.vy = HOP
                _play("hop")

        elif self.state == "fly":
            if hop:
                self.vy = HOP
                _play("hop")
                for _ in range(5):
                    self.sparks.append([BLIP_X - 10, self.y + 12,
                                        self.rnd.uniform(-120, -30), self.rnd.uniform(60, 200),
                                        0.35, CYAN])
            self.vy = min(900.0, self.vy + GRAVITY * dt)
            self.y += self.vy * dt
            if self.y < BLIP_R:                      # the ceiling just bonks you back
                self.y, self.vy = BLIP_R, max(0.0, self.vy)

            move = self.speed() * dt
            self.scroll += move
            self.next_gate -= move
            slide = (("down" in held) - ("up" in held)) * SHIFT_SPEED * dt
            for g in self.gates:
                g[0] -= move
                if g[4] and slide:
                    lo, hi = 110 + g[2] / 2, FLOOR - 70 - g[2] / 2
                    g[1] = max(lo, min(hi, g[1] + slide))
                if not g[3] and g[0] + GATE_W < BLIP_X - BLIP_R:
                    g[3] = True
                    self.score += 1
                    _play("gate")
                    for _ in range(12):
                        a = self.rnd.uniform(0, math.tau)
                        self.sparks.append([g[0] + GATE_W / 2, g[1], math.cos(a) * 160,
                                            math.sin(a) * 160, 0.5, YELLOW])
            self.gates = [g for g in self.gates if g[0] > -GATE_W - 10]
            while self.next_gate < W + 120:
                self.add_gate()

            self.trail.append([BLIP_X, self.y, 0.4])
            if self.hits():
                self.crash()

        elif self.state == "crash":
            self.crash_timer -= dt
            if self.crash_timer <= 0:
                self.game_over = True

        for p in self.trail:
            p[0] -= self.speed() * dt if self.state == "fly" else 0
            p[2] -= dt
        self.trail = [p for p in self.trail if p[2] > 0]
        for s in self.sparks:
            s[0] += s[2] * dt
            s[1] += s[3] * dt
            s[3] += 500 * dt
            s[4] -= dt
        self.sparks = [s for s in self.sparks if s[4] > 0]

    def draw(self, screen):
        screen.fill(BG)
        self.draw_sky(screen)
        for g in self.gates:
            self.draw_gate(screen, g)
        self.draw_floor(screen)

        for x, y, life in self.trail:
            r = int(3 + life * 14)
            glow = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
            pygame.draw.circle(glow, (60, 240, 255, int(life * 160)), (r, r), r)
            screen.blit(glow, (x - r, y - r))
        if self.state != "crash":
            self.draw_blip(screen)
        for x, y, _, _, life, col in self.sparks:
            pygame.draw.circle(screen, col, (int(x), int(y)), max(1, int(life * 6)))

        if self.flash > 0:
            veil = pygame.Surface((W, H), pygame.SRCALPHA)
            veil.fill((255, 255, 255, int(self.flash * 120)))
            screen.blit(veil, (0, 0))

        self.text(screen, self.big, str(self.score), WHITE, W // 2, 90, glow=PINK)
        if self.state == "ready":
            self.text(screen, self.mid, "BLIP DASH", CYAN, W // 2, 250, glow=PURPLE)
            if int(self.t * 2) % 2 == 0:
                self.text(screen, self.small, "PRESS BUTTON 2 TO HOP", YELLOW, W // 2, 610)
            self.text(screen, self.small, "FLY THROUGH THE GAPS", WHITE, W // 2, 660)
            self.text(screen, self.small, "GREEN GATES: STICK UP/DOWN", GREEN, W // 2, 710)
            self.text(screen, self.small, "SLIDES THEIR GAP", GREEN, W // 2, 745)

    # ---- drawing pieces
    def text(self, screen, font, msg, col, cx, cy, glow=None):
        if glow:
            g = font.render(msg, True, glow)
            for dx, dy in ((-3, 0), (3, 0), (0, -3), (0, 3)):
                screen.blit(g, g.get_rect(center=(cx + dx, cy + dy)))
        img = font.render(msg, True, col)
        screen.blit(img, img.get_rect(center=(cx, cy)))

    def draw_sky(self, screen):
        for x, y, depth in self.stars:
            sx = (x - self.scroll * depth) % W
            c = int(90 + depth * 300)
            pygame.draw.circle(screen, (c // 2, c // 2, min(255, c)), (int(sx), int(y)),
                               1 if depth < 0.5 else 2)
        # far-away city glow
        for i in range(12):
            bx = (i * 61 - self.scroll * 0.1) % (W + 80) - 40
            bh = 60 + (i * 37) % 110
            pygame.draw.rect(screen, (26, 14, 58), (bx, FLOOR - bh, 52, bh))
            pygame.draw.line(screen, (70, 30, 130), (bx, FLOOR - bh), (bx + 51, FLOOR - bh), 2)

    def draw_floor(self, screen):
        pygame.draw.rect(screen, (20, 6, 40), (0, FLOOR, W, H - FLOOR))
        pygame.draw.line(screen, PINK, (0, FLOOR), (W, FLOOR), 4)
        for i in range(1, 5):                             # horizon lines
            y = FLOOR + i * i * 5
            pygame.draw.line(screen, (120, 30, 110), (0, y), (W, y), 1)
        off = self.scroll % 60
        for i in range(-6, 16):                           # receding grid lines
            x0 = i * 60 - off
            x1 = W / 2 + (x0 - W / 2) * 2.4
            pygame.draw.line(screen, (120, 30, 110), (x0, FLOOR), (x1, H), 1)

    def draw_gate(self, screen, g):
        x, cy, gap, passed, shift = g
        col = PURPLE if passed else (GREEN if shift else PINK)
        top_end = cy - gap / 2
        bot_start = cy + gap / 2
        for y0, y1 in ((0, top_end), (bot_start, FLOOR)):
            if y1 - y0 <= 0:
                continue
            body = pygame.Rect(int(x), int(y0), GATE_W, int(y1 - y0))
            pygame.draw.rect(screen, (30, 10, 50), body)
            # moving energy bars inside the column
            step = 26
            off = int(self.t * 120) % step
            y = y0 - step + off
            while y < y1:
                if y > y0:
                    pygame.draw.line(screen, (90, 25, 110), (x + 8, y), (x + GATE_W - 8, y), 3)
                y += step
            pygame.draw.rect(screen, col, body, 3)
        # emitters on both sides of the gap
        for ey in (top_end, bot_start):
            pygame.draw.rect(screen, WHITE, (x - 6, ey - 7, GATE_W + 12, 14), border_radius=7)
            pygame.draw.rect(screen, col, (x - 6, ey - 7, GATE_W + 12, 14), 3, border_radius=7)
        if shift and not passed:                          # up/down arrows: "move me!"
            mx = x + GATE_W / 2
            bob = math.sin(self.t * 6) * 3
            for ey, d in ((top_end - 30, -1), (bot_start + 30, 1)):
                ey += d * bob
                pygame.draw.polygon(screen, GREEN, [(mx - 12, ey - d * 6), (mx + 12, ey - d * 6),
                                                    (mx, ey + d * 10)])
        # faint dotted field across the gap
        y = top_end + 14
        while y < bot_start - 10:
            pygame.draw.circle(screen, (70, 40, 110), (int(x + GATE_W / 2), int(y)), 2)
            y += 18

    def draw_blip(self, screen):
        x, y = BLIP_X, int(self.y)
        tilt = max(-0.5, min(0.9, self.vy / 900.0)) if self.state == "fly" else 0.0
        # glow
        glow = pygame.Surface((80, 80), pygame.SRCALPHA)
        pygame.draw.circle(glow, (60, 240, 255, 50), (40, 40), 38)
        pygame.draw.circle(glow, (60, 240, 255, 70), (40, 40), 28)
        screen.blit(glow, (x - 40, y - 40))
        # little side wings that flap
        wing = math.sin(self.t * 30) * 6 if self.vy < 0 or self.state == "ready" else 2
        for side in (-1, 1):
            pts = [(x + side * 12, y - 2), (x + side * 30, y - 10 - wing), (x + side * 26, y + 6)]
            pygame.draw.polygon(screen, PURPLE, pts)
            pygame.draw.polygon(screen, CYAN, pts, 2)
        # round body
        pygame.draw.circle(screen, (20, 60, 90), (x, y), BLIP_R)
        pygame.draw.circle(screen, CYAN, (x, y), BLIP_R, 3)
        # one big eye that looks where Blip is going
        ex = x + 5
        ey = y + int(tilt * 7) - 1
        pygame.draw.circle(screen, WHITE, (ex, ey), 8)
        pygame.draw.circle(screen, (10, 10, 30), (ex + 3, ey + int(tilt * 2)), 4)
        # antenna with a blinking light
        tip = (x - 4, y - BLIP_R - 12)
        pygame.draw.line(screen, CYAN, (x - 2, y - BLIP_R + 2), tip, 2)
        blink = YELLOW if int(self.t * 4) % 2 == 0 else PINK
        pygame.draw.circle(screen, blink, tip, 4)
