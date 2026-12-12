"""SimTurbo 原生内核微基准。请在独立的兼容 CPython 3.7 x64 进程中测试每个构建。
默认读取仓库 dist。仅在测试环境中允许 SIMTURBO_NATIVE_PYD 指定待测文件。
"""
import array
import importlib.machinery
import importlib.util
import os
import sys
import time


def median_us(fn, iterations):
    samples = []
    for _ in range(8):
        start = time.perf_counter()
        for _ in range(iterations):
            fn()
        samples.append((time.perf_counter() - start) * 1e6 / iterations)
    return sorted(samples[1:])[3]


def benchmark(native):
    print("case,size,hits,skipped,median_us")
    for dense in (False, True):
        for size, count in ((1024, 31), (1024, 32), (1525, 30), (3500, 30),
                            (4096, 64), (4096, 128), (8192, 128), (16384, 128)):
            pairs = size * count
            if dense and pairs > 110000:
                continue
            objects = array.array("d", range(size))
            sources = array.array("d", range(count))
            args = (objects, objects, array.array("B", [1]) * size, sources, sources,
                    array.array("d", [16]) * count, array.array("B", [1 if dense else 5]) * count)
            run = lambda: native.filter_broadcaster_batch(*args)
            indices, broadcasters, skipped = run()
            assert len(indices) == len(broadcasters) == pairs - skipped
            iterations = 4 if dense else max(10, 1800000 // pairs)
            print("{},{},{},{},{:.3f}".format("dense" if dense else "sparse", pairs,
                                             len(indices), skipped, median_us(run, iterations)))

    class EnumDict:
        __slots__ = ("_values", "_key_type")
        _enumdict__unset = object()
        _key_maps = {}
        items = native.make_fast_enumdict_items()

    obj = EnumDict()
    for size in (3, 10, 16, 32, 100):
        obj._key_type = size
        EnumDict._key_maps[size] = {i: i for i in range(size)}
        obj._values = [i if i % 5 == 2 else EnumDict._enumdict__unset for i in range(size)]
        assert list(obj.items()) == [(i, i) for i in range(2, size, 5)]
        print("enum,{},,,{:.3f}".format(size, median_us(lambda: list(obj.items()), 30000)))


if __name__ == "__main__":
    if sys.version_info[:2] != (3, 7) or sys.maxsize <= 2 ** 32:
        raise SystemExit("Requires the matching CPython 3.7 x64 runtime.")
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    path = os.environ.get("SIMTURBO_NATIVE_PYD") or os.path.join(root, "dist", "simturbo_native_x64.pyd")
    loader = importlib.machinery.ExtensionFileLoader("simturbo_native_x64", os.path.abspath(path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    benchmark(mod)
