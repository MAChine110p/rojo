"""Private verifier consuming PhysX poses, contact reports and mesh vertices."""
import math

import numpy as np
from scipy.spatial.transform import Rotation


def outline(body):
    points = []
    for geom in body["shapes"]:
        if not geom["collision"]:
            continue
        size = geom["size"]
        kind = geom["kind"]
        if kind == "box":
            local = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]) * size
        elif kind in ("capsule", "cylinder"):
            angles = np.linspace(0, 2 * math.pi, 16, endpoint=False)
            ring = np.column_stack((size[0] * np.cos(angles), size[0] * np.sin(angles),
                                    np.full(16, size[1])))
            local = np.vstack((ring, ring * (1, 1, -1)))
            if kind == "capsule":
                local = np.vstack((local, [[0, 0, -size[1] - size[0]], [0, 0, size[1] + size[0]]]))
        elif kind in ("sphere", "ellipsoid"):
            axes = np.vstack((np.eye(3), -np.eye(3)))
            local = axes * (size if kind == "ellipsoid" else size[0])
        else:
            continue
        transform = Rotation.from_quat(geom["quat"], scalar_first=True)
        points.extend(transform.apply(local) + geom["pos"])
    return np.asarray(points)


def cavity(spec, target):
    if target == "sink":
        return .157, .227 if spec["layout"] == "sink_double" else .142, .136, 0
    kind, (a, b, height) = spec["props"][target]
    if kind in {"cup", "mug", "bowl", "pot"}:
        return a - .002, 0, height, .30 if kind == "bowl" else 0
    if kind in {"microwave", "microwave_open"}:
        return a - .012, b - .012, height - .012, 0
    margin = .013 if kind == "toaster" else .005
    return a - margin, b - margin, height, 0


