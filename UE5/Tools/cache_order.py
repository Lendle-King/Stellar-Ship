"""Offline meshoptimizer v0.23 C API. Never simplify, quantize or rotate corners."""

import ctypes as ct
import os
from pathlib import Path

import numpy as np


class Stats(ct.Structure):
    _fields_ = [
        ("vertices", ct.c_uint),
        ("warps", ct.c_uint),
        ("acmr", ct.c_float),
        ("atvr", ct.c_float),
    ]


def optimize_batch(key, tri, uv, tile):
    # Only for smooth, opaque, unlit sections. Split UV seams in the model.
    path = os.environ.get("MESHOPT_LIB")
    if not path:
        print("MESHOPT_LIB unset, retaining source order for", key)
        return tri, uv, tile
    lib = ct.CDLL(str(Path(path).resolve(strict=True)))
    reorder = lib.meshopt_optimizeVertexCache
    analyze = lib.meshopt_analyzeVertexCache
    ptr = ct.POINTER(ct.c_uint)
    reorder.argtypes = [ptr, ptr, ct.c_size_t, ct.c_size_t]
    reorder.restype = None
    analyze.argtypes = [ptr, ct.c_size_t, ct.c_size_t, ct.c_uint, ct.c_uint, ct.c_uint]
    analyze.restype = Stats
    parts = [tri, uv] if tile is None else [tri, uv, tile]
    corners = np.concatenate(parts, axis=2)
    _, labels = np.unique(
        corners.reshape(-1, corners.shape[-1]), axis=0, return_inverse=True
    )
    old = np.ascontiguousarray(labels.reshape(-1, 3), dtype=np.uint32)
    new = np.empty_like(old)
    count = int(old.max()) + 1
    reorder(new.ctypes.data_as(ptr), old.ctypes.data_as(ptr), old.size, count)
    # Stable sorting also handles repeated triangles. This is a permutation of
    # faces only. Corner order, multiplicity and each UV tuple must survive.
    order = np.empty(len(old), dtype=int)
    order[np.lexsort(new.T)] = np.lexsort(old.T)
    if not np.array_equal(old[order], new):
        raise ValueError(key + ": meshoptimizer changed a triangle")

    def cost(indices, size):
        stats = analyze(indices.ctypes.data_as(ptr), indices.size, count, size, 0, 0)
        return stats.vertices

    results = [(cost(old, n), cost(new, n)) for n in (16, 32)]
    accepted = all(after <= 0.90 * before for before, after in results)
    print("CACHE", key, count, results, "accepted" if accepted else "skipped")
    if not accepted:
        return tri, uv, tile
    return tri[order], uv[order], None if tile is None else tile[order]
