"""Isaac Sim episode, evaluated entirely on the simulator side."""
from collections import defaultdict
import base64
import io
import math
import time

import numpy as np
from PIL import Image
from scipy.spatial.transform import Rotation
from pxr import PhysicsSchemaTools, UsdGeom
from omni.physx import get_physx_simulation_interface
from isaacsim.core.api import World
from isaacsim.core.simulation_manager import SimulationManager
from isaacsim.core.utils.types import ArticulationAction
from isaacsim.robot.manipulators.examples.franka import Franka
from isaacsim.sensors.camera import Camera

if __package__:
    from .scene import Scene
    from .verify import Verifier
else:
    from scene import Scene
    from verify import Verifier

DT = 1 / 60
LIMITS = np.array([
    [-2.8973, 2.8973], [-1.7628, 1.7628], [-2.8973, 2.8973],
    [-3.0718, -.0698], [-2.8973, 2.8973], [-.0175, 3.7525],
    [-2.8973, 2.8973], [0, .04], [0, .04],
])


class Episode:
    def __init__(self, spec, budget):
        self.budget = budget
        self.actions = []
        self.observations = []
        self.contacts = defaultdict(list)
        self.world = World(physics_dt=DT, rendering_dt=DT, stage_units_in_meters=1.0)
        self.scene = Scene(self.world.stage, spec)
        if spec["cloth"]:
            SimulationManager.enable_gpu_dynamics(True)
        self.robot = self.world.scene.add(Franka(prim_path="/World/Franka", name="franka"))
        if spec["arm"]:
            self.robot.set_joints_default_state(positions=np.r_[np.clip(spec["arm"], *LIMITS[:7].T), .04, .04])
        wrist = Camera(
            prim_path="/World/Franka/panda_hand/wrist_image_left",
            translation=np.array([.05, 0, .025]),
            orientation=Rotation.from_euler("y", math.pi).as_quat(scalar_first=True),
            resolution=(640, 360), frequency=60,
        )
        self.scene.cameras["wrist_image_left"] = wrist
        self.world.reset()
        for camera in self.scene.cameras.values():
            camera.initialize()
        self.subscription = get_physx_simulation_interface().subscribe_contact_report_events(self.on_contact)
        self.path_cache = {}
        self.geom_names = {str(prim.GetPath()): name for name, prim in self.scene.geoms.items()}
        self.verifier = Verifier(spec)
        self.previous = None
        self.sample = None
        for _ in range(42):
            self.tick()
        self.world.render()
        if "faucet_stream" in self.scene.geoms:
            UsdGeom.Imageable(self.scene.geoms["faucet_stream"]).MakeInvisible()
        self.verifier.update(self.sample)
        self.unsolved = bool(self.verifier.failures(self.sample))
        self.observations.append(self.proprioception())
        self.recent = []
        self.wall_start = time.monotonic()

    def identify(self, encoded):
        if encoded not in self.path_cache:
            path = str(PhysicsSchemaTools.intToSdfPath(encoded))
            owner = self.scene.owners.get(path)
            if owner is None:
                if "/panda_leftfinger" in path:
                    owner = "finger_left"
                elif "/panda_rightfinger" in path:
                    owner = "finger_right"
                elif path.startswith("/World/Franka/"):
                    owner = "robot"
            self.path_cache[encoded] = (owner, self.geom_names.get(path, path))
        return self.path_cache[encoded]

    def on_contact(self, headers, points):
        for header in headers:
            left, left_geom = self.identify(header.collider0)
            right, right_geom = self.identify(header.collider1)
            if left is None or right is None or left == right:
                continue
            for index in range(header.contact_data_offset, header.contact_data_offset + header.num_contact_data):
                contact = points[index]
                if contact.separation > .002:
                    continue
                # PhysX reports the normal from shape 1 toward shape 0.
                self.contacts[left].append((right, right_geom, float(contact.normal[2])))
                self.contacts[right].append((left, left_geom, -float(contact.normal[2])))

    def tick(self):
        self.contacts.clear()
        self.world.step(render=False)
        cache = UsdGeom.XformCache()
        positions, rotations = {}, {}
        for name, prim in self.scene.bodies.items():
            matrix = cache.GetLocalToWorldTransform(prim)
            rotation = matrix.ExtractRotationQuat()
            positions[name] = np.array(matrix.ExtractTranslation())
            rotations[name] = Rotation.from_quat(
                [rotation.GetReal(), *rotation.GetImaginary()], scalar_first=True,
            ).as_matrix()
        joints = {}
        for name, (body, parent, spec, frame) in self.scene.joints.items():
            child, base = body["name"], parent["name"]
            base_initial = Rotation.from_quat(parent["orientation"], scalar_first=True)
            parent_delta = Rotation.from_matrix(rotations[base]) * base_initial.inv()
            current_frame = parent_delta * frame
            if spec["kind"] == "slide":
                expected = positions[base] + parent_delta.apply(np.asarray(body["position"]) - parent["position"])
                delta = (positions[child] - expected) @ current_frame.as_matrix()[:, 0]
            else:
                child_initial = Rotation.from_quat(body["orientation"], scalar_first=True)
                change = Rotation.from_matrix(rotations[child]) * (parent_delta * child_initial).inv()
                delta = current_frame.inv().apply(change.as_rotvec())[0]
            joints[name] = float(spec["initial"] + delta)
        cloth = {name: np.array(mesh.GetPointsAttr().Get()) for name, mesh in self.scene.cloth.items()}
        marks = {name: np.array(cache.GetLocalToWorldTransform(prim).ExtractTranslation())
                 for name, prim in self.scene.geoms.items() if name.startswith("whiteboard_mark_")}
        old = self.previous
        speeds = {}
        for name, position in positions.items():
            if old is None:
                speeds[name] = (0.0, 0.0)
                continue
            linear = np.linalg.norm(position - old["positions"][name]) / DT
            delta = rotations[name] @ old["rotations"][name].T
            speeds[name] = (linear, Rotation.from_matrix(delta).magnitude() / DT)
        joint_speeds = {name: abs(value - old["joints"][name]) / DT if old is not None else 0
                        for name, value in joints.items()}
        cloth_speeds = {name: np.max(np.linalg.norm(vertices - old["cloth"][name], axis=1)) / DT
                        if old is not None else 0 for name, vertices in cloth.items()}
        self.sample = {
            "positions": positions, "rotations": rotations, "speeds": speeds, "contacts": dict(self.contacts),
            "joints": joints, "joint_speeds": joint_speeds, "cloth": cloth, "cloth_speeds": cloth_speeds,
            "marks": marks,
        }
        self.previous = self.sample

    def proprioception(self):
        return {
            "step": len(self.actions), "joint_positions": self.robot.get_joint_positions().tolist(),
            "joint_velocities": self.robot.get_joint_velocities().tolist(),
        }

    def describe(self):
        return {
            "joints": [*self.robot.dof_names], "limits": LIMITS.tolist(), "dt": DT,
            "budget": self.budget, "cameras": list(self.scene.cameras),
            "units": ["rad"] * 7 + ["m"] * 2,
        }

    def observe(self, cameras):
        if not isinstance(cameras, list) or any(type(name) is not str or name not in self.scene.cameras
                                                for name in cameras):
            raise ValueError("Unknown camera")
        result = {**self.proprioception(), "images": {}}
        if cameras:
            self.world.render()
        for name in cameras:
            rgba = self.scene.cameras[name].get_rgba()
            if rgba is None or not rgba.size:
                self.world.render()
                rgba = self.scene.cameras[name].get_rgba()
            if rgba is None or not rgba.size:
                raise RuntimeError(f"Camera unavailable: {name}")
            output = io.BytesIO()
            Image.fromarray(rgba[:, :, :3]).save(output, format="PNG")
            result["images"][name] = base64.b64encode(output.getvalue()).decode("ascii")
        return result

    def step_chunk(self, actions):
        if not isinstance(actions, list) or not 1 <= len(actions) <= 60:
            raise ValueError("Send 1–60 actions")
        if len(actions) + len(self.actions) > self.budget:
            raise ValueError("Control step budget exceeded")
        for action in actions:
            if not isinstance(action, list) or len(action) != len(LIMITS) or any(
                type(value) not in (float, int) or not math.isfinite(value) or not low <= value <= high
                for value, (low, high) in zip(action, LIMITS)
            ):
                raise ValueError("Expected nine finite joint targets within the declared limits")
        for action in actions:
            self.robot.apply_action(ArticulationAction(joint_positions=np.array(action)))
            self.actions.append(action)
            self.tick()
            self.observations.append(self.proprioception())
            self.verifier.update(self.sample)
            for mark in self.verifier.wiped:
                UsdGeom.Imageable(self.scene.geoms[mark]).MakeInvisible()
            if "faucet_stream" in self.scene.geoms:
                image = UsdGeom.Imageable(self.scene.geoms["faucet_stream"])
                if self.sample["joints"].get("faucet_lever_joint", 0) >= .28:
                    image.MakeVisible()
                else:
                    image.MakeInvisible()
            self.recent.append(self.verifier.failures(self.sample))
            self.recent = self.recent[-15:]
        return self.proprioception()

    def verdict(self):
        failures = self.verifier.failures(self.sample)
        if not self.unsolved:
            failures.append("task conditions satisfied at reset")
        if len(self.recent) < 15 or any(self.recent):
            failures.append("task conditions need 15 consecutive final control steps")
        return {"success": not failures, "failures": failures, "steps": len(self.actions)}
