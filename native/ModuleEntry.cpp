#include <intrin.h>

#include <cstddef>
#include <cstdint>
#include <cstring>
#include <exception>
#include <new>
#include <span>
#include <thread>
#include <vector>

import BBXY.SimTurbo.CPythonAbi;
import BBXY.SimTurbo.SpatialKernel;
import BBXY.SimTurbo.FastCache;
import BBXY.SimTurbo.LotSpatialRegistry;
import BBXY.SimTurbo.PostureHeuristic;
import BBXY.SimTurbo.FastDispatch;
import BBXY.SimTurbo.FastGraphSearch;
import BBXY.SimTurbo.FastEvalKernel;
import BBXY.SimTurbo.FastAopPipeline;
import BBXY.SimTurbo.TimelineEngine;

namespace BBXY::SimTurbo
{
/**
 * @brief 纯 SSE2 运行时检测当前 CPU 与操作系统是否完整支持 MSVC /arch:AVX2 所需全部指令集（AVX2 + FMA + BMI1 + BMI2 + LZCNT + OSXSAVE(YMM)）。
 * @note 本文件不启用 /arch:AVX2，确保不支持 AVX2/BMI2/LZCNT 的旧 CPU 在模块导入时安全返回 RuntimeError 并回退至纯 Python 引擎，绝不触发 SIGILL 或静默算错。
 * @returns 完整支持返回 true。
 */
[[nodiscard]] inline auto HasRuntimeAvx2Support() noexcept -> bool
{
    int cpuInfo[4] {};
    __cpuid(cpuInfo, 0);
    if (cpuInfo[0] < 7)
        return false;

    __cpuid(cpuInfo, 1);
    const auto hasFma { (cpuInfo[2] & (1 << 12)) != 0 };
    const auto hasOsxsave { (cpuInfo[2] & (1 << 27)) != 0 };
    const auto hasAvx { (cpuInfo[2] & (1 << 28)) != 0 };
    if (!hasFma || !hasOsxsave || !hasAvx)
        return false;

    const auto xcr0 { _xgetbv(0) };
    if ((xcr0 & 0x6ULL) != 0x6ULL)
        return false;

    __cpuidex(cpuInfo, 7, 0);
    const auto hasBmi1 { (cpuInfo[1] & (1 << 3)) != 0 };
    const auto hasAvx2 { (cpuInfo[1] & (1 << 5)) != 0 };
    const auto hasBmi2 { (cpuInfo[1] & (1 << 8)) != 0 };
    if (!hasBmi1 || !hasAvx2 || !hasBmi2)
        return false;

    // 校验扩展叶 LZCNT（MSVC /arch:AVX2 为 std::bit_ceil 生成 lzcnt，不支持的旧 CPU 会按 bsr 静默算错！）
    __cpuid(cpuInfo, static_cast<int>(0x80000000U));
    if (static_cast<unsigned int>(cpuInfo[0]) < 0x80000001U)
        return false;
    __cpuid(cpuInfo, static_cast<int>(0x80000001U));
    return (cpuInfo[2] & (1 << 5)) != 0;
}

/**
 * @brief 检查 PEP 3118 缓冲格式字符串是否与期望单字符标量格式匹配（兼容 @/=/< 原生字节序前缀）。
 */
[[nodiscard]] inline auto IsScalarBufferFormat(RawPtr<const char> fmt, char expected) noexcept -> bool
{
    if (fmt == nullptr)
        return false;
    if (fmt[0] == '@' || fmt[0] == '=' || fmt[0] == '<')
        ++fmt;
    return fmt[0] == expected && fmt[1] == '\0';
}

/**
 * @brief 校验 PEP 3118 缓冲视图为严格一维 C 连续布局（拒绝 >=2D、间接 suboffsets 或非单位步长视图）。
 * @param v 已获取的 PyBuffer 视图。
 * @returns 严格满足 1D C 连续布局返回 true。
 */
[[nodiscard]] inline auto IsContiguous1DBuffer(const PyBuffer& v) noexcept -> bool
{
    if (v.len < 0 || v.itemSize <= 0 || v.ndim != 1 || v.subOffsets != nullptr)
        return false;
    // PEP 3118：0 或 1 元素缓冲无论 strides[0] 为何值均满足 C 连续，仅在元素数 > 1 时要求步长等于 itemSize
    if (v.len > v.itemSize && v.strides != nullptr && v.strides[0] != v.itemSize)
        return false;
    return true;
}

/**
 * @brief 从 Python array('d')/memoryview 或 list 安全读取 double 数组（优先零拷贝缓冲协议，未对齐 1D 缓冲自动安全 memcpy）。
 * @param pyObj 输入 Python 对象。
 * @param guard 若命中缓冲协议则由调用方持有的守卫。
 * @param fallback 若为 Python list 或未对齐缓冲则填充的后备向量。
 * @param outSpan 输出只读 span 视图。
 * @returns 成功返回 true；失败已设 Python 异常。
 */
[[nodiscard]] inline auto ExtractDoubleSpan(
    PyObjectPtr pyObj,
    PyBufferGuard& guard,
    std::vector<double>& fallback,
    std::span<const double>& outSpan
) -> bool
{
    if (guard.Acquire(pyObj, pyBufCContiguousFormat))
    {
        const auto& v { guard.View() };
        if (IsContiguous1DBuffer(v)
            && v.itemSize == static_cast<PySsize>(sizeof(double))
            && (v.len % static_cast<PySsize>(sizeof(double))) == 0
            && IsScalarBufferFormat(v.format, 'd'))
        {
            // CPython 3.7 空 array('d') 会将 view.buf 指向 1 字节对齐的 ""，len==0 时直接返回空 span
            if (v.len == 0)
            {
                outSpan = {};
                return true;
            }
            if (v.buf != nullptr)
            {
                const auto count { static_cast<std::size_t>(v.len) / sizeof(double) };
                if ((reinterpret_cast<std::uintptr_t>(v.buf) % alignof(double)) == 0)
                {
                    outSpan = { static_cast<RawPtr<const double>>(v.buf), count };
                    return true;
                }
                fallback.resize(count);
                std::memcpy(fallback.data(), v.buf, static_cast<std::size_t>(v.len));
                guard.Release();
                outSpan = fallback;
                return true;
            }
        }
        guard.Release();
        PyErr_SetString(PyExc_TypeError, "Expected 1D contiguous float64 buffer ('d') or list of floats.");
        return false;
    }
    PyErr_Clear();

    if (pyObj == nullptr || PyType_IsSubtype(pyObj->obType, &PyList_Type) == 0)
    {
        PyErr_SetString(PyExc_TypeError, "Expected float64 buffer ('d') or list of floats.");
        return false;
    }
    const auto n { PyList_Size(pyObj) };
    if (n < 0)
        return false;
    fallback.resize(static_cast<std::size_t>(n));
    for (PySsize i {}; i < n; ++i)
    {
        auto* item { PyList_GetItem(pyObj, i) };
        if (item == nullptr)
            return false;
        auto itemHold { PyRef::Borrow(item) };
        const auto val { PyFloat_AsDouble(itemHold.Get()) };
        if (val == -1.0 && PyErr_Occurred() != nullptr)
            return false;
        fallback[static_cast<std::size_t>(i)] = val;
    }
    outSpan = fallback;
    return true;
}

/**
 * @brief 从 Python bytearray/bytes/array('B') 或 list 提取 uint8 字节数组。
 * @param pyObj 输入 Python 对象。
 * @param guard 缓冲协议守卫。
 * @param fallback 后备向量。
 * @param outSpan 输出只读 span。
 * @returns 成功返回 true；失败已设 Python 异常。
 */
[[nodiscard]] inline auto ExtractByteSpan(
    PyObjectPtr pyObj,
    PyBufferGuard& guard,
    std::vector<std::uint8_t>& fallback,
    std::span<const std::uint8_t>& outSpan
) -> bool
{
    if (guard.Acquire(pyObj, pyBufCContiguousFormat))
    {
        const auto& v { guard.View() };
        const auto validFmt {
            v.format == nullptr || IsScalarBufferFormat(v.format, 'B') || IsScalarBufferFormat(v.format, 'b')
        };
        if (IsContiguous1DBuffer(v) && v.itemSize == 1 && validFmt)
        {
            if (v.len == 0)
            {
                outSpan = {};
                return true;
            }
            if (v.buf != nullptr)
            {
                outSpan = { static_cast<RawPtr<const std::uint8_t>>(v.buf), static_cast<std::size_t>(v.len) };
                return true;
            }
        }
        guard.Release();
        PyErr_SetString(PyExc_TypeError, "Expected 1D contiguous byte buffer ('B'/'b') or list of ints.");
        return false;
    }
    PyErr_Clear();

    if (pyObj == nullptr || PyType_IsSubtype(pyObj->obType, &PyList_Type) == 0)
    {
        PyErr_SetString(PyExc_TypeError, "Expected byte buffer or list of ints.");
        return false;
    }
    const auto n { PyList_Size(pyObj) };
    if (n < 0)
        return false;
    fallback.resize(static_cast<std::size_t>(n));
    for (PySsize i {}; i < n; ++i)
    {
        auto* item { PyList_GetItem(pyObj, i) };
        if (item == nullptr)
            return false;
        auto itemHold { PyRef::Borrow(item) };
        const auto val { PyLong_AsLongLong(itemHold.Get()) };
        if (val == -1 && PyErr_Occurred() != nullptr)
            return false;
        fallback[static_cast<std::size_t>(i)] = static_cast<std::uint8_t>(val & 0xFF);
    }
    outSpan = fallback;
    return true;
}

/**
 * @brief 从 Python array('Q') 或 list 提取 uint64 数组（完整支持 64 位无符号全范围 ID）。
 * @param pyObj 输入 Python 对象。
 * @param guard 缓冲协议守卫。
 * @param fallback 后备向量。
 * @param outSpan 输出只读 span。
 * @returns 成功返回 true；失败已设 Python 异常。
 */
[[nodiscard]] inline auto ExtractUint64Span(
    PyObjectPtr pyObj,
    PyBufferGuard& guard,
    std::vector<std::uint64_t>& fallback,
    std::span<const std::uint64_t>& outSpan
) -> bool
{
    if (guard.Acquire(pyObj, pyBufCContiguousFormat))
    {
        const auto& v { guard.View() };
        const auto validFmt { IsScalarBufferFormat(v.format, 'Q') || IsScalarBufferFormat(v.format, 'q') };
        if (IsContiguous1DBuffer(v)
            && v.itemSize == static_cast<PySsize>(sizeof(std::uint64_t))
            && (v.len % static_cast<PySsize>(sizeof(std::uint64_t))) == 0
            && validFmt)
        {
            if (v.len == 0)
            {
                outSpan = {};
                return true;
            }
            if (v.buf != nullptr)
            {
                const auto count { static_cast<std::size_t>(v.len) / sizeof(std::uint64_t) };
                if ((reinterpret_cast<std::uintptr_t>(v.buf) % alignof(std::uint64_t)) == 0)
                {
                    outSpan = { static_cast<RawPtr<const std::uint64_t>>(v.buf), count };
                    return true;
                }
                fallback.resize(count);
                std::memcpy(fallback.data(), v.buf, static_cast<std::size_t>(v.len));
                guard.Release();
                outSpan = fallback;
                return true;
            }
        }
        guard.Release();
        PyErr_SetString(PyExc_TypeError, "Expected 1D contiguous uint64 buffer ('Q'/'q') or list of ints.");
        return false;
    }
    PyErr_Clear();

    if (pyObj == nullptr || PyType_IsSubtype(pyObj->obType, &PyList_Type) == 0)
    {
        PyErr_SetString(PyExc_TypeError, "Expected uint64 buffer ('Q') or list of ints.");
        return false;
    }
    const auto n { PyList_Size(pyObj) };
    if (n < 0)
        return false;
    fallback.resize(static_cast<std::size_t>(n));
    for (PySsize i {}; i < n; ++i)
    {
        auto* item { PyList_GetItem(pyObj, i) };
        if (item == nullptr)
            return false;
        auto itemHold { PyRef::Borrow(item) };
        std::uint64_t val {};
        if (!TryExtractUint64(itemHold.Get(), val))
        {
            if (PyErr_Occurred() == nullptr)
                PyErr_SetString(PyExc_TypeError, "Expected integer element in uint64 list.");
            return false;
        }
        fallback[static_cast<std::size_t>(i)] = val;
    }
    outSpan = fallback;
    return true;
}

/**
 * @brief Python 接口：返回原生扩展构建信息与硬件并发数。
 * @returns (versionStr, featuresStr, hwThreads) 元组。
 */
[[nodiscard]] auto PyGetBuildInfo(PyObjectPtr, PyObjectPtr) noexcept -> PyObjectPtr
{
    const auto hw { static_cast<long long>(std::thread::hardware_concurrency()) };
    return Py_BuildValue("(ssL)", "1.0.1", "BBXY-C++23/AVX2/GIL-Free/SoA/AStar/Graph/Eval/Curve/AOP/Pacing/Watchdog", hw);
}

/**
 * @brief Python 接口：AVX2 + 释 GIL 广播空间批量筛查。
 * @param args (objX, objZ, objIsSim, bcX, bcZ, bcRadSq, bcFlags)
 * @returns (hitObjIdxList, hitBcIdxList, skippedCount)
 */
[[nodiscard]] auto PyFilterBroadcasterBatch(PyObjectPtr, PyObjectPtr args) noexcept -> PyObjectPtr
{
    try
    {
        PyObjectPtr objXObj {};
        PyObjectPtr objZObj {};
        PyObjectPtr objSimObj {};
        PyObjectPtr bcXObj {};
        PyObjectPtr bcZObj {};
        PyObjectPtr bcRadObj {};
        PyObjectPtr bcFlagsObj {};

        if (PyArg_ParseTuple(args, "OOOOOOO", &objXObj, &objZObj, &objSimObj, &bcXObj, &bcZObj, &bcRadObj, &bcFlagsObj) == 0)
            return nullptr;

        PyBufferGuard gObjX {};
        PyBufferGuard gObjZ {};
        PyBufferGuard gObjSim {};
        PyBufferGuard gBcX {};
        PyBufferGuard gBcZ {};
        PyBufferGuard gBcRad {};
        PyBufferGuard gBcFlags {};

        std::vector<double> fObjX {};
        std::vector<double> fObjZ {};
        std::vector<std::uint8_t> fObjSim {};
        std::vector<double> fBcX {};
        std::vector<double> fBcZ {};
        std::vector<double> fBcRad {};
        std::vector<std::uint8_t> fBcFlags {};

        BroadcasterBatchView view {};
        if (!ExtractDoubleSpan(objXObj, gObjX, fObjX, view.objX)
            || !ExtractDoubleSpan(objZObj, gObjZ, fObjZ, view.objZ)
            || !ExtractByteSpan(objSimObj, gObjSim, fObjSim, view.objIsSim)
            || !ExtractDoubleSpan(bcXObj, gBcX, fBcX, view.bcX)
            || !ExtractDoubleSpan(bcZObj, gBcZ, fBcZ, view.bcZ)
            || !ExtractDoubleSpan(bcRadObj, gBcRad, fBcRad, view.bcRadSq)
            || !ExtractByteSpan(bcFlagsObj, gBcFlags, fBcFlags, view.bcFlags))
        {
            return nullptr;
        }

        if (view.objX.size() != view.objZ.size() || view.objX.size() != view.objIsSim.size()
            || view.bcX.size() != view.bcZ.size() || view.bcX.size() != view.bcRadSq.size()
            || view.bcX.size() != view.bcFlags.size())
        {
            PyErr_SetString(PyExc_ValueError, "Mismatched SoA array lengths in filter_broadcaster_batch.");
            return nullptr;
        }

        BroadcasterFilterResult res {};
        {
            GilReleaseGuard gilFree {};
            res = FilterBroadcasterBatch(view);
        }

        // 逐个分配并填满两个列表（PyLong 非 GC 对象），杜绝 <NULL> 列表槽位跨越下一 GC 容器分配窗口
        const auto hitCount { static_cast<PySsize>(res.hits.size()) };
        auto hitObjs { PyRef::Adopt(PyList_New(hitCount)) };
        if (!hitObjs)
            return nullptr;
        // 同一物体的命中已连续排列。共享不可变的 Python 下标，避免为每对命中分配整数。
        for (PySsize i {}; i < hitCount;)
        {
            const auto index { res.hits[static_cast<std::size_t>(i)].objIndex };
            auto value { PyRef::Adopt(PyLong_FromLongLong(static_cast<long long>(index))) };
            if (!value)
                return nullptr;
            do
            {
                PyList_SetItem(hitObjs.Get(), i, PyRef::Borrow(value.Get()).Release());
                ++i;
            }
            while (i < hitCount && res.hits[static_cast<std::size_t>(i)].objIndex == index);
        }

        auto hitBcs { PyRef::Adopt(PyList_New(hitCount)) };
        if (!hitBcs)
            return nullptr;
        for (PySsize i {}; i < hitCount; ++i)
        {
            auto bVal { PyRef::Adopt(PyLong_FromLongLong(static_cast<long long>(res.hits[static_cast<std::size_t>(i)].bcIndex))) };
            if (!bVal)
                return nullptr;
            PyList_SetItem(hitBcs.Get(), i, bVal.Release());
        }

        auto skipVal { PyRef::Adopt(PyLong_FromLongLong(static_cast<long long>(res.skippedPairs))) };
        auto outTuple { PyRef::Adopt(PyTuple_New(3)) };
        if (!skipVal || !outTuple)
            return nullptr;
        PyTuple_SetItem(outTuple.Get(), 0, hitObjs.Release());
        PyTuple_SetItem(outTuple.Get(), 1, hitBcs.Release());
        PyTuple_SetItem(outTuple.Get(), 2, skipVal.Release());
        return outTuple.Release();
    }
    catch (const std::bad_alloc&)
    {
        return PyErr_NoMemory();
    }
    catch (const std::exception& ex)
    {
        PyErr_SetString(PyExc_RuntimeError, ex.what());
        return nullptr;
    }
}

/**
 * @brief Python 接口：AVX2 + O(n) nth_element 同款家具空间 Top-K 剪枝。
 * @param args (bucketIds, objX, objZ, simX, simZ, topK)
 * @returns (keptIndexList, prunedCount)
 */
[[nodiscard]] auto PyPruneTopKBuckets(PyObjectPtr, PyObjectPtr args) noexcept -> PyObjectPtr
{
    try
    {
        PyObjectPtr bucketObj {};
        PyObjectPtr objXObj {};
        PyObjectPtr objZObj {};
        double simX {};
        double simZ {};
        long long topKRaw {};

        if (PyArg_ParseTuple(args, "OOOddL", &bucketObj, &objXObj, &objZObj, &simX, &simZ, &topKRaw) == 0)
            return nullptr;

        if (topKRaw <= 0)
        {
            PyErr_SetString(PyExc_ValueError, "topK must be positive.");
            return nullptr;
        }

        PyBufferGuard gBuckets {};
        PyBufferGuard gX {};
        PyBufferGuard gZ {};
        std::vector<std::uint64_t> fBuckets {};
        std::vector<double> fX {};
        std::vector<double> fZ {};
        std::span<const std::uint64_t> bucketSpan {};
        std::span<const double> xSpan {};
        std::span<const double> zSpan {};

        if (!ExtractUint64Span(bucketObj, gBuckets, fBuckets, bucketSpan)
            || !ExtractDoubleSpan(objXObj, gX, fX, xSpan)
            || !ExtractDoubleSpan(objZObj, gZ, fZ, zSpan))
        {
            return nullptr;
        }

        if (bucketSpan.size() != xSpan.size() || bucketSpan.size() != zSpan.size())
        {
            PyErr_SetString(PyExc_ValueError, "Mismatched input lengths in prune_top_k_buckets.");
            return nullptr;
        }

        PruneTopKResult res {};
        {
            GilReleaseGuard gilFree {};
            res = SelectTopKIndicesByBucket(bucketSpan, xSpan, zSpan, simX, simZ, static_cast<std::size_t>(topKRaw));
        }

        const auto keptCount { static_cast<PySsize>(res.keptIndices.size()) };
        auto keptList { PyRef::Adopt(PyList_New(keptCount)) };
        if (!keptList)
            return nullptr;
        for (PySsize i {}; i < keptCount; ++i)
        {
            auto idxVal { PyRef::Adopt(PyLong_FromLongLong(static_cast<long long>(res.keptIndices[static_cast<std::size_t>(i)]))) };
            if (!idxVal)
                return nullptr;
            PyList_SetItem(keptList.Get(), i, idxVal.Release());
        }

        auto prunedVal { PyRef::Adopt(PyLong_FromLongLong(static_cast<long long>(res.prunedCount))) };
        auto outTuple { PyRef::Adopt(PyTuple_New(2)) };
        if (!prunedVal || !outTuple)
            return nullptr;
        PyTuple_SetItem(outTuple.Get(), 0, keptList.Release());
        PyTuple_SetItem(outTuple.Get(), 1, prunedVal.Release());
        return outTuple.Release();
    }
    catch (const std::bad_alloc&)
    {
        return PyErr_NoMemory();
    }
    catch (const std::exception& ex)
    {
        PyErr_SetString(PyExc_RuntimeError, ex.what());
        return nullptr;
    }
}

/**
 * @brief Python 接口：创建原生 C++ @cached_test 包装描述符。
 * @param args (origFn, cachesModule)
 * @returns FastCachedTest 实例。
 */
[[nodiscard]] auto PyMakeFastCachedTest(PyObjectPtr, PyObjectPtr args) noexcept -> PyObjectPtr
{
    PyObjectPtr origFn {};
    PyObjectPtr cachesMod {};
    if (PyArg_ParseTuple(args, "OO", &origFn, &cachesMod) == 0)
        return nullptr;
    return CreateFastCachedTest(origFn, cachesMod);
}

/**
 * @brief Python 接口：创建原生 C++ 普通 @cached 包装描述符（支持 maxSize 与自定义 keyFn）。
 * @param args (origFn, cachesModule[, maxSize=0[, keyFn=None]])
 * @returns FastCached 实例。
 */
[[nodiscard]] auto PyMakeFastCached(PyObjectPtr, PyObjectPtr args) noexcept -> PyObjectPtr
{
    PyObjectPtr origFn {};
    PyObjectPtr cachesMod {};
    long long maxSize { 0 };
    PyObjectPtr keyFn { nullptr };
    if (PyArg_ParseTuple(args, "OO|LO", &origFn, &cachesMod, &maxSize, &keyFn) == 0)
        return nullptr;
    return CreateFastCached(origFn, cachesMod, static_cast<PySsize>(maxSize), keyFn);
}

/**
 * @brief Python 接口：创建零切片、零生成器的 CallableTestList.__call__ 原生描述符。
 * @returns FastCallableTestListCall 描述符对象。
 */
[[nodiscard]] auto PyMakeFastCallableTestListCall(PyObjectPtr, PyObjectPtr) noexcept -> PyObjectPtr
{
    return CreateFastCallableTestListDescr();
}

/**
 * @brief Python 接口：创建原生 C++23 enumdict.items() 描述符。
 * @returns FastEnumDictItems 描述符对象。
 */
[[nodiscard]] auto PyMakeFastEnumDictItems(PyObjectPtr, PyObjectPtr) noexcept -> PyObjectPtr
{
    return CreateFastEnumDictItemsDescr();
}

/**
 * @brief Python 接口：创建单跳零帧属性描述符（如 Sim.sim_info）。
 * @param args (attrNameStr, origGetterOrNone, origSetterOrNone)
 * @returns FastAttrProperty 描述符对象。
 */
[[nodiscard]] auto PyMakeFastAttrProperty(PyObjectPtr, PyObjectPtr args) noexcept -> PyObjectPtr
{
    RawPtr<const char> attrName {};
    PyObjectPtr origGetter { nullptr };
    PyObjectPtr origSetter { nullptr };
    if (PyArg_ParseTuple(args, "s|OO", &attrName, &origGetter, &origSetter) == 0)
        return nullptr;
    return CreateFastAttrProperty(attrName, origGetter, origSetter);
}

/**
 * @brief Python 接口：创建两跳零帧直通描述符（如 HasSimInfoBasicMixin.species）。
 * @param args (attr1Str, attr2Str, origGetter)
 * @returns FastChainedAttrDescr 描述符对象。
 */
[[nodiscard]] auto PyMakeFastChainedAttrDescr(PyObjectPtr, PyObjectPtr args) noexcept -> PyObjectPtr
{
    RawPtr<const char> attr1 {};
    RawPtr<const char> attr2 {};
    PyObjectPtr origGetter { nullptr };
    if (PyArg_ParseTuple(args, "ss|O", &attr1, &attr2, &origGetter) == 0)
        return nullptr;
    return CreateFastChainedAttrDescr(attr1, attr2, origGetter);
}

/**
 * @brief Python 接口：创建 256 槽 O(1) 枚举直映 getter（供 SimInfoBaseWrapper.age._get 使用）。
 * @param args (enumCls, baseAttrStr, fieldAttrStr, origGetter)
 * @returns FastBaseEnumGetter 可调用对象。
 */
[[nodiscard]] auto PyMakeFastBaseEnumGetter(PyObjectPtr, PyObjectPtr args) noexcept -> PyObjectPtr
{
    PyObjectPtr enumCls {};
    RawPtr<const char> baseAttr {};
    RawPtr<const char> fieldAttr {};
    PyObjectPtr origGetter { nullptr };
    if (PyArg_ParseTuple(args, "Oss|O", &enumCls, &baseAttr, &fieldAttr, &origGetter) == 0)
        return nullptr;
    return CreateFastBaseEnumGetter(enumCls, baseAttr, fieldAttr, origGetter);
}

/**
 * @brief Python 接口：创建三跳 O(1) 枚举直映描述符（供 HasSimInfoBasicMixin.age 使用）。
 * @param args (simInfoAttrStr, baseAttrStr, fieldAttrStr, enumCls, origGetter)
 * @returns FastSimEnumDescr 描述符对象。
 */
[[nodiscard]] auto PyMakeFastSimEnumDescr(PyObjectPtr, PyObjectPtr args) noexcept -> PyObjectPtr
{
    RawPtr<const char> simInfoAttr {};
    RawPtr<const char> baseAttr {};
    RawPtr<const char> fieldAttr {};
    PyObjectPtr enumCls {};
    PyObjectPtr origGetter { nullptr };
    if (PyArg_ParseTuple(args, "sssO|O", &simInfoAttr, &baseAttr, &fieldAttr, &enumCls, &origGetter) == 0)
        return nullptr;
    return CreateFastSimEnumDescr(simInfoAttr, baseAttr, fieldAttr, enumCls, origGetter);
}

/**
 * @brief Python 接口：创建原生 C++23 CompoundTestList.run_tests 描述符。
 * @param args (testResultTrue, testResultCls, origRunTests)
 * @returns FastCompoundTestListRun 描述符对象。
 */
[[nodiscard]] auto PyMakeFastCompoundTestListRun(PyObjectPtr, PyObjectPtr args) noexcept -> PyObjectPtr
{
    PyObjectPtr trTrue {};
    PyObjectPtr trCls {};
    PyObjectPtr origFn {};
    if (PyArg_ParseTuple(args, "OOO", &trTrue, &trCls, &origFn) == 0)
        return nullptr;
    return CreateFastCompoundTestListRunDescr(trTrue, trCls, origFn);
}

/**
 * @brief Python 接口：零封送常驻 SoA 自主候选家具空间 Top-K 剪枝。
 * @param args (candidatesList, simObj, preferredIdsSetOrNone, topK)
 * @returns (keptList, prunedCount)
 */
[[nodiscard]] auto PyPruneCandidatesDirect(PyObjectPtr, PyObjectPtr args) noexcept -> PyObjectPtr
{
    try
    {
        PyObjectPtr candidatesList {};
        PyObjectPtr simObj {};
        PyObjectPtr preferredIds {};
        long long topKRaw {};
        if (PyArg_ParseTuple(args, "OOOL", &candidatesList, &simObj, &preferredIds, &topKRaw) == 0)
            return nullptr;
        if (topKRaw <= 0)
        {
            PyErr_SetString(PyExc_ValueError, "topK must be positive.");
            return nullptr;
        }
        return LotSpatialRegistry::Instance().PruneCandidatesDirect(
            candidatesList, simObj, preferredIds, static_cast<std::size_t>(topKRaw)
        );
    }
    catch (const std::bad_alloc&)
    {
        return PyErr_NoMemory();
    }
    catch (const std::exception& ex)
    {
        PyErr_SetString(PyExc_RuntimeError, ex.what());
        return nullptr;
    }
}

/**
 * @brief Python 接口：标记单个对象在常驻 SoA 缓存中为脏。
 * @param args (obj,)
 */
[[nodiscard]] auto PyMarkObjectDirty(PyObjectPtr, PyObjectPtr args) noexcept -> PyObjectPtr
{
    try
    {
        PyObjectPtr obj {};
        if (PyArg_ParseTuple(args, "O", &obj) == 0)
            return nullptr;
        LotSpatialRegistry::Instance().MarkDirty(obj);
        return ReturnPyNone();
    }
    catch (const std::bad_alloc&)
    {
        return PyErr_NoMemory();
    }
    catch (const std::exception& ex)
    {
        PyErr_SetString(PyExc_RuntimeError, ex.what());
        return nullptr;
    }
}

/**
 * @brief Python 接口：物体销毁时从常驻 SoA 缓存回收槽位。
 * @param args (obj,)
 */
[[nodiscard]] auto PyRemoveObject(PyObjectPtr, PyObjectPtr args) noexcept -> PyObjectPtr
{
    try
    {
        PyObjectPtr obj {};
        if (PyArg_ParseTuple(args, "O", &obj) == 0)
            return nullptr;
        LotSpatialRegistry::Instance().Remove(obj);
        return ReturnPyNone();
    }
    catch (const std::bad_alloc&)
    {
        return PyErr_NoMemory();
    }
    catch (const std::exception& ex)
    {
        PyErr_SetString(PyExc_RuntimeError, ex.what());
        return nullptr;
    }
}

/**
 * @brief Python 接口：清空常驻 SoA 地段空间缓存（切图或关闭 L2 时调用）。
 */
[[nodiscard]] auto PyClearSpatialRegistry(PyObjectPtr, PyObjectPtr) noexcept -> PyObjectPtr
{
    try
    {
        LotSpatialRegistry::Instance().Clear();
        return ReturnPyNone();
    }
    catch (const std::bad_alloc&)
    {
        return PyErr_NoMemory();
    }
    catch (const std::exception& ex)
    {
        PyErr_SetString(PyExc_RuntimeError, ex.what());
        return nullptr;
    }
}

/**
 * @brief Python 接口：读取常驻 SoA 缓存统计 (activeSlots, hits, refreshes, dirtyMarks)。
 */
[[nodiscard]] auto PyGetSpatialRegistryStats(PyObjectPtr, PyObjectPtr) noexcept -> PyObjectPtr
{
    try
    {
        const auto st { LotSpatialRegistry::Instance().GetStats() };
        return Py_BuildValue(
            "(KKKK)",
            static_cast<unsigned long long>(st.activeSlots),
            static_cast<unsigned long long>(st.cacheHits),
            static_cast<unsigned long long>(st.cacheRefreshes),
            static_cast<unsigned long long>(st.dirtyMarks)
        );
    }
    catch (const std::bad_alloc&)
    {
        return PyErr_NoMemory();
    }
    catch (const std::exception& ex)
    {
        PyErr_SetString(PyExc_RuntimeError, ex.what());
        return nullptr;
    }
}

/**
 * @brief Python 接口：AVX2 + 释 GIL 两组三维（XZ+楼层）点集最小可采纳欧氏距离下界。
 * @param args (srcX, srcZ, srcLvl, dstX, dstZ, dstLvl[, floorPenalty=3.0])
 * @returns 最小距离下界（float）。
 */
[[nodiscard]] auto PyMinEuclideanDistancePoints(PyObjectPtr, PyObjectPtr args) noexcept -> PyObjectPtr
{
    try
    {
        PyObjectPtr srcXObj {};
        PyObjectPtr srcZObj {};
        PyObjectPtr srcLvlObj {};
        PyObjectPtr dstXObj {};
        PyObjectPtr dstZObj {};
        PyObjectPtr dstLvlObj {};
        double floorPenalty { 3.0 };

        if (PyArg_ParseTuple(args, "OOOOOO|d", &srcXObj, &srcZObj, &srcLvlObj, &dstXObj, &dstZObj, &dstLvlObj, &floorPenalty) == 0)
            return nullptr;

        PyBufferGuard gSx {};
        PyBufferGuard gSz {};
        PyBufferGuard gSl {};
        PyBufferGuard gDx {};
        PyBufferGuard gDz {};
        PyBufferGuard gDl {};

        std::vector<double> fSx {};
        std::vector<double> fSz {};
        std::vector<double> fSl {};
        std::vector<double> fDx {};
        std::vector<double> fDz {};
        std::vector<double> fDl {};

        PointSoAView src {};
        PointSoAView dst {};
        if (!ExtractDoubleSpan(srcXObj, gSx, fSx, src.x)
            || !ExtractDoubleSpan(srcZObj, gSz, fSz, src.z)
            || !ExtractDoubleSpan(srcLvlObj, gSl, fSl, src.lvl)
            || !ExtractDoubleSpan(dstXObj, gDx, fDx, dst.x)
            || !ExtractDoubleSpan(dstZObj, gDz, fDz, dst.z)
            || !ExtractDoubleSpan(dstLvlObj, gDl, fDl, dst.lvl))
        {
            return nullptr;
        }

        if (src.x.size() != src.z.size() || src.x.size() != src.lvl.size()
            || dst.x.size() != dst.z.size() || dst.x.size() != dst.lvl.size())
        {
            PyErr_SetString(PyExc_ValueError, "Mismatched point coordinate lengths in min_euclidean_distance_points.");
            return nullptr;
        }

        double result {};
        {
            GilReleaseGuard gilFree {};
            result = MinEuclideanPointSetDistance(src, dst, floorPenalty);
        }
        return PyFloat_FromDouble(result);
    }
    catch (const std::bad_alloc&)
    {
        return PyErr_NoMemory();
    }
    catch (const std::exception& ex)
    {
        PyErr_SetString(PyExc_RuntimeError, ex.what());
        return nullptr;
    }
}

/**
 * @brief Python 接口：零封送 C++23 AVX2 右向 PostureGraph A* 批量启发预计算。
 * @param args (nodesList, outDict, destTargetsSet, simX, simZ, simLvl, viaMode, viaX1, viaZ1, viaLvl1, viaX2, viaZ2, viaLvl2, isPutInInventory, interactionSim, pathLeftLast, mobileNodeType, costStandard, floorPenalty)
 * @returns 成功写入 outDict 的节点总数（int）。
 */
[[nodiscard]] auto PyComputePostureHeuristicsBatch(PyObjectPtr, PyObjectPtr args) noexcept -> PyObjectPtr
{
    try
    {
        PyObjectPtr nodesList {};
        PyObjectPtr outDict {};
        PyObjectPtr destTargetsSet {};
        RightBatchParams params {};
        int isPutInInvInt {};
        PyObjectPtr interactionSim {};
        PyObjectPtr pathLeftLast {};
        PyObjectPtr mobileNodeType {};

        if (PyArg_ParseTuple(
                args,
                "OOOdddiddddddiOOOdd",
                &nodesList,
                &outDict,
                &destTargetsSet,
                &params.simX,
                &params.simZ,
                &params.simLvl,
                &params.viaMode,
                &params.viaX1,
                &params.viaZ1,
                &params.viaLvl1,
                &params.viaX2,
                &params.viaZ2,
                &params.viaLvl2,
                &isPutInInvInt,
                &interactionSim,
                &pathLeftLast,
                &mobileNodeType,
                &params.costStandard,
                &params.floorPenalty
            ) == 0)
        {
            return nullptr;
        }
        params.isPutInInventory = (isPutInInvInt != 0);

        const auto written {
            ComputePostureHeuristicsBatchDirect(
                nodesList,
                outDict,
                destTargetsSet,
                interactionSim,
                pathLeftLast,
                mobileNodeType,
                params
            )
        };
        if (written < 0)
            return nullptr;
        return PyLong_FromLongLong(static_cast<long long>(written));
    }
    catch (const std::bad_alloc&)
    {
        return PyErr_NoMemory();
    }
    catch (const std::exception& ex)
    {
        PyErr_SetString(PyExc_RuntimeError, ex.what());
        return nullptr;
    }
}

/**
 * @brief Python 接口：构造 C++23 原生 A* / Dijkstra 最短路径搜索迭代器。
 * @param args (sources, is_dest_fn, get_neighbors_fn, cost_fn, heuristic_fn, max_iterations, path_cls)
 * @returns FastShortestPathIter 实例。
 */
[[nodiscard]] auto PyFastShortestPathGen(PyObjectPtr, PyObjectPtr args) noexcept -> PyObjectPtr
{
    try
    {
        PyObjectPtr sources {};
        PyObjectPtr isDestFn {};
        PyObjectPtr getNeighborsFn {};
        PyObjectPtr costFn {};
        PyObjectPtr heuristicFn {};
        long long maxIterations { 100000 };
        PyObjectPtr pathCls {};

        if (PyArg_ParseTuple(args, "OOOOOLO", &sources, &isDestFn, &getNeighborsFn, &costFn, &heuristicFn, &maxIterations, &pathCls) == 0)
            return nullptr;

        return CreateFastShortestPathIter(sources, isDestFn, getNeighborsFn, costFn, heuristicFn, maxIterations, pathCls);
    }
    catch (const std::bad_alloc&)
    {
        return PyErr_NoMemory();
    }
    catch (const std::exception& ex)
    {
        PyErr_SetString(PyExc_RuntimeError, ex.what());
        return nullptr;
    }
}

/**
 * @brief Python 接口：构造 Resolver._get_participants_base / get_particpants_shared O(1) 原生守卫。
 * @param args (resolver_participant, shared_types_set, orig_shared_fn, is_static_mode)
 */
[[nodiscard]] auto PyMakeFastSharedParticipants(PyObjectPtr, PyObjectPtr args) noexcept -> PyObjectPtr
{
    PyObjectPtr resPart {};
    PyObjectPtr sharedSet {};
    PyObjectPtr origFn {};
    int isStaticInt {};
    if (PyArg_ParseTuple(args, "OOOi", &resPart, &sharedSet, &origFn, &isStaticInt) == 0)
        return nullptr;
    return CreateFastSharedParticipants(resPart, sharedSet, origFn, isStaticInt != 0);
}

/**
 * @brief Python 接口：构造 DoubleObjectResolver.get_participants 零帧原生评估器。
 * @param args (resolver_participant, from_event_data, source_set, target_set, orig_fn)
 */
[[nodiscard]] auto PyMakeFastDoubleObjGetPart(PyObjectPtr, PyObjectPtr args) noexcept -> PyObjectPtr
{
    PyObjectPtr resPart {};
    PyObjectPtr fromEv {};
    PyObjectPtr srcSet {};
    PyObjectPtr tgtSet {};
    PyObjectPtr origFn {};
    if (PyArg_ParseTuple(args, "OOOOO", &resPart, &fromEv, &srcSet, &tgtSet, &origFn) == 0)
        return nullptr;
    return CreateFastDoubleObjGetPart(resPart, fromEv, srcSet, tgtSet, origFn);
}

/**
 * @brief Python 接口：构造 Resolver.__call__ 原生评估器（含 DoubleObjectResolver 内联直通）。
 * @param args (resolver_mod_dict, single_types_set, orig_call_fn, double_obj_cls, resolver_participant, from_event_data, source_set, target_set)
 */
[[nodiscard]] auto PyMakeFastResolverCall(PyObjectPtr, PyObjectPtr args) noexcept -> PyObjectPtr
{
    PyObjectPtr modDict {};
    PyObjectPtr singleSet {};
    PyObjectPtr origCall {};
    PyObjectPtr dblCls {};
    PyObjectPtr resPart {};
    PyObjectPtr fromEv {};
    PyObjectPtr srcSet {};
    PyObjectPtr tgtSet {};
    if (PyArg_ParseTuple(args, "OOOOOOOO", &modDict, &singleSet, &origCall, &dblCls, &resPart, &fromEv, &srcSet, &tgtSet) == 0)
        return nullptr;
    return CreateFastResolverCall(modDict, singleSet, origCall, dblCls, resPart, fromEv, srcSet, tgtSet);
}

/**
 * @brief Python 接口：构造 TestSetInstance.__new__ 零帧原生短路器。
 * @param args (test_result_cls, test_result_true, orig_new_fn)
 */
[[nodiscard]] auto PyMakeFastTestSetNew(PyObjectPtr, PyObjectPtr args) noexcept -> PyObjectPtr
{
    PyObjectPtr trCls {};
    PyObjectPtr trTrue {};
    PyObjectPtr origNew {};
    if (PyArg_ParseTuple(args, "OOO", &trCls, &trTrue, &origNew) == 0)
        return nullptr;
    return CreateFastTestSetNew(trCls, trTrue, origNew);
}

/**
 * @brief Python 接口：构造零帧 frozenset 类属性描述符（如 Interaction.commodity_flags）。
 * @param args (attr_name_str,)
 */
[[nodiscard]] auto PyMakeFastFrozensetClassProp(PyObjectPtr, PyObjectPtr args) noexcept -> PyObjectPtr
{
    PyObjectPtr attrName {};
    if (PyArg_ParseTuple(args, "O", &attrName) == 0)
        return nullptr;
    return CreateFastFrozensetClassProp(attrName);
}

/**
 * @brief Python 接口：构造 sims4.utils.classproperty.__get__ 零帧原生替换器。
 */
[[nodiscard]] auto PyMakeFastClassPropertyGet(PyObjectPtr, PyObjectPtr) noexcept -> PyObjectPtr
{
    return CreateFastClassPropertyGet();
}

/**
 * @brief Python 接口：构造 Interaction.is_affordance_available 零帧类方法描述符。
 * @param args (orig_fn,)
 */
[[nodiscard]] auto PyMakeFastIsAffordanceAvail(PyObjectPtr, PyObjectPtr args) noexcept -> PyObjectPtr
{
    PyObjectPtr origFn {};
    if (PyArg_ParseTuple(args, "O", &origFn) == 0)
        return nullptr;
    return CreateFastIsAffordanceAvail(origFn);
}

/**
 * @brief Python 接口：构造 Definition.has_build_buy_tag 零集合分配原生描述符。
 */
[[nodiscard]] auto PyMakeFastHasBuildBuyTag(PyObjectPtr, PyObjectPtr) noexcept -> PyObjectPtr
{
    return CreateFastHasBuildBuyTag();
}

/**
 * @brief Python 接口：构造 sims4.math.LinearCurve.get 纯双精度原生插值器。
 * @param args (orig_get_fn,)
 */
[[nodiscard]] auto PyMakeFastLinearCurveGet(PyObjectPtr, PyObjectPtr args) noexcept -> PyObjectPtr
{
    PyObjectPtr origFn {};
    if (PyArg_ParseTuple(args, "O", &origFn) == 0)
        return nullptr;
    return CreateFastLinearCurveGet(origFn);
}

/**
 * @brief Python 接口：构造 _SuperInteractionAutonomy._satisfies_active_desire 零分配交集判定器。
 */
[[nodiscard]] auto PyMakeFastSatisfiesDesire(PyObjectPtr, PyObjectPtr) noexcept -> PyObjectPtr
{
    return CreateFastSatisfiesDesire();
}

/**
 * @brief Python 接口：构造 EventManagerService._process_test_event 零监听快路径描述符。
 * @param args (orig_fn,)
 */
[[nodiscard]] auto PyMakeFastEventProcessTest(PyObjectPtr, PyObjectPtr args) noexcept -> PyObjectPtr
{
    PyObjectPtr origFn {};
    if (PyArg_ParseTuple(args, "O", &origFn) == 0)
        return nullptr;
    return CreateFastEventProcessTest(origFn);
}

/**
 * @brief Python 接口：构造 4.0 SuperInteraction.potential_interactions 零生成器原生描述符。
 * @param args (aop_type, source_autonomy, orig_pot_fn[, orig_gen_aop_fn, fast_base_ref, orig_aop_init, orig_can_rally_fn, ctx_sim_prop])
 */
[[nodiscard]] auto PyMakeFastPotentialInteractions(PyObjectPtr, PyObjectPtr args) noexcept -> PyObjectPtr
{
    PyObjectPtr aopTypeObj {};
    PyObjectPtr sourceAutonomy {};
    PyObjectPtr origPotFn {};
    PyObjectPtr origGenAopFn { nullptr };
    PyObjectPtr fastBaseRef { nullptr };
    PyObjectPtr origAopInit { nullptr };
    PyObjectPtr origCanRallyFn { nullptr };
    PyObjectPtr ctxSimProp { nullptr };
    if (PyArg_ParseTuple(args, "OOO|OOOOO", &aopTypeObj, &sourceAutonomy, &origPotFn, &origGenAopFn, &fastBaseRef, &origAopInit, &origCanRallyFn, &ctxSimProp) == 0)
        return nullptr;
    if (!IsPyTypeObject(aopTypeObj))
    {
        PyErr_SetString(PyExc_TypeError, "aop_type must be a Python type object.");
        return nullptr;
    }
    return CreateFastPotentialInter(
        reinterpret_cast<PyTypePtr>(aopTypeObj),
        sourceAutonomy,
        origPotFn,
        origGenAopFn,
        fastBaseRef,
        origAopInit,
        origCanRallyFn,
        ctxSimProp
    );
}

/**
 * @brief Python 接口：构造 4.0 ScriptObject.super_affordances flexmethod 语义原生描述符。
 * @param args (orig_fn[, expected_is_avail_fn])
 */
[[nodiscard]] auto PyMakeFastSuperAffordances(PyObjectPtr, PyObjectPtr args) noexcept -> PyObjectPtr
{
    PyObjectPtr origFn {};
    PyObjectPtr expectedAvailFn { nullptr };
    if (PyArg_ParseTuple(args, "O|O", &origFn, &expectedAvailFn) == 0)
        return nullptr;
    return CreateFastSuperAffordances(origFn, expectedAvailFn);
}

/**
 * @brief Python 接口：统一分配下一个 1..65535 AOP ID（供替换 AffordanceObjectPair.get_next_aop_id）。
 */
[[nodiscard]] auto PyNextAopId(PyObjectPtr, PyObjectPtr) noexcept -> PyObjectPtr
{
    return NextAopIdPy();
}

/**
 * @brief Python 接口：将原生 AOP ID 计数器同步为指定起始值。
 * @param args (next_val,)
 */
[[nodiscard]] auto PySyncAopIdCounter(PyObjectPtr, PyObjectPtr args) noexcept -> PyObjectPtr
{
    unsigned long long nextVal {};
    if (PyArg_ParseTuple(args, "K", &nextVal) == 0)
        return nullptr;
    const auto wrapped { (nextVal == 0ULL) ? 1U : static_cast<std::uint32_t>(((nextVal - 1ULL) % 65535ULL) + 1ULL) };
    SyncAopIdCounter(wrapped);
    return ReturnPyNone();
}

/**
 * @brief Python 接口：读取当前原生 AOP ID 计数器值（用于停用还原回写）。
 */
[[nodiscard]] auto PyGetAopIdCounter(PyObjectPtr, PyObjectPtr) noexcept -> PyObjectPtr
{
    return PyLong_FromLongLong(static_cast<long long>(GetAopIdCounter()));
}

/**
 * @brief Python 接口：构造 4.0 不可变双参纯函数记忆化描述符（如 PostureManifestEntry.intersect）。
 * @param args (orig_fn[, max_size=8192])
 */
[[nodiscard]] auto PyMakeFastPairMemo(PyObjectPtr, PyObjectPtr args) noexcept -> PyObjectPtr
{
    PyObjectPtr origFn {};
    long long maxSize { 8192 };
    if (PyArg_ParseTuple(args, "O|L", &origFn, &maxSize) == 0)
        return nullptr;
    return CreateFastPairMemo(origFn, static_cast<PySsize>(maxSize));
}

/**
 * @brief Python 接口：清空 4.0 FastAopPipeline 静态缓存。
 */
[[nodiscard]] auto PyClearAopPipelineCaches(PyObjectPtr, PyObjectPtr) noexcept -> PyObjectPtr
{
    ClearAopPipelineCaches();
    return ReturnPyNone();
}

/**
 * @brief Python 接口：返回高精度单调硬件时钟毫秒值（QueryPerformanceCounter）。
 */
[[nodiscard]] auto PyPacingNowMs(PyObjectPtr, PyObjectPtr) noexcept -> PyObjectPtr
{
    return PyFloat_FromDouble(MonotonicClock::NowMs());
}

/**
 * @brief Python 接口：通知节拍控制器进入玩家指令 VIP 爆发窗。
 * @param args ([duration_ms=1500.0])
 */
[[nodiscard]] auto PyPacingNotifyPlayerBurst(PyObjectPtr, PyObjectPtr args) noexcept -> PyObjectPtr
{
    double durationMs { 1500.0 };
    if (PyArg_ParseTuple(args, "|d", &durationMs) == 0)
        return nullptr;
    NativePacingController::Instance().NotifyPlayerBurst(durationMs);
    return ReturnPyNone();
}

/**
 * @brief Python 接口：计算本帧闭环自适应模拟时间片预算（毫秒）。
 * @param args (clock_speed, heap_size[, base_ms=33.0])
 */
[[nodiscard]] auto PyPacingComputeBudget(PyObjectPtr, PyObjectPtr args) noexcept -> PyObjectPtr
{
    int clockSpeed { 1 };
    long long heapSize { 0 };
    double baseMs { 33.0 };
    if (PyArg_ParseTuple(args, "iL|d", &clockSpeed, &heapSize, &baseMs) == 0)
        return nullptr;
    const auto safeHeap { heapSize > 0 ? static_cast<std::size_t>(heapSize) : 0ULL };
    return PyFloat_FromDouble(NativePacingController::Instance().ComputeBudgetMs(clockSpeed, safeHeap, baseMs));
}

/**
 * @brief Python 接口：回传本帧模拟实际耗时、排空标志与当前倍速。
 * @param args (elapsed_ms, finished[, clock_speed=1])
 */
[[nodiscard]] auto PyPacingRecordTick(PyObjectPtr, PyObjectPtr args) noexcept -> PyObjectPtr
{
    double elapsedMs {};
    int finishedInt {};
    int clockSpeed { 1 };
    if (PyArg_ParseTuple(args, "di|i", &elapsedMs, &finishedInt, &clockSpeed) == 0)
        return nullptr;
    NativePacingController::Instance().RecordTickResult(elapsedMs, finishedInt != 0, clockSpeed);
    return ReturnPyNone();
}

/**
 * @brief Python 接口：读取节拍控制器完整遥测统计元组。
 */
[[nodiscard]] auto PyPacingGetStats(PyObjectPtr, PyObjectPtr) noexcept -> PyObjectPtr
{
    const auto st { NativePacingController::Instance().GetStats() };
    return Py_BuildValue(
        "(KKKKddddI)",
        static_cast<unsigned long long>(st.totalTicks),
        static_cast<unsigned long long>(st.unfinishedTicks),
        static_cast<unsigned long long>(st.playerBurstTicks),
        static_cast<unsigned long long>(st.antiStarvePulses),
        st.ewmaTickMs,
        st.lastTickMs,
        st.lastBudgetMs,
        st.peakTickMs,
        static_cast<unsigned int>(st.unfinishedStreak)
    );
}

/**
 * @brief Python 接口：重置节拍控制器状态。
 */
[[nodiscard]] auto PyPacingReset(PyObjectPtr, PyObjectPtr) noexcept -> PyObjectPtr
{
    NativePacingController::Instance().Reset();
    return ReturnPyNone();
}

/**
 * @brief Python 接口：评估一次 Timeline.simulate 的零时间推进死锁状态。
 * @param args (timeline_id, finished, head_handle_id, sim_now_ticks, tick_elapsed_ms)
 * @returns (verdict_int, stuck_ticks, stuck_ms)
 */
[[nodiscard]] auto PyWatchdogEvalTick(PyObjectPtr, PyObjectPtr args) noexcept -> PyObjectPtr
{
    unsigned long long timelineId {};
    int finishedInt {};
    unsigned long long headHandleId {};
    long long simNowTicks {};
    double tickElapsedMs {};
    if (PyArg_ParseTuple(args, "KiKLd", &timelineId, &finishedInt, &headHandleId, &simNowTicks, &tickElapsedMs) == 0)
        return nullptr;
    std::uint32_t stuckTicks {};
    double stuckMs {};
    const auto verdict {
        DeterministicWatchdog::Instance().EvaluateTick(
            static_cast<std::uint64_t>(timelineId),
            finishedInt != 0,
            static_cast<std::uint64_t>(headHandleId),
            static_cast<std::int64_t>(simNowTicks),
            tickElapsedMs,
            stuckTicks,
            stuckMs
        )
    };
    return Py_BuildValue("(iId)", static_cast<int>(verdict), static_cast<unsigned int>(stuckTicks), stuckMs);
}

/**
 * @brief Python 接口：向环形诊断缓冲区写入一条坏 Mod / 活锁熔断记录。
 * @param args (reason_code, elem_type, mod_name, detail, stuck_ticks, stuck_ms)
 */
[[nodiscard]] auto PyWatchdogRecordCulprit(PyObjectPtr, PyObjectPtr args) noexcept -> PyObjectPtr
{
    int reasonCode {};
    RawPtr<const char> elemType {};
    RawPtr<const char> modName {};
    RawPtr<const char> detail {};
    unsigned int stuckTicks {};
    double stuckMs {};
    if (PyArg_ParseTuple(args, "isssId", &reasonCode, &elemType, &modName, &detail, &stuckTicks, &stuckMs) == 0)
        return nullptr;
    DeterministicWatchdog::Instance().RecordCulprit(
        reasonCode,
        elemType != nullptr ? elemType : "",
        modName != nullptr ? modName : "",
        detail != nullptr ? detail : "",
        static_cast<std::uint32_t>(stuckTicks),
        stuckMs
    );
    return ReturnPyNone();
}

/**
 * @brief Python 接口：读取确定性死锁卫士诊断记录与计数。
 */
[[nodiscard]] auto PyWatchdogGetDiagnostics(PyObjectPtr, PyObjectPtr) noexcept -> PyObjectPtr
{
    return DeterministicWatchdog::Instance().BuildDiagnosticsPy();
}

/**
 * @brief Python 接口：重置确定性死锁卫士全部状态与诊断缓冲。
 */
[[nodiscard]] auto PyWatchdogReset(PyObjectPtr, PyObjectPtr) noexcept -> PyObjectPtr
{
    DeterministicWatchdog::Instance().ResetAll();
    return ReturnPyNone();
}

/** @brief 导出至 Python 的模块函数表。 */
PyMethodDef moduleMethods[] {
    { "get_build_info", &PyGetBuildInfo, methNoargs, "Return L3 C++23 native build info and hardware threads." },
    { "filter_broadcaster_batch", &PyFilterBroadcasterBatch, methVarargs, "AVX2 + GIL-free batch broadcaster spatial filter." },
    { "prune_top_k_buckets", &PyPruneTopKBuckets, methVarargs, "AVX2 + O(n) nth_element spatial Top-K bucket pruner." },
    { "prune_candidates_direct", &PyPruneCandidatesDirect, methVarargs, "Zero-marshalling persistent SoA C++23 Top-K candidate pruner." },
    { "mark_object_dirty", &PyMarkObjectDirty, methVarargs, "Mark a single object slot dirty in the persistent SoA registry." },
    { "remove_object", &PyRemoveObject, methVarargs, "Remove and recycle a destroyed object slot from the persistent SoA registry." },
    { "clear_spatial_registry", &PyClearSpatialRegistry, methNoargs, "Clear the persistent SoA lot spatial registry." },
    { "get_spatial_registry_stats", &PyGetSpatialRegistryStats, methNoargs, "Return persistent SoA registry (active, hits, refreshes, dirtyMarks)." },
    { "make_fast_cached_test", &PyMakeFastCachedTest, methVarargs, "Create native C++ tp_call @cached_test descriptor." },
    { "make_fast_cached", &PyMakeFastCached, methVarargs, "Create native C++ tp_call @cached descriptor." },
    { "min_euclidean_distance_points", &PyMinEuclideanDistancePoints, methVarargs, "AVX2 + GIL-free admissible Euclidean+floor min distance between two point sets." },
    { "compute_posture_heuristics_batch", &PyComputePostureHeuristicsBatch, methVarargs, "Zero-marshalling AVX2 + GIL-free batch A* posture heuristic precomputation." },
    { "make_fast_callable_test_list_call", &PyMakeFastCallableTestListCall, methNoargs, "Create zero-slice, zero-generator native CallableTestList.__call__ descriptor." },
    { "make_fast_enumdict_items", &PyMakeFastEnumDictItems, methNoargs, "Create native C++23 enumdict.items() descriptor." },
    { "make_fast_attr_property", &PyMakeFastAttrProperty, methVarargs, "Create zero-frame single-hop property descriptor." },
    { "make_fast_chained_attr_descr", &PyMakeFastChainedAttrDescr, methVarargs, "Create zero-frame two-hop chained attribute descriptor." },
    { "make_fast_base_enum_getter", &PyMakeFastBaseEnumGetter, methVarargs, "Create O(1) 256-slot enum LUT getter for Field._get." },
    { "make_fast_sim_enum_descr", &PyMakeFastSimEnumDescr, methVarargs, "Create 3-hop O(1) enum LUT descriptor for Sim attributes." },
    { "make_fast_compound_test_list_run", &PyMakeFastCompoundTestListRun, methVarargs, "Create native C++23 CompoundTestList.run_tests descriptor." },
    { "fast_shortest_path_gen", &PyFastShortestPathGen, methVarargs, "Create native C++23 A* / Dijkstra shortest_path_gen iterator." },
    { "make_fast_shared_participants", &PyMakeFastSharedParticipants, methVarargs, "Create O(1) native guard for Resolver._get_participants_base / get_particpants_shared." },
    { "make_fast_double_obj_get_participants", &PyMakeFastDoubleObjGetPart, methVarargs, "Create zero-frame native DoubleObjectResolver.get_participants descriptor." },
    { "make_fast_resolver_call", &PyMakeFastResolverCall, methVarargs, "Create zero-frame native Resolver.__call__ with inline DoubleObjectResolver dispatch." },
    { "make_fast_test_set_new", &PyMakeFastTestSetNew, methVarargs, "Create zero-frame native TestSetInstance.__new__ evaluator." },
    { "make_fast_frozenset_classprop", &PyMakeFastFrozensetClassProp, methVarargs, "Create zero-frame frozenset classproperty descriptor." },
    { "make_fast_classproperty_get", &PyMakeFastClassPropertyGet, methNoargs, "Create zero-frame native replacement for classproperty.__get__." },
    { "make_fast_is_affordance_available", &PyMakeFastIsAffordanceAvail, methVarargs, "Create zero-frame native classmethod for Interaction.is_affordance_available." },
    { "make_fast_has_build_buy_tag", &PyMakeFastHasBuildBuyTag, methNoargs, "Create zero-allocation native Definition.has_build_buy_tag descriptor." },
    { "make_fast_linear_curve_get", &PyMakeFastLinearCurveGet, methVarargs, "Create pure-double native LinearCurve.get evaluator." },
    { "make_fast_satisfies_active_desire", &PyMakeFastSatisfiesDesire, methNoargs, "Create zero-allocation native _SuperInteractionAutonomy._satisfies_active_desire." },
    { "make_fast_event_process_test_event", &PyMakeFastEventProcessTest, methVarargs, "Create zero-subscriber fast-path for EventManagerService._process_test_event." },
    { "make_fast_potential_interactions", &PyMakeFastPotentialInteractions, methVarargs, "Create zero-generator 4.0 SuperInteraction.potential_interactions + AOP factory." },
    { "make_fast_super_affordances", &PyMakeFastSuperAffordances, methVarargs, "Create 4.0 cached flexmethod accelerator for ScriptObject.super_affordances." },
    { "make_fast_pair_memo", &PyMakeFastPairMemo, methVarargs, "Create 4.0 bounded O(1) memoizer for immutable PostureManifestEntry.intersect." },
    { "clear_aop_pipeline_caches", &PyClearAopPipelineCaches, methNoargs, "Clear 4.0 FastAopPipeline static caches." },
    { "next_aop_id", &PyNextAopId, methNoargs, "Return next unified 1..65535 AOP ID shared across Python and C++." },
    { "sync_aop_id_counter", &PySyncAopIdCounter, methVarargs, "Synchronize unified native AOP ID counter with EA UniqueIdGenerator." },
    { "get_aop_id_counter", &PyGetAopIdCounter, methNoargs, "Read current unified native AOP ID counter." },
    { "pacing_now_ms", &PyPacingNowMs, methNoargs, "Return high-precision monotonic QPC timestamp in milliseconds." },
    { "pacing_notify_player_burst", &PyPacingNotifyPlayerBurst, methVarargs, "Activate player command VIP pacing burst window." },
    { "pacing_compute_budget", &PyPacingComputeBudget, methVarargs, "Compute closed-loop adaptive simulation time-slice budget in milliseconds." },
    { "pacing_record_tick", &PyPacingRecordTick, methVarargs, "Feed actual simulate elapsed time and completion flag into EWMA controller." },
    { "pacing_get_stats", &PyPacingGetStats, methNoargs, "Return NativePacingController telemetry statistics tuple." },
    { "pacing_reset", &PyPacingReset, methNoargs, "Reset NativePacingController state." },
    { "watchdog_eval_tick", &PyWatchdogEvalTick, methVarargs, "Evaluate deterministic zero-progress livelock invariants for a timeline tick." },
    { "watchdog_record_culprit", &PyWatchdogRecordCulprit, methVarargs, "Record a tripped livelock culprit into the diagnostic ring buffer." },
    { "watchdog_get_diagnostics", &PyWatchdogGetDiagnostics, methNoargs, "Return DeterministicWatchdog counters and recent culprit ring entries." },
    { "watchdog_reset", &PyWatchdogReset, methNoargs, "Reset DeterministicWatchdog tracking slots and ring buffer." },
    { nullptr, nullptr, 0, nullptr }
};

/** @brief CPython 3.7 扩展模块定义。 */
PyModuleDef moduleDef {
    .mBase = { { 1, nullptr }, nullptr, 0, nullptr },
    .mName = "simturbo_native_x64",
    .mDoc = "SimTurbo v1.0.1 native simulation accelerator written in C++23 with AVX2 SIMD and GIL-free execution.",
    .mSize = -1,
    .mMethods = moduleMethods,
    .mSlots = nullptr,
    .mTraverse = nullptr,
    .mClear = nullptr,
    .mFree = nullptr
};
}

