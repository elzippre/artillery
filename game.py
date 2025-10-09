# game.py
import pygame
import sys
import math
import random
import numpy as np
import time
import yaml
import os
import pygad

pygame.init()
WIDTH, HEIGHT = 1000, 600
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Artillery")

FONT = pygame.font.SysFont(None, 24)
BIG = pygame.font.SysFont(None, 36)
FPS = 60
GROUND_COLOR = (34, 139, 34)
SKY_COLOR = (135, 206, 235)
PLAYER_COLOR = (200, 30, 30)
PLAYER2_COLOR = (30, 30, 200)
PROJECTILE_COLOR = (0, 0, 0)

# Terrain generation (1D height map)
def make_terrain(width=WIDTH, height=HEIGHT, points=12, variance=180, base=HEIGHT//2+80, yaml_path=None):
    if yaml_path and os.path.exists(yaml_path):
        with open(yaml_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        terrain = np.array(data["terrain"], dtype=int)
    else:
        xs = np.linspace(0, width, points)
        ys = [base + random.randint(-variance, variance) for _ in xs]
        # interpolate
        xp = np.arange(width)
        yp = np.interp(xp, xs, ys)
        terrain = yp.astype(int)
    
    return terrain

def save_terrain_to_yaml(terrain_array, filename="terrain.yaml", width=WIDTH, height=HEIGHT, points=12, variance=180, base=None):
    """
    Saves a 1D terrain height array (numpy or list) to a YAML file with simple metadata.
    - terrain_array: iterable of integer heights (length should match width)
    - filename: output YAML path
    - width, height, points, variance, base: optional metadata
    """
    # ensure plain Python types
    terrain_list = [int(h) for h in terrain_array]

    data = {
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "width": int(width),
        "height": int(height),
        "points": int(points),
        "variance": int(variance),
        "base": int(base) if base is not None else None,
        "terrain": terrain_list
    }

    with open(filename, "w", encoding="utf-8") as f:
        yaml.safe_dump(data, f, sort_keys=False, allow_unicode=True)

if not os.path.exists("terrain.yaml"):
    terrain = make_terrain()
    save_terrain_to_yaml(terrain, filename="terrain.yaml", width=WIDTH, height=HEIGHT, points=12, variance=180, base=HEIGHT//2+80)
else:
    with open("terrain.yaml", "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    terrain = np.array(data["terrain"], dtype=int)

def terrain_height_at(x):
    x = int(min(max(x, 0), WIDTH-1))
    return terrain[x]


# Player class
class Player:
    def __init__(self, x, color):
        self.x = int(x)
        self.y = terrain_height_at(self.x) - 10
        self.radius = 10
        self.color = color
    def draw(self, surf):
        pygame.draw.circle(surf, self.color, (self.x, self.y), self.radius)

def print_player_positions(*players):
    """
    Druckt die Positionen der übergebenen Player-Objekte ins Terminal.
    Erfordert, dass jedes Objekt Attribute x, y und optional radius, color hat.
    """
    for i, p in enumerate(players, start=1):
        x = getattr(p, "x", None)
        y = getattr(p, "y", None)     
        parts = [f"Player {i}:", f"x={x}", f"y={y}"]
        print("  ".join(parts))

# Simple collision detection: projectile hits terrain or player
def simulate_shot(x0, y0, angle_deg, power, dt=0.02, gravity=200.0):
    angle = math.radians(angle_deg)
    vx = math.cos(angle) * power
    vy = -math.sin(angle) * power
    x, y = x0, y0
    trajectory = []
    for _ in range(10000):
        x += vx * dt
        vy += gravity * dt
        y += vy * dt
        trajectory.append((x, y))
        if x < 0 or x >= WIDTH or y >= HEIGHT:
            break
        if y >= terrain_height_at(int(x)):
            break
    return trajectory

def check_hit(trajectory, target_player, hit_radius=15):
    for px, py in trajectory:
        dx = px - target_player.x
        dy = py - target_player.y
        if dx*dx + dy*dy <= hit_radius*hit_radius:
            return True, (px, py)
    return False, None

# GUI text input box
class InputBox:
    def __init__(self, x, y, w, h, text=''):
        self.rect = pygame.Rect(x, y, w, h)
        self.color = (255,255,255)
        self.text = text
        self.txt_surface = FONT.render(text, True, (0,0,0))
        self.active = False
    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN:
            self.active = self.rect.collidepoint(event.pos)
        if event.type == pygame.KEYDOWN and self.active:
            if event.key == pygame.K_RETURN:
                self.active = False
            elif event.key == pygame.K_BACKSPACE:
                self.text = self.text[:-1]
            else:
                self.text += event.unicode
            self.txt_surface = FONT.render(self.text, True, (0,0,0))
    def draw(self, surf):
        pygame.draw.rect(surf, (255,255,255), self.rect)
        surf.blit(self.txt_surface, (self.rect.x+5, self.rect.y+5))
        pygame.draw.rect(surf, (0,0,0), self.rect, 2)

def draw_scene(p1, p2, traj=None, impact=None, ai_traj=None):
    screen.fill(SKY_COLOR)
    # build polygon points along the terrain and down to the bottom of the screen
    poly = [(x, int(terrain[x])) for x in range(WIDTH)]
    poly.append((WIDTH-1, HEIGHT))
    poly.append((0, HEIGHT))
    # fill area under the terrain line
    pygame.draw.polygon(screen, GROUND_COLOR, poly)
    # optionally draw the terrain top line for visibility
    line_points = [(x, int(terrain[x])) for x in range(0, WIDTH, 1)]
    pygame.draw.lines(screen, (0,0,0), False, line_points, 1)

    p1.draw(screen)
    p2.draw(screen)
    if traj:
        for pos in traj:
            x, y = int(pos[0]), int(pos[1])
            if 0<=x<WIDTH and 0<=y<HEIGHT:
                pygame.draw.circle(screen, PROJECTILE_COLOR, (x,y), 2)
    if ai_traj:
        for pos in ai_traj:
            x, y = int(pos[0]), int(pos[1])
            if 0<=x<WIDTH and 0<=y<HEIGHT:
                pygame.draw.circle(screen, (255,0,255), (x,y), 2)  # magenta AI traj
    if impact:
        pygame.draw.circle(screen, (255, 100, 0), (int(impact[0]), int(impact[1])), 8)
   

def main():
    global terrain
    clock = pygame.time.Clock()
    terrain = make_terrain(yaml_path="terrain.yaml")
    # place players on terrain edges
    p1 = Player(80, PLAYER_COLOR)
    p2 = Player(WIDTH-80, PLAYER2_COLOR)
    input_angle = InputBox(20, 20, 120, 28, "45")
    input_power = InputBox(160, 20, 120, 28, "200")
    active_player = 1
    running = True
    last_traj = None
    last_impact = None
    ai_solution = None
    ai_fitness = None
    ai_traj = None
    winner = None
    print_player_positions(p1, p2)
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            input_angle.handle_event(event)
            input_power.handle_event(event)
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_RETURN:
                    try:
                        angle = float(input_angle.text)
                        power = float(input_power.text)
                    except:
                        angle, power = 45.0, 200.0
                    shooter = p1 if active_player==1 else p2
                    target = p2 if active_player==1 else p1
                    # muzzle position slightly above shooter
                    muzzle_x = shooter.x + (15 if active_player==1 else -15)
                    muzzle_y = shooter.y - 5
                    traj = simulate_shot(muzzle_x, muzzle_y, angle if active_player==1 else 180-angle, power)
                    hit, impact = check_hit(traj, target)
                    last_traj = traj
                    last_impact = impact
                    ai_traj = None
                    if hit:
                        winner = active_player
                    else:
                        active_player = 2 if active_player==1 else 1
                if event.key == pygame.K_a:
                    # run AI GA for current shooter (blocking)
                    shooter = p1 if active_player==1 else p2
                    target = p2 if active_player==1 else p1
                    muzzle_x = shooter.x + (15 if active_player==1 else -15)
                    muzzle_y = shooter.y - 5
                    sol, fit, traj = find_best_solution(muzzle_x, muzzle_y, (target.x, target.y), num_generations=30, seed=1)
                    ai_solution = sol
                    ai_fitness = fit
                    ai_traj = traj

        draw_scene(p1, p2, last_traj, last_impact, ai_traj)
        # UI text
        ui_y = HEIGHT-60
        turn_text = BIG.render(f"Player {active_player}'s turn", True, (0,0,0))
        screen.blit(turn_text, (20, HEIGHT-60))
        input_angle.draw(screen)
        input_power.draw(screen)
        hint = FONT.render("Enter angle and power then press Enter. Player 1 angle is degrees right; Player 2 angle mirrored. Press 'A' for AI.", True, (0,0,0))
        screen.blit(hint, (20, HEIGHT-30))

        # AI info display
        if ai_solution is not None:
            angle_val = float(ai_solution[0])
            power_val = float(ai_solution[1])
            angle_text = FONT.render(f"AI -> angle: {angle_val:.1f}°, power: {power_val:.1f}, fitness: {ai_fitness:.3f}", True, (0,0,0))
            screen.blit(angle_text, (350, HEIGHT-60))

        if winner:
            win_text = BIG.render(f"Player {winner} wins! Close window to exit.", True, (0,0,0))
            screen.blit(win_text, (WIDTH//2-220, 20))
        pygame.display.update()
        clock.tick(30)
    pygame.quit()
    sys.exit()

# helper functions for AI (copied/adapted from ai_train.py)
def distance(p1, p2):
    dx = float(p1[0]) - float(p2[0])
    dy = float(p1[1]) - float(p2[1])
    return math.hypot(dx, dy)

def last_impact_point(traj):
    if not traj:
        return (float('nan'), float('nan'))
    return traj[-1]

def find_best_solution(muzzle_x, muzzle_y, target_pos, num_generations=30, seed=1):
    """
    Runs a short GA and returns (solution, fitness, traj).
    Blocking call — keep generations small for interactive use.
    """
    random.seed(seed)
    np.random.seed(seed)
    max_dist = math.hypot(WIDTH, HEIGHT)

    def fitness_local(ga_instance, solution, solution_idx):
        angle = float(solution[0])
        power = float(solution[1])
        traj = simulate_shot(muzzle_x, muzzle_y, angle, power)
        if not traj:
            return -1.0
        impact = last_impact_point(traj)
        if not (isinstance(impact, (list, tuple)) and len(impact) == 2):
            return -1.0
        dist = distance(impact, target_pos)
        hit_radius = 15.0
        if dist <= hit_radius:
            return 1.0
        return max(0.0, (max_dist - dist) / max_dist)

    ga = pygad.GA(
        num_generations=num_generations,
        num_parents_mating=max(2, int(0.25*24)),
        sol_per_pop=24,
        num_genes=2,
        fitness_func=fitness_local,
        gene_space=[{'low':0.0, 'high':90.0}, {'low':30.0, 'high':600.0}],
        mutation_percent_genes=20,
        parent_selection_type="tournament",
        crossover_type="two_points",
        mutation_type="random",
        keep_parents=6,
        random_seed=seed,
        suppress_warnings=True
    )

    ga.run()
    solution, solution_fitness, _ = ga.best_solution()
    best_angle = float(solution[0])
    best_power = float(solution[1])
    traj = simulate_shot(muzzle_x, muzzle_y, best_angle, best_power)
    return (solution, solution_fitness, traj)

if __name__ == "__main__":
    main()
