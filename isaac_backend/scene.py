"""Build the exported DROID scene geometry as USD/PhysX."""
import math
import numpy as np
from scipy.spatial.transform import Rotation
from pxr import Gf, PhysxSchema, Sdf, UsdGeom, UsdLux, UsdPhysics, UsdShade

from isaacsim.sensors.camera import Camera


def quat(values):
    w, x, y, z = map(float, values)
    return Gf.Quatf(w, Gf.Vec3f(x, y, z))


def transform(prim, position, orientation, scale=None):
    xform = UsdGeom.Xformable(prim)
    xform.AddTranslateOp().Set(Gf.Vec3d(*map(float, position)))
    xform.AddOrientOp().Set(quat(orientation))
    if scale is not None:
        xform.AddScaleOp().Set(Gf.Vec3f(*map(float, scale)))


class Scene:
    def __init__(self, stage, spec):
        self.stage = stage
        self.bodies = {}
        self.geoms = {}
        self.joints = {}
        self.cloth = {}
        self.owners = {}
        self.materials = {}
        self.cameras = {}
        UsdGeom.Xform.Define(stage, "/World/Props")
        UsdLux.DomeLight.Define(stage, "/World/Illumination").CreateIntensityAttr(700)
        by_id = {body["id"]: body for body in spec["bodies"]}
        for body in spec["bodies"]:
            path = f"/World/Props/b{body['id']}"
            prim = UsdGeom.Xform.Define(stage, path).GetPrim()
            transform(prim, body["position"], body["orientation"])
            self.bodies[body["name"]] = prim
            self.owners[path] = body["name"]
            if body["joints"]:
                UsdPhysics.RigidBodyAPI.Apply(prim)
                # The verifier samples support contacts on every control step.
                PhysxSchema.PhysxRigidBodyAPI.Apply(prim).CreateSleepThresholdAttr(0.0)
                UsdPhysics.MassAPI.Apply(prim).CreateMassAttr(max(.001, body["mass"]))
                PhysxSchema.PhysxContactReportAPI.Apply(prim).CreateThresholdAttr(0.0)
            for index, shape in enumerate(body["shapes"]):
                self.shape(f"{path}/g{index}", shape, body["name"])
            for joint in body["joints"]:
                if joint["kind"] != "free":
                    self.joint(path, body, by_id[body["parent"]], joint)
        for index, goal in enumerate(spec["task"]["goals"]):
            if goal.get("show_target"):
                self.target_ring(f"/World/TargetRing{index}", goal["offset"], goal["threshold"])
        for cloth in spec["cloth"]:
            self.surface(cloth)
        for cam in spec["cameras"]:
            orientation = Rotation.from_matrix(cam["rotation"]).as_quat(scalar_first=True)
            path = f"/World/{cam['name']}"
            self.cameras[cam["name"]] = Camera(
                prim_path=path, position=np.array(cam["position"]), orientation=orientation,
                resolution=(640, 360), frequency=60,
            )
            self.cameras[cam["name"]].set_world_pose(
                position=np.array(cam["position"]), orientation=orientation, camera_axes="usd",
            )
            camera = UsdGeom.Camera.Get(stage, path)
            vertical = 20.955 * 9 / 16
            camera.GetHorizontalApertureAttr().Set(20.955)
            camera.GetVerticalApertureAttr().Set(vertical)
            camera.GetFocalLengthAttr().Set(vertical / (2 * math.tan(math.radians(cam["fov"]) / 2)))

    def target_ring(self, path, center, radius):
        """Draw a non-colliding band just above the target surface."""
        ring = UsdGeom.Mesh.Define(self.stage, path)
        segments = 96
        points, indices = [], []
        for i in range(segments):
            angle = 2 * math.pi * i / segments
            for r in (radius - .005, radius + .005):
                points.append((r * math.cos(angle), r * math.sin(angle), .001))
            start = 2 * i
            following = 2 * ((i + 1) % segments)
            indices.extend((start, start + 1, following + 1, following))
        ring.CreatePointsAttr(points)
        ring.CreateFaceVertexCountsAttr([4] * segments)
        ring.CreateFaceVertexIndicesAttr(indices)
        ring.CreateSubdivisionSchemeAttr(UsdGeom.Tokens.none)
        ring.CreateDisplayColorAttr([Gf.Vec3f(.01, .28, 1.0)])
        ring.AddTranslateOp().Set(Gf.Vec3d(*center))

    def shape(self, path, shape, owner):
        kind = shape["kind"]
        size = shape["size"]
        position = list(shape["pos"])
        scale = None
        if kind in ("box", "plane"):
            geom = UsdGeom.Cube.Define(self.stage, path)
            geom.CreateSizeAttr(2.0)
            scale = size
            if kind == "plane":
                scale = (3, 3, .025)
                position[2] -= .025
        elif kind in ("ellipsoid", "sphere"):
            geom = UsdGeom.Sphere.Define(self.stage, path)
            geom.CreateRadiusAttr(1.0)
            scale = size if kind == "ellipsoid" else [size[0]] * 3
        else:
            cls = {"capsule": UsdGeom.Capsule, "cylinder": UsdGeom.Cylinder}[kind]
            geom = cls.Define(self.stage, path)
            geom.CreateAxisAttr("Z")
            geom.CreateRadiusAttr(size[0])
            geom.CreateHeightAttr(2 * size[1])
        prim = geom.GetPrim()
        transform(prim, position, shape["quat"], scale)
        geom.CreateDisplayColorAttr([Gf.Vec3f(*shape["rgba"][:3])])
        geom.CreateDisplayOpacityAttr([shape["rgba"][3]])
        self.geoms[shape["name"]] = prim
        self.owners[path] = owner
        if shape["collision"]:
            UsdPhysics.CollisionAPI.Apply(prim)
            api = PhysxSchema.PhysxCollisionAPI.Apply(prim)
            api.CreateContactOffsetAttr(.002)
            api.CreateRestOffsetAttr(0.0)
            friction = round(shape["friction"], 3)
            if friction not in self.materials:
                material = UsdShade.Material.Define(self.stage, f"/World/ContactMaterial{len(self.materials)}")
                surface = UsdPhysics.MaterialAPI.Apply(material.GetPrim())
                surface.CreateStaticFrictionAttr(friction)
                surface.CreateDynamicFrictionAttr(friction * .85)
                self.materials[friction] = material
            UsdShade.MaterialBindingAPI.Apply(prim).Bind(self.materials[friction], materialPurpose="physics")

    def joint(self, path, body, parent, spec):
        angular = spec["kind"] == "hinge"
        cls = UsdPhysics.RevoluteJoint if angular else UsdPhysics.PrismaticJoint
        joint = cls.Define(self.stage, f"{path}/constraint")
        joint.CreateAxisAttr("X")
        joint.CreateBody1Rel().SetTargets([Sdf.Path(path)])
        rotation = Rotation.from_quat(body["orientation"], scalar_first=True)
        axis = np.asarray(spec["axis"])
        ref = np.eye(3)[np.argmin(np.abs(axis))]
        vertical = np.cross(axis, ref)
        vertical /= np.linalg.norm(vertical)
        frame = Rotation.from_matrix(np.column_stack((axis, vertical, np.cross(axis, vertical))))
        world_position = np.asarray(body["position"]) + rotation.apply(spec["pos"])
        world_frame = rotation * frame
        self.joints[spec["name"]] = (body, parent, spec, world_frame)
        if parent["joints"]:
            joint.CreateBody0Rel().SetTargets([Sdf.Path(f"/World/Props/b{parent['id']}")])
            inverse = Rotation.from_quat(parent["orientation"], scalar_first=True).inv()
            pos0 = inverse.apply(world_position - parent["position"])
            rot0 = inverse * world_frame
        else:
            pos0, rot0 = world_position, world_frame
        joint.CreateLocalPos0Attr(Gf.Vec3f(*map(float, pos0)))
        joint.CreateLocalRot0Attr(quat(rot0.as_quat(scalar_first=True)))
        joint.CreateLocalPos1Attr(Gf.Vec3f(*spec["pos"]))
        joint.CreateLocalRot1Attr(quat(frame.as_quat(scalar_first=True)))
        factor = 180 / math.pi if angular else 1
        low, high = spec["range"]
        joint.CreateLowerLimitAttr((low - spec["initial"]) * factor)
        joint.CreateUpperLimitAttr((high - spec["initial"]) * factor)
        drive = UsdPhysics.DriveAPI.Apply(joint.GetPrim(), "angular" if angular else "linear")
        drive.CreateStiffnessAttr(spec["stiffness"] / factor)
        drive.CreateDampingAttr(spec["damping"] / factor)

    def surface(self, cloth):
        from omni.physx.scripts import deformableUtils

        path = f"/World/Props/{cloth['name']}"
        mesh = UsdGeom.Mesh.Define(self.stage, path)
        mesh.CreatePointsAttr([Gf.Vec3f(*p) for p in cloth["vertices"]])
        mesh.CreateFaceVertexCountsAttr([3] * len(cloth["triangles"]))
        mesh.CreateFaceVertexIndicesAttr([i for triangle in cloth["triangles"] for i in triangle])
        mesh.CreateSubdivisionSchemeAttr("none")
        mesh.CreateDoubleSidedAttr(True)
        mesh.CreateDisplayColorAttr([Gf.Vec3f(.82, .83, .80)])
        if not deformableUtils.set_physics_surface_deformable_body(self.stage, mesh.GetPath()):
            raise RuntimeError(f"PhysX could not cook surface {cloth['name']}")
        self.owners[path] = cloth["name"]
        self.cloth[cloth["name"]] = mesh
