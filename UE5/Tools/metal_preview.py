"""Cycles reference for Flight/Metal.ush, using Blender metres with +Y forward."""


def build(nt, base, params, flight):
    def link(pin, value):
        if isinstance(value, (float, int, tuple, list)):
            pin.default_value = value
        else:
            nt.links.new(value, pin)

    def op(kind, a, b=None, vector=False):
        n = nt.nodes.new("ShaderNodeVectorMath" if vector else "ShaderNodeMath")
        n.operation = kind
        link(n.inputs[0], a)
        if b is not None:
            link(n.inputs[3 if kind == "SCALE" else 1], b)
        return n.outputs[1 if kind == "DOT_PRODUCT" else 0]

    def vec(kind, a, b=None):
        return op(kind, a, b, True)

    def scale(a, b):
        return vec("SCALE", a, b)

    def dot(a, b):
        return vec("DOT_PRODUCT", a, b)

    def mul(a, b):
        return op("MULTIPLY", a, b)

    def add(a, b):
        return op("ADD", a, b)

    def sub(a, b):
        return op("SUBTRACT", a, b)

    def ab(a):
        return op("ABSOLUTE", a)

    def sat(a):
        return op("MINIMUM", 1, op("MAXIMUM", 0, a))

    g = nt.nodes.new("ShaderNodeNewGeometry").outputs
    n, v = g["Normal"], g["Incoming"]
    r = vec("REFLECT", scale(v, -1), n)
    split = nt.nodes.new("ShaderNodeSeparateXYZ")
    link(split.inputs[0], r)
    y, x, z = split.outputs
    inv = op("DIVIDE", 1, add(add(ab(x), ab(y)), ab(z)))
    t = op("MAXIMUM", 0, mul(-1, z))

    def fold(a):
        sign = sub(1, mul(2, op("LESS_THAN", a, 0)))
        return mul(add(a, mul(sign, t)), inv)

    uv = nt.nodes.new("ShaderNodeCombineXYZ")
    link(uv.inputs[0], add(0.5, mul(63 / 128, fold(x))))
    link(uv.inputs[1], sub(0.5, mul(63 / 128, fold(y))))
    tex = nt.nodes.new("ShaderNodeTexImage")
    import bpy

    tex.image = bpy.data.images.load(
        str(flight / ("Env%d.png" % params["probe"])), check_existing=True
    )
    tex.extension = "EXTEND"
    link(tex.inputs[0], uv.outputs[0])
    env = scale(tex.outputs[0], 4)
    f = op("POWER", sub(1, sat(ab(dot(n, v)))), 5)
    d = vec("SUBTRACT", params["lamp"], g["Position"])
    d2 = op("MAXIMUM", dot(d, d), 0.0001)
    h = op("POWER", sat(dot(r, scale(d, op("INVERSE_SQRT", d2)))), 64)
    visibility = sat(add(dot(base, (2, 3, 1)), 0.14))
    glint = scale(
        params["light"], op("DIVIDE", mul(1.45, h), add(1, op("DIVIDE", d2, 3.6)))
    )
    reflection = scale(
        vec(
            "MULTIPLY",
            vec("MULTIPLY", env, vec("ADD", env, (0.62, 0.62, 0.62))),
            (0.88, 0.96, 1),
        ),
        add(0.49, mul(0.46, f)),
    )
    highlights = vec(
        "ADD", vec("ADD", reflection, glint), scale((0.025, 0.065, 0.10), f)
    )
    return vec(
        "ADD", scale(base, sub(0.63, mul(0.18, f))), scale(highlights, visibility)
    )
