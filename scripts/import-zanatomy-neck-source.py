"""Export the neck vessels of Z-Anatomy as ring centers and radii, with the bones
and cartilages that register them.
blender -b --factory-startup --disable-autoexec Startup.blend --python-exit-code 1 --python scripts/import-zanatomy-neck-source.py -- /tmp/neck.npz
"""

import sys

import bpy
import numpy as np

SIDES = 12  # Points around each evaluated curve
bones = ["Mandible", "Occipital bone", "Sphenoid bone", "Hyoid bone", "Thyroid cartilage"]
bones += ["Cricoid cartilage", "Atlas (C1)", "Axis (C2)", *(f"Vertebra C{i}" for i in range(3, 8))]
bones += [f"Vertebra T{i}" for i in (1, 2)]
bones += [f"{k}.{s}" for k in ("Temporal bone", "Clavicle", "First rib") for s in "lr"]
tubes = ["Left common carotid artery", "Right common carotid artery"]
tubes += [
    f"{k}.{s}"
    for k in ("External carotid artery", "Internal carotid artery", "Internal jugular vein", "Vagus nerve (X)")
    for s in "lr"
]
out = {}
deps = bpy.context.evaluated_depsgraph_get()
for name in bones + tubes:
    ev = bpy.data.objects[name].evaluated_get(deps)
    me = ev.to_mesh()
    me.calc_loop_triangles()
    v = np.array([ev.matrix_world @ p.co for p in me.vertices])[:, [0, 2, 1]] * [1000, 1000, -1000]
    out[name] = v
    out[name + "-f"] = np.array([t.vertices[:] for t in me.loop_triangles], dtype=np.uint32)
    ev.to_mesh_clear()
np.savez(sys.argv[sys.argv.index("--") + 1], **out)
