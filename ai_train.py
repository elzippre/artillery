# ai_train.py
# Repository: https://github.com/elzippre/artillery
import math
import random
import numpy as np
import pygad
from functools import partial
import yaml
from typing import Tuple, Dict, Union
# Use the same deterministic terrain and physics logic as game.py but headless
WIDTH, HEIGHT = 1000, 600
random.seed(1)
np.random.seed(1)

def make_terrain(width: int = WIDTH,
                 height: int = HEIGHT,
                 points: int = 12,
                 variance: int = 180,
                 base: int = None,
                 yaml_path: Union[str, None] = "terrain.yaml") -> np.ndarray:
    """
    Create a 1D terrain heightmap. If yaml_path is provided and the file exists
    and contains a suitable height array or specification, load terrain from it.
    Supported YAML formats (in order of preference):
      1) A mapping with key "heights" or "terrain" holding a list/sequence of length `width`.
         Example:
           terrain: [300, 302, 299, ...]
      2) A mapping with keys used to regenerate terrain:
           points: 12
           variance: 180
           base: 380
           seed: 1            # optional
      3) A top-level sequence of heights (list of ints) of length `width`.
    If yaml_path is None or loading fails, a procedurally generated terrain is returned.
    """
    if base is None:
        base = height // 2 + 80

    # Try to load YAML if requested
    if yaml_path is not None:
        try:
            with open(yaml_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
            # Case 1: mapping with "heights" or "terrain"
            for key in ("heights", "terrain"):
                if isinstance(data, dict) and key in data:
                    heights = data[key]
                    if isinstance(heights, (list, tuple)) and len(heights) == width:
                        return np.array([int(h) for h in heights], dtype=int)
                    if isinstance(heights, (list, tuple)) and len(heights) >= 2:
                        xs = np.linspace(0, width, len(heights))
                        xp = np.arange(width)
                        yp = np.interp(xp, xs, heights)
                        return yp.astype(int)
            # Case 2: regeneration parameters
            if isinstance(data, dict) and any(k in data for k in ("points","variance","base","seed")):
                pts = int(data.get("points", points))
                var = int(data.get("variance", variance))
                b = int(data.get("base", base))
                seed = data.get("seed", None)
                if seed is not None:
                    random.seed(int(seed))
                    np.random.seed(int(seed))
                xs = np.linspace(0, width, pts)
                ys = [b + random.randint(-var, var) for _ in xs]
                xp = np.arange(width)
                yp = np.interp(xp, xs, ys)
                return yp.astype(int)
            # Case 3: top-level sequence of heights
            if isinstance(data, (list, tuple)):
                if len(data) == width:
                    return np.array([int(h) for h in data], dtype=int)
                if len(data) >= 2:
                    xs = np.linspace(0, width, len(data))
                    xp = np.arange(width)
                    yp = np.interp(xp, xs, data)
                    return yp.astype(int)
        except FileNotFoundError:
            pass
        except Exception:
            pass

    # Procedural fallback (same behavior as original)
    xs = np.linspace(0, width, points)
    ys = [base + random.randint(-variance, variance) for _ in xs]
    xp = np.arange(width)
    yp = np.interp(xp, xs, ys)
    return yp.astype(int)

terrain = make_terrain(yaml_path="terrain.yaml")


def terrain_height_at(x):
    x = int(min(max(x, 0), WIDTH-1))
    return terrain[x]

class Player:
    def __init__(self, x, color):
        self.x = int(x)
        self.y = terrain_height_at(self.x) - 10
        self.radius = 10
        self.color = color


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


def simulate_shot(x0, y0, angle_deg, power, dt=0.02, gravity=200.0):
    angle = math.radians(angle_deg)
    vx = math.cos(angle) * power
    vy = -math.sin(angle) * power
    x, y = x0, y0
    traj = []
    for _ in range(10000):
        x += vx * dt
        vy += gravity * dt
        y += vy * dt
        traj.append((x,y))
        if x < 0 or x >= WIDTH or y >= HEIGHT:
            break
        if y >= terrain_height_at(int(x)):
            break
    return traj

def check_hit(traj, target, hit_radius=15):
    for (px,py) in traj:
        dx = px - target.x
        dy = py - target.y
        if dx*dx + dy*dy <= hit_radius*hit_radius:
            return True
    return False

# Setup scenario: shooter is player1 at left, target is player2 at right
p1 = Player(80, (255,0,0))
p2 = Player(WIDTH-80, (0,255,0))
# Muzzle positions
muzzle_x = p1.x + 15
muzzle_y = p1.y - 5

# Hilfsfunktionen
def distance(p1, p2):
    dx = float(p1[0]) - float(p2[0])
    dy = float(p1[1]) - float(p2[1])
    return math.hypot(dx, dy)

def last_impact_point(traj):
    if not traj:
        return (float('nan'), float('nan'))
    # Verwende letzten Punkt innerhalb Spielfeldgrenzen (oder letzten berechneten)
    return traj[-1]

# Zielposition als Tupel (x,y) für Fitness-Berechnung
target_pos = (p2.x, p2.y)

# maximal mögliche Distanz (z.B. Diagonale der Spielwelt) für Normalisierung
max_dist = math.hypot(WIDTH, HEIGHT)

def fitness_func(ga_instance, solution, solution_idx):
    # solution -> [angle_degrees, power]
    angle = float(solution[0])
    power = float(solution[1])

    # Simuliere einen Schuss
    traj = simulate_shot(muzzle_x, muzzle_y, angle, power)

    # Prüfe Trajektorie
    if not isinstance(traj, (list, tuple)) or len(traj) == 0:
        return -1.0  # starke Bestrafung bei fehlerhafter Simulation

    impact = last_impact_point(traj)  # (x, y)

    # Sicherstellen, dass impact valide ist
    if not (isinstance(impact, (list, tuple)) and len(impact) == 2):
        return -1.0

    # Distanz vom Einschlagsort zum Ziel (berücksichtigt x und y -> also auch unterschiedliche Höhen)
    dist = distance(impact, target_pos)

    # Optional: extra Bonus bei direktem Treffer (innerhalb Hit-Radius)
    hit_radius = 15.0
    if dist <= hit_radius:
        return 1.0  # maximaler Fitnesswert

    # Normalisiere Fitness zwischen 0 und 1 (je näher, desto besser)
    fitness = max(0.0, (max_dist - dist) / max_dist)
    return fitness


# Genetic algorithm parameters
ga = pygad.GA(
    num_generations=60,
    num_parents_mating=6,
    sol_per_pop=24,
    num_genes=2,
    fitness_func=fitness_func,
    gene_space=[{'low':0.0, 'high':90.0}, {'low':30.0, 'high':600.0}],
    mutation_percent_genes=20,
    parent_selection_type="tournament",
    crossover_type="two_points",
    mutation_type="random",
    keep_parents=6,
    random_seed=1
)

ga.run()
solution, solution_fitness, solution_idx = ga.best_solution()
print_player_positions(p1, p2)
print("Best solution (angle_deg, power):", solution)
print("Fitness:", solution_fitness)

# Evaluate best solution with many trials
best_angle = solution[0]
best_power = solution[1]
hits = 0
trials = 200
for _ in range(trials):
    a = best_angle + random.uniform(-1.0,1.0)
    p = max(10.0, best_power + random.uniform(-5.0,5.0))
    traj = simulate_shot(muzzle_x, muzzle_y, a, p)
    if check_hit(traj, p2):
        hits += 1
print(f"Hit rate over {trials} trials: {hits}/{trials} = {hits/trials:.3f}")
