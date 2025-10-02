# artillery.py
import pygame
import sys
import math
import random

pygame.init()
WIDTH, HEIGHT = 1000, 600
WIN = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Artillery - Two Players")

FPS = 60
GROUND_HEIGHT = 120
FONT = pygame.font.SysFont("arial", 18)
BIG = pygame.font.SysFont("arial", 36)

# Colors
SKY = (135, 206, 235)
GROUND = (34, 139, 34)
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
RED = (220, 20, 60)
BLUE = (65,105,225)
ORANGE = (255,165,0)

# Players (x,y is the ground contact center)
PLAYER_RADIUS = 12
PLAYER_Y = HEIGHT - GROUND_HEIGHT - PLAYER_RADIUS

# Simple terrain: random heights but smooth (array of ground y)
def generate_terrain():
    points = []
    base = HEIGHT - GROUND_HEIGHT
    height_variation = 50
    step = 10
    x = 0
    noise = 0
    for i in range(0, WIDTH + step, step):
        noise += random.uniform(-1, 1)
        y = base + int(max(-height_variation, min(height_variation, noise * 6)))
        points.append((i, y))
    # interpolate per-pixel ground y
    ground = [HEIGHT - GROUND_HEIGHT] * WIDTH
    for i in range(len(points)-1):
        x0, y0 = points[i]
        x1, y1 = points[i+1]
        if x1 == x0: continue
        for x in range(x0, min(WIDTH, x1)):
            t = (x - x0) / max(1, x1 - x0)
            ground[x] = int(y0*(1-t) + y1*t)
    return ground

GROUND_Y = generate_terrain()

# Place players on terrain: left side and right side
def place_player(x_start, x_end):
    for x in range(x_start, x_end):
        y = GROUND_Y[x]
        # place so player sits above ground
        return x, y - PLAYER_RADIUS
p1_x, p1_y = place_player(30, 200)
p2_x, p2_y = place_player(WIDTH-200, WIDTH-30)

players = [
    {"x": p1_x, "y": p1_y, "color": RED, "name": "Player 1"},
    {"x": p2_x, "y": p2_y, "color": BLUE, "name": "Player 2"},
]
active = 0

# GUI input boxes for angle & power
class InputBox:
    def __init__(self, x, y, w, h, text=''):
        self.rect = pygame.Rect(x,y,w,h)
        self.color_inactive = (200,200,200)
        self.color_active = (255,255,255)
        self.color = self.color_inactive
        self.text = text
        self.txt_surface = FONT.render(text, True, BLACK)
        self.active = False

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN:
            self.active = self.rect.collidepoint(event.pos)
            self.color = self.color_active if self.active else self.color_inactive
        if event.type == pygame.KEYDOWN and self.active:
            if event.key == pygame.K_RETURN:
                self.active = False
                self.color = self.color_inactive
            elif event.key == pygame.K_BACKSPACE:
                self.text = self.text[:-1]
            else:
                if len(self.text) < 6:
                    self.text += event.unicode
            self.txt_surface = FONT.render(self.text, True, BLACK)

    def draw(self, surf):
        pygame.draw.rect(surf, self.color, self.rect)
        surf.blit(self.txt_surface, (self.rect.x+5, self.rect.y+5))
        pygame.draw.rect(surf, BLACK, self.rect, 2)

    def get_value(self, fallback=0.0):
        try:
            return float(self.text)
        except:
            return fallback

angle_box = InputBox(20, 20, 100, 30, "45")
power_box = InputBox(140, 20, 100, 30, "60")

# Projectile state
projectile = None  # dict with x,y,vx,vy,active

GRAV = 9.8 * 30  # scaled gravity
WIND = random.uniform(-20, 20)  # pixels/sec^2 equivalent (constant horizontal accel)

def fire(angle_deg, power, start_x, start_y, direction):
    # angle_deg: degrees relative to horizontal; direction: -1 for left shooter facing right/left logic handled by placement
    rad = math.radians(angle_deg)
    speed = power  # treat power as initial speed in px/s
    vx = math.cos(rad) * speed * (1 if direction == 1 else -1)
    vy = -math.sin(rad) * speed
    return {"x": start_x, "y": start_y, "vx": vx, "vy": vy, "t": 0.0, "active": True}

clock = pygame.time.Clock()
winner = None

