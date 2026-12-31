"""Which Z-Anatomy ligaments go into the male model, and which bones guide them.

Left out on purpose: the ulnar collateral ligament of the elbow, which reaches the
radius in the source; the lateral temporomandibular ligament, which lies medial to
the zygomatic arch; the costoclavicular ligaments, which differ between sides; the anterior
tibiofibular ligaments, which float off the bone; and
the wrist and ankle retinacula, which need fitting over the tendons.
The knee ligaments are already in app/male-joints.json.
"""
# id, name, Z-Anatomy objects without their side
PAIRED = [
    ("sacrotuberous", "sacrotuberous ligament", ["Sacrotuberous ligament"]),
    ("sacrospinous", "sacrospinous ligament", ["Sacrospinous ligament"]),
    ("anterior-sacroiliac", "anterior sacroiliac ligament", ["Anterior sacro-iliac ligament"]),
    ("posterior-sacroiliac", "posterior sacroiliac ligament", ["Posterior sacro-iliac ligament"]),
    ("glenoid-labrum", "glenoid labrum", ["Glenoid labrum"]),
    ("glenohumeral", "glenohumeral ligaments", ["Superior glenohumeral ligament", "Middle glenohumeral ligament", "Inferior glenohumeral ligament"]),
    ("coracohumeral", "coracohumeral ligament", ["Coracohumeral ligament"]),
    ("acromioclavicular", "acromioclavicular ligament", ["Acromioclavicular ligament"]),
    ("coracoacromial", "coracoacromial ligament", ["Coraco-acromial ligament"]),
    ("coracoclavicular", "coracoclavicular ligament", ["Conoid ligament", "Trapezoid ligament"]),
    ("acetabular-labrum", "acetabular labrum", ["Acetabular labrum"]),
    ("transverse-acetabular", "transverse acetabular ligament", ["Transverse acetabular ligament"]),
    ("head-of-femur", "ligament of head of femur", ["Ligament of head of femur"]),
    ("iliofemoral", "iliofemoral ligament", ["Descending part of iliofemoral ligament", "Transverse part of iliofemoral ligament"]),
    ("pubofemoral", "pubofemoral ligament", ["Pubofemoral ligament"]),
    ("ischiofemoral", "ischiofemoral ligament", ["Ischiofemoral ligament"]),
    ("annular-radius", "annular ligament of radius", ["Annular ligament of radius"]),
    ("elbow-rcl", "radial collateral ligament of elbow", ["Radial collateral ligament"]),
    ("anterior-talofibular", "anterior talofibular ligament", ["Anterior talofibular ligament"]),
    ("posterior-talofibular", "posterior talofibular ligament", ["Posterior talofibular ligament"]),
    ("calcaneofibular", "calcaneofibular ligament", ["Calcaneofibular ligament"]),
    ("deltoid-ankle", "deltoid ligament of ankle", ["Posterior tibiotalar ligament", "Tibiocalcaneal ligament", "Tibionavicular ligament"]),
    ("posterior-tibiofibular", "posterior tibiofibular ligament", ["Posterior tibiofibular ligament"]),
    ("tmj-disc", "articular disc of temporomandibular joint", ["Articular disc of temporomandibular joint"]),
]
MIDLINE = [
    ("anterior-longitudinal", "Anterior longitudinal ligament", ["Anterior longitudinal ligament"]),
    ("posterior-longitudinal", "Posterior longitudinal ligament", ["Posterior longitudinal ligament"]),
    ("ligamenta-flava", "Ligamenta flava", ["Ligamenta flava"]),
    ("supraspinous", "Supraspinous ligament", ["Supraspinous ligament"]),
    ("nuchal", "Nuchal ligament", ["Nuchal ligament"]),
    ("interpubic-disc", "Interpubic disc", ["Interpubic disc"]),
]
PREFIX = "ZA:lig-"
BONES = (
    r"Vertebra [CTL]\d+|Atlas \(C1\)|Axis \(C2\)|Sacrum|Mandible|Sphenoid bone|Occipital bone|"
    r"(?:Temporal bone|Hip bone|Femur|Tibia|Fibula|Talus|Calcaneus|Navicular bone|Clavicle|Scapula|"
    r"Humerus|Radius|Ulna|First rib)\.[lr]"
)


def parts():
    """Yield (id, display name, source objects) for every ligament."""
    for key, name, sources in MIDLINE:
        yield PREFIX + key, name, sources
    for key, name, sources in PAIRED:
        for side, word in (("l", "Left"), ("r", "Right")):
            yield f"{PREFIX}{key}-{side}", f"{word} {name}", [f"{s}.{side}" for s in sources]
