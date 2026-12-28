"""Export the evaluated jaw and back muscles, with the bones that register them.
blender -b --factory-startup --disable-autoexec Startup.blend --python-exit-code 1 --python scripts/import-zanatomy-muscles-source.py -- /tmp/muscles.npz
"""

import sys

import bpy
import numpy as np

ribs = "First Second Third Fourth Fifth Sixth Seventh Eighth Ninth Tenth Eleventh Twelfth"
names = ["Frontal bone", "Occipital bone", "Sphenoid bone", "Mandible", "Sacrum"]
names += [f"Vertebra T{i}" for i in range(1, 13)]
names += [f"Vertebra L{i}" for i in range(1, 6)]
for side in "lr":
    names += [
        k + "." + side
        for k in (
            "Temporal bone",
            "Parietal bone",
            "Zygomatic bone",
            "Maxilla",
            "Humerus",
            "Scapula",
            "Hip bone",
            *(n + " rib" for n in ribs.split()),
            "Temporalis muscle",
            "Latissimus dorsi muscle",
        )
    ]
out = {}
deps = bpy.context.evaluated_depsgraph_get()
for name in names:
    ev = bpy.data.objects[name].evaluated_get(deps)
    me = ev.to_mesh()
    me.calc_loop_triangles()
    out[name] = np.array([ev.matrix_world @ p.co for p in me.vertices])[
        :, [0, 2, 1]
    ] * [1000, 1000, -1000]
    out[name + "-f"] = np.array(
        [t.vertices[:] for t in me.loop_triangles], dtype=np.uint32
    )
    ev.to_mesh_clear()
np.savez(sys.argv[sys.argv.index("--") + 1], **out)