def draw_scene():
    WIN.fill(SKY)
    # draw terrain (as polygon)
    poly = []
    poly.append((0, HEIGHT))
    for x in range(WIDTH):
        poly.append((x, GROUND_Y[x]))
    poly.append((WIDTH, HEIGHT))
    pygame.draw.polygon(WIN, GROUND, poly)

    # draw players
    for i, pl in enumerate(players):
        color = pl["color"]
        pygame.draw.circle(WIN, color, (int(pl["x"]), int(pl["y"])), PLAYER_RADIUS)
        # turret line indicating last input angle if active
        if i == active:
            ang = angle_box.get_value(45)
            rad = math.radians(ang)
            tip_x = pl["x"] + math.cos(rad) * 25 * (1)
            tip_y = pl["y"] - math.sin(rad) * 25
            pygame.draw.line(WIN, BLACK, (pl["x"], pl["y"]), (tip_x, tip_y), 3)

    # draw projectile
    if projectile and projectile["active"]:
        pygame.draw.circle(WIN, ORANGE, (int(projectile["x"]), int(projectile["y"])), 6)

    # UI boxes
    angle_box.draw(WIN)
    power_box.draw(WIN)
    WIN.blit(FONT.render("Angle (deg)", True, BLACK), (20, 52))
    WIN.blit(FONT.render("Power (px/s)", True, BLACK), (140, 52))
    WIN.blit(FONT.render(f"Wind: {WIND:.1f}", True, BLACK), (280, 20))
    WIN.blit(FONT.render(f"Turn: {players[active]['name']}", True, BLACK), (420, 20))
    WIN.blit(FONT.render("Enter angle & power, then press FIRE (space) or click FIRE.", True, BLACK), (20, 80))
    fire_text = BIG.render("FIRE", True, WHITE)
    fire_rect = pygame.Rect(880, 15, 100, 50)
    pygame.draw.rect(WIN, (180,0,0), fire_rect)
    WIN.blit(fire_text, (fire_rect.x+10, fire_rect.y+5))
    if winner:
        s = BIG.render(f"{winner} WINS!", True, BLACK)
        WIN.blit(s, (WIDTH//2 - s.get_width()//2, HEIGHT//2 - s.get_height()//2))

def check_collision(px, py):
    # check with players (circle collision) and ground
    # ground collision: if py >= ground_y at integer x
    if px < 0 or px >= WIDTH: return True, None
    gx = GROUND_Y[int(px)]
    if py >= gx:
        return True, "ground"
    for i, pl in enumerate(players):
        dx = px - pl["x"]
        dy = py - pl["y"]
        if dx*dx + dy*dy <= (PLAYER_RADIUS+6)**2:
            return True, i
    return False, None

def make_crater(cx, cy, radius=25):
    # remove ground pixels within circle by raising ground Y up (simple crater)
    for x in range(max(0, int(cx-radius)), min(WIDTH, int(cx+radius))):
        dy = (x - cx)
        try:
            delta = int(math.sqrt(max(0, radius*radius - dy*dy)))
        except:
            delta = 0
        new_y = min(HEIGHT, int(cy + delta))
        # ensure ground >= new_y
        if new_y < GROUND_Y[x]:
            GROUND_Y[x] = new_y

# main loop
running = True
while running:
    dt = clock.tick(FPS) / 1000.0  # seconds
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        angle_box.handle_event(event)
        power_box.handle_event(event)
        if event.type == pygame.MOUSEBUTTONDOWN:
            mx,my = event.pos
            fire_rect = pygame.Rect(880, 15, 100, 50)
            if fire_rect.collidepoint((mx,my)) and not projectile:
                # fire
                ang = angle_box.get_value(45)
                power = power_box.get_value(60)
                shooter = players[active]
                # Determine facing: player on left shoots right, player on right shoots left
                direction = 1 if shooter["x"] < WIDTH//2 else -1
                start_x = shooter["x"] + direction*(PLAYER_RADIUS+8)
                start_y = shooter["y"] - 4
                projectile = fire(ang, power, start_x, start_y, direction)
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_SPACE and not projectile:
                ang = angle_box.get_value(45)
                power = power_box.get_value(60)
                shooter = players[active]
                direction = 1 if shooter["x"] < WIDTH//2 else -1
                start_x = shooter["x"] + direction*(PLAYER_RADIUS+8)
                start_y = shooter["y"] - 4
                projectile = fire(ang, power, start_x, start_y, direction)
            if event.key == pygame.K_r:
                # restart
                GROUND_Y = generate_terrain()
                p1_x, p1_y = place_player(30, 200)
                p2_x, p2_y = place_player(WIDTH-200, WIDTH-30)
                players[0]["x"], players[0]["y"] = p1_x, p1_y
                players[1]["x"], players[1]["y"] = p2_x, p2_y
                projectile = None
                winner = None
                active = 0
                WIND = random.uniform(-20,20)

    # update projectile
    if projectile and projectile["active"]:
        # apply simple physics: vx affected by wind (constant accel), vy by gravity
        projectile["vx"] += WIND * dt
        projectile["vy"] += GRAV * dt
        projectile["x"] += projectile["vx"] * dt
        projectile["y"] += projectile["vy"] * dt
        projectile["t"] += dt

        col, who = check_collision(projectile["x"], projectile["y"])
        if col:
            projectile["active"] = False
            if who == "ground":
                make_crater(projectile["x"], projectile["y"], radius=28)
                # small explosion animation could be added
            elif isinstance(who, int):
                # hit player
                winner = players[active]["name"]
            # switch turn only if game not over
            if not winner:
                active = 1-active
            # remove projectile
            projectile = None

    draw_scene()
    # small HUD text
    WIN.blit(FONT.render("Controls: click angle/power boxes to type, SPACE or FIRE to shoot, R to restart", True, BLACK), (20, HEIGHT-30))
    pygame.display.flip()

pygame.quit()
sys.exit()