class Verifier:
    def __init__(self, spec):
        self.spec = spec
        self.task = spec["task"]
        self.episode = spec["episode"]
        self.events = set()
        self.stage = 0
        self.initial = None
        self.wiped = set()
        self.grain_start = None
        self.spoon_in_rack = False
        self.outlines = {body["name"]: outline(body) for body in spec["bodies"]}
        if self.episode in (48, 99):
            prefix, count = ("dark_grain", 15) if self.episode == 48 else ("colored_grain", 24)
            self.grains = [f"{prefix}_{i}" for i in range(count)]

    @staticmethod
    def touching(state, body):
        return {other for other, _, _ in state["contacts"].get(body, ())}

    def held(self, state, body):
        return {"finger_left", "finger_right"} <= self.touching(state, body)

    def update(self, state):
        if self.initial is None:
            self.initial = state
            return
        p, j = state["positions"], state["joints"]
        n = self.episode
        if n == 7 and self.held(state, "short_orange_piece"):
            if "long_orange_piece" in self.touching(state, "short_orange_piece"):
                self.events.add("pieces_touched")
        if n in (29, 31, 84, 85):
            name = {29: "yellow_cylinder", 31: "white_pack", 84: "loose_fork", 85: "orange_toy_fruit"}[n]
            if p[name][2] - self.initial["positions"][name][2] >= .023 and self.held(state, name):
                self.events.add("object_lifted")
        if n == 43 and self.held(state, "brown_folded_piece"):
            delta = p["brown_folded_piece"] - p["clear_cup"]
            if np.linalg.norm(delta[:2]) <= .038 and delta[2] >= .083:
                self.events.add("piece_over_cup")
        if n == 22 and self.held(state, "duster") and "whiteboard" in self.touching(state, "duster"):
            frame = state["rotations"]["duster"]
            if frame[2, 2] >= .92:
                for name, center in state["marks"].items():
                    local = (center - p["duster"]) @ frame
                    if abs(local[0]) <= .046 and abs(local[1]) <= .022:
                        self.wiped.add(name)
                if len(self.wiped) == 6:
                    self.events.add("board_erased")
        if n in (48, 99):
            tool = "red_tool" if n == 48 else "long_spoon"
            positions = np.array([p[name][:2] for name in self.grains])
            if not self.held(state, tool):
                self.grain_start = None
            elif self.grain_start is None and set(self.grains) & self.touching(state, tool):
                self.grain_start = positions
            elif self.grain_start is not None:
                if np.count_nonzero(np.linalg.norm(positions - self.grain_start, axis=1) > .016) >= 5:
                    self.events.add("grains_moved_with_tool")
        if n == 52:
            valve = j["faucet_lever_joint"]
            if valve >= .28:
                self.stage = 1
                self.events.discard("tap_cycled_then_spoon_placed")
            if self.stage == 1 and valve <= .10:
                self.stage = 2
            spoon_goal = next(goal for goal in self.task["goals"] if goal["body"] == "spoon")
            spoon_in_rack = self.goal(spoon_goal, state)
            if self.stage == 2 and valve <= .10 and spoon_in_rack and not self.spoon_in_rack:
                self.events.add("tap_cycled_then_spoon_placed")
            self.spoon_in_rack = spoon_in_rack
        if n == 81:
            centered = abs(j["faucet_joint"]) <= .10
            if centered and j["faucet_lever_joint"] <= .10:
                self.stage = 1
            if centered and self.stage and j["faucet_lever_joint"] >= .28:
                self.events.add("tap_centered_then_opened")
        if n == 59 and j["cream_box_button_joint"] >= .0025:
            self.events.add("button_pressed")
        if n == 86 and j["silver_toaster_lever_joint"] <= -.027:
            self.events.add("lever_pressed")
        if n == 72:
            cup_goal = next(goal for goal in self.task["goals"] if goal["body"] == "yellow_cup")
            if (any(other == "world" and geom == "unnamed_4" and normal > .25
                    for other, geom, normal in state["contacts"].get("red_bowl", ()))
                    and self.goal(cup_goal, state)):
                self.events.add("cup_placed_first")
        if n == 82:
            if j["carton_lid_joint"] >= .68:
                self.stage = 1
            if self.stage and j["carton_lid_joint"] <= .12:
                self.events.add("lid_opened_and_closed")

    @staticmethod
    def settled(state, name):
        linear, angular = state["speeds"][name]
        return linear < .035 and angular < 1.6

    def points(self, state, name, target):
        p, r = state["positions"], state["rotations"]
        return (self.outlines[name] @ r[name].T + p[name] - p[target]) @ r[target]

    def goal(self, goal, state):
        kind, name, target = (goal[key] for key in ("kind", "body", "target"))
        offset, threshold = np.asarray(goal["offset"]), goal["threshold"]
        if kind == "joint":
            value = state["joints"][name]
            direction = goal.get("joint_direction")
            reached = (abs(value - offset[0]) <= threshold if direction is None
                       else direction * (value - offset[0]) >= -threshold)
            release_body = goal.get("release_body")
            return reached and state["joint_speeds"][name] < .06 and (
                release_body is None
                or not (self.touching(state, release_body) & {"finger_left", "finger_right", "robot"}))
        p, r = state["positions"], state["rotations"]
        contacts = state["contacts"].get(name, ())
        touched = self.touching(state, name)
        fingers = touched & {"finger_left", "finger_right"}
        supporting = {other for other, _, normal in contacts if normal > .25}
        if kind.startswith("cloth_"):
            vertices = state["cloth"][name]
            if state["cloth_speeds"][name] > .08 or fingers:
                return False
            local = (vertices - p[target]) @ r[target]
            # Deformable contact availability varies with PhysX. Support also
            # requires the cloth to be resting at the target's surface.
            if kind == "cloth_inside":
                a, b, rim, _ = cavity(self.spec, target)
                return bool(np.all(np.abs(local[:, :2]) <= (a + .004, b + .004))
                            and -.003 <= local[:, 2].min() <= .025 and local[:, 2].max() <= rim + .010)
            centers = local.reshape(7, 5, 3).mean(axis=1)
            stack_top = np.max(self.points(state, "right_white_cloth", target)[:, 2])
            return bool(np.linalg.norm(centers[0] - centers[-1]) <= .065
                        and np.max(np.linalg.norm(centers - centers[0], axis=1)) >= .05
                        and np.all(np.abs(local[:, :2]) <= (.12, .095))
                        and abs(local[:, 2].min() - stack_top) <= .025)
        shift = p[name] - self.initial["positions"][name]
        if kind in ("grasp", "carry"):
            return len(fingers) == 2 and shift[2] >= (threshold or .045) and (
                kind == "grasp" or shift[0] <= .75 * offset[0])
        if fingers or not self.settled(state, name):
            return False
        if "support_geom" in goal and not any(
            other == (target if kind == "on" else "world")
            and geom == goal["support_geom"] and normal > .25
            for other, geom, normal in contacts
        ):
            return False
        if "exclude_support" in goal and goal["exclude_support"] in supporting:
            return False
        if kind == "released":
            return bool(supporting and p[name][2] >= -.02)
        if kind == "table":
            return "world" in supporting and p[name][2] >= -.02 and (
                goal.get("anywhere") or np.linalg.norm(p[name][:2] - offset[:2]) <= threshold)
        if kind == "move":
            travel = np.linalg.norm(offset[:2])
            direction = offset[:2] / travel
            progress = shift[:2] @ direction
            return bool(supporting and p[name][2] >= -.02 and progress >= (threshold or .7 * travel)
                        and np.linalg.norm(shift[:2] - progress * direction) <= progress)
        if kind == "turn":
            initial = self.initial["rotations"][name][:, 0]
            forward = r[name][:, 0]
            yaw = math.atan2(np.cross(initial, forward)[2], initial @ forward)
            return (target or "world") in supporting and abs(yaw) >= threshold and r[name][2, 2] > .92
        local = (p[name] - p[target]) @ r[target]
        distance = np.linalg.norm(local[:2] - offset[:2])
        if kind == "near":
            initial_distance = np.linalg.norm((self.initial["positions"][name] - self.initial["positions"][target])[:2])
            if goal.get("any_side"):
                distance = np.linalg.norm((p[name] - p[target])[:2])
                return bool(supporting and p[name][2] >= -.02 and distance <= threshold
                            and initial_distance - distance > .025 and np.linalg.norm(shift[:2]) > .025)
            return bool(supporting and p[name][2] >= -.02 and distance <= (threshold or .045)
                        and initial_distance - np.linalg.norm(local[:2]) > .025)
        if kind == "on":
            if target == "pantry":
                depth, width, _ = self.spec["props"][target][1]
                points = self.points(state, name, target)
                if not np.all((points[:, 0] >= -depth) & (points[:, 0] <= depth - .024)
                              & (np.abs(points[:, 1]) <= width - .024)):
                    return False
            support = target in supporting or (target == "tissue_box" and "tissue" in supporting
                                               and target in self.touching(state, "tissue"))
            if "side" in goal and goal["side"] * local[1] <= 0:
                return False
            return support and (goal.get("anywhere") or distance <= (threshold or .05)) and (
                not offset[2] or abs(local[2] - offset[2]) <= .045) and (
                not goal["upright"] or r[name][2, 2] >= .95)
        if kind != "inside":
            raise ValueError(f"Unknown goal {kind}")
        a, b, rim, slope = cavity(self.spec, target)
        if not -.008 <= local[2] <= rim + .006 or r[target][2, 2] < .75:
            return False
        points = self.points(state, name, target)
        submerged = points[points[:, 2] < rim - .004]
        if not len(submerged):
            return False
        if target == "toaster":
            x = submerged[:, 0]
            slots = (-1, 1) if goal.get("either_slot") else (np.sign(offset[0]),)
            return (any(np.all((side * x >= .010) & (side * x <= a + .002)) for side in slots)
                    and np.all(np.abs(submerged[:, 1]) <= b + .002)
                    and any(geom == "toaster_bottom" and normal > .25 for _, geom, normal in contacts))
        if b:
            fits = np.all(np.abs(submerged[:, :2]) <= (a + .008, b + .008))
        else:
            radius = a - slope * (rim - np.maximum(0, submerged[:, 2]))
            fits = np.all(np.linalg.norm(submerged[:, :2], axis=1) <= radius + .008)
        peers = {g["body"] for g in self.task["goals"] if g["kind"] == "inside" and g["target"] == target}
        visited = {name}
        queue = list(supporting & peers)
        # A wedged object can rest on the cavity walls without an upward normal.
        # A brush against a wall while an unrelated object supports it is insufficient.
        resting = target in supporting or (target in touched and not supporting)
        while queue and not resting:
            peer = queue.pop()
            visited.add(peer)
            supports = {other for other, _, normal in state["contacts"].get(peer, ()) if normal > .25}
            resting = target in supports
            queue.extend((peers & supports) - visited)
        if "side" in goal:
            side = goal["side"]
            if side * local[1] <= .008 or np.any(side * submerged[:, 1] < -.008):
                return False
        return fits and resting and (not np.any(offset[:2]) or distance <= (
            threshold or max(.045, .52 * np.linalg.norm(offset[:2]))))

    def special(self, state):
        p, r = state["positions"], state["rotations"]
        if self.episode == 77:
            return abs(state["joints"]["drawer_slide"]) <= .012 and state["joint_speeds"]["drawer_slide"] < .02
        if self.episode == 74:
            name = "yellow_mug"
            shift = (p[name] - self.initial["positions"][name])[:2]
            progress = -shift[0]
            return (progress >= .10 and abs(shift[1]) <= progress
                    and r[name][2, 2] >= .95 and self.settled(state, name)
                    and "worktable" in {geom for _, geom, normal in state["contacts"].get(name, ()) if normal > .25}
                    and not self.touching(state, name) & {"finger_left", "finger_right"})
        name, target, bottom, dimensions, rim = self.spec["special"]
        points = self.points(state, name, target)
        fits = (np.max(np.linalg.norm(points[:, :2], axis=1)) <= dimensions[0] + .002 if len(dimensions) == 1
                else np.all(np.abs(points[:, :2]) <= np.asarray(dimensions) + .002))
        return (fits and points[:, 2].max() <= rim + .004 and r[target][2, 2] >= .90
                and self.settled(state, name) and self.settled(state, target)
                and not self.touching(state, name) & {"finger_left", "finger_right"}
                and any(other == target and geom == bottom and normal > .25
                        for other, geom, normal in state["contacts"].get(name, ())))

    def failures(self, state):
        failures = list(self.task["blockers"])
        failures.extend(f"missing milestone: {name}" for name in self.task["milestones"] if name not in self.events)
        if self.episode in (0, 60, 66, 74, 77, 91):
            if not self.special(state):
                failures.append("special task goal unsatisfied")
        else:
            failures.extend(f"{goal['kind']}: {goal['body']}" for goal in self.task["goals"]
                            if not self.goal(goal, state))
        if self.episode == 95:
            centers = np.array([state["positions"][goal["body"]][:2] for goal in self.task["goals"]])
            centered = centers - centers.mean(axis=0)
            _, _, axes = np.linalg.svd(centered, full_matrices=False)
            gaps = np.diff(np.sort(centered @ axes[0]))
            if np.any(np.abs(centered @ axes[1]) > .012) or np.any((gaps < .016) | (gaps > .075)):
                failures.append("letter tiles do not form one row")
        if not self.task["goals"] and self.episode not in (0, 60, 66, 74, 77, 91) and not failures:
            failures.append("no observable task outcome")
        return failures
