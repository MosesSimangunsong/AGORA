"""Geometry Nodes dari Python: scatter instance di permukaan (biji kopi, kerikil, daun, baut acak).

Pakai GN bila: jumlah elemen banyak + acak + perlu diatur ulang cepat (density/seed).
Untuk ekspor web: realize (core.apply_modifiers) lalu periksa jumlah tris; atau ekspor instance sebagai
objek terpisah dan instancing di Three.js (InstancedMesh) bila jumlahnya ribuan.
"""
import bpy

from . import core


def _in(node, name, kind=None):
    for s in node.inputs:
        if s.name == name and s.enabled and (kind is None or s.type == kind):
            return s
    raise KeyError(name)


def scatter(name, surface, instance, density=200.0, seed=0, scale=(0.8, 1.2), coll=None,
            align_normal=True):
    """Objek baru berisi instance `instance` yang tersebar di permukaan `surface`."""
    ng = bpy.data.node_groups.new(name + "_GN", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N = ng.nodes
    L = ng.links
    gi = N.new("NodeGroupInput")
    go = N.new("NodeGroupOutput")
    dist = N.new("GeometryNodeDistributePointsOnFaces")
    _in(dist, "Density").default_value = density
    _in(dist, "Seed").default_value = seed
    info = N.new("GeometryNodeObjectInfo")
    info.inputs["Object"].default_value = instance
    info.transform_space = "ORIGINAL"
    iop = N.new("GeometryNodeInstanceOnPoints")
    rv = N.new("FunctionNodeRandomValue")
    rv.data_type = "FLOAT"
    _in(rv, "Min", "VALUE").default_value = scale[0]
    _in(rv, "Max", "VALUE").default_value = scale[1]
    _in(rv, "Seed").default_value = seed + 1
    rot = N.new("FunctionNodeRandomValue")
    rot.data_type = "FLOAT_VECTOR"
    _in(rot, "Min", "VECTOR").default_value = (0, 0, 0)
    _in(rot, "Max", "VECTOR").default_value = (6.2832, 6.2832, 6.2832)
    real = N.new("GeometryNodeRealizeInstances")
    L.new(gi.outputs[0], dist.inputs["Mesh"])
    L.new(dist.outputs["Points"], iop.inputs["Points"])
    L.new(info.outputs["Geometry"], iop.inputs["Instance"])
    L.new(rv.outputs[[o.name for o in rv.outputs if o.enabled].index("Value")], _in(iop, "Scale"))
    if align_normal:
        L.new(dist.outputs["Rotation"], _in(iop, "Rotation"))
    else:
        L.new([o for o in rot.outputs if o.enabled][0], _in(iop, "Rotation"))
    L.new(iop.outputs["Instances"], real.inputs["Geometry"])
    L.new(real.outputs["Geometry"], go.inputs[0])

    me = surface.data.copy()
    ob = bpy.data.objects.new(name, me)
    core.link(ob, coll or surface.users_collection[0])
    ob.matrix_world = surface.matrix_world.copy()
    ob.data.materials.clear()
    for m in instance.data.materials:
        ob.data.materials.append(m)
    mod = ob.modifiers.new("Scatter", "NODES")
    mod.node_group = ng
    instance.hide_render = True
    instance["bkit_cutter"] = True  # sumber instance tidak ikut ekspor
    return ob