/**
 * @brief CPython 3.7 扩展模块标准导出初始化入口（匹配 simturbo_native_x64.pyd）。
 * @returns 初始化完成的模块对象；失败返回 nullptr。
 */
extern "C" __declspec(dllexport) auto PyInit_simturbo_native_x64() -> BBXY::SimTurbo::PyObjectPtr
{
    using namespace BBXY::SimTurbo;
    if (!HasRuntimeAvx2Support())
    {
        PyErr_SetString(
            PyExc_RuntimeError,
            "SimTurbo native accelerator requires an AVX2-capable x64 CPU; falling back to pure-Python engine."
        );
        return nullptr;
    }
    if (PyType_Ready(GetFastCachedTestType()) < 0)
        return nullptr;
    if (PyType_Ready(GetFastCachedType()) < 0)
        return nullptr;
    if (PyType_Ready(GetFastBoundTestListType()) < 0)
        return nullptr;
    if (PyType_Ready(GetFastCallableTestListDescrType()) < 0)
        return nullptr;
    if (PyType_Ready(GetFastEnumDictItemsDescrType()) < 0)
        return nullptr;
    if (PyType_Ready(GetFastAttrPropertyType()) < 0)
        return nullptr;
    if (PyType_Ready(GetFastChainedAttrDescrType()) < 0)
        return nullptr;
    if (PyType_Ready(GetFastBaseEnumGetterType()) < 0)
        return nullptr;
    if (PyType_Ready(GetFastSimEnumDescrType()) < 0)
        return nullptr;
    if (PyType_Ready(GetFastBoundCompoundRunType()) < 0)
        return nullptr;
    if (PyType_Ready(GetFastCompoundTestListRunDescrType()) < 0)
        return nullptr;
    if (!ReadyFastGraphSearchTypes())
        return nullptr;
    if (!ReadyFastEvalKernelTypes())
        return nullptr;
    if (!ReadyFastAopPipelineTypes())
        return nullptr;
    const auto& getattroInfo { GetStandardGetattroInfo() };
    const auto& cacheKeys { GetInternedKeys() };
    const auto& spatialAttrs { GetSpatialAttrs() };
    const auto& postureAttrs { GetPostureAttrs() };
    const auto& dispatchAttrs { GetDispatchAttrs() };
    const auto& evalAttrs { GetEvalAttrs() };
    const auto& aopAttrs { GetAopAttrs() };
    if (!getattroInfo.IsReady() || !cacheKeys.IsReady() || !spatialAttrs.IsReady() || !postureAttrs.IsReady()
        || !dispatchAttrs.IsReady() || !evalAttrs.IsReady() || !aopAttrs.IsReady())
    {
        return PyErr_NoMemory();
    }
    return PyModule_Create2(&moduleDef, pyApiVersion);
}

/**
 * @brief 兼容标准 EXTENSION_SUFFIXES（_x64.pyd）的短名导入入口（import simturbo_native）。
 * @returns 初始化完成的模块对象。
 */
extern "C" __declspec(dllexport) auto PyInit_simturbo_native() -> BBXY::SimTurbo::PyObjectPtr
{
    return PyInit_simturbo_native_x64();
}
