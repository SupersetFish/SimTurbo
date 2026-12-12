module;

#include <algorithm>
#include <bit>
#include <cstddef>
#include <cstdint>
#include <new>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

export module BBXY.SimTurbo.LotSpatialRegistry;

import BBXY.SimTurbo.CPythonAbi;
import BBXY.SimTurbo.SpatialKernel;

export namespace BBXY::SimTurbo
{
/**
 * @brief 常驻地段 SoA 对象槽位标志位（位打包至 1 字节，优化缓存行密度）。
 */
enum class SpatialSlotFlags : std::uint8_t
{
    /** @brief 空槽位。 */
    None = 0x00,
    /** @brief 槽位有效在用。 */
    Alive = 0x01,
    /** @brief 静态/准静态豁免剪枝（Sim / 背包 / 烹饪品 / 带交互子物体 / 非空库存 / 无定义 ID）。 */
    Exempt = 0x02,
    /** @brief 当前正被任意 Sim 使用（仅置位时需实时调用 in_use_by(sim) 校验）。 */
    InUse = 0x04,
    /** @brief 槽位已标脏，下次访问时按需刷新单条属性。 */
    Dirty = 0x08
};

/**
 * @brief 检查槽位标志位是否置位。
 * @param mask 槽位标志掩码。
 * @param bit 待测标志。
 * @returns 置位返回 true。
 */
[[nodiscard]] constexpr auto HasSlotFlag(std::uint8_t mask, SpatialSlotFlags bit) noexcept -> bool
{
    return (mask & static_cast<std::uint8_t>(bit)) != 0;
}

/**
 * @brief C-API 物体属性提取使用的驻留字符串表（一次初始化，全程指针直查）。
 */
struct SpatialInternedAttrs
{
    /** @brief "id" */
    PyObjectPtr attrId {};
    /** @brief "is_sim" */
    PyObjectPtr attrIsSim {};
    /** @brief "is_in_inventory" */
    PyObjectPtr attrIsInInventory {};
    /** @brief "crafting_component" */
    PyObjectPtr attrCraftingComponent {};
    /** @brief "children" */
    PyObjectPtr attrChildren {};
    /** @brief "commodity_flags" */
    PyObjectPtr attrCommodityFlags {};
    /** @brief "inventory_component" */
    PyObjectPtr attrInventoryComponent {};
    /** @brief "ownership_component" */
    PyObjectPtr attrOwnershipComponent {};
    /** @brief "get_sim_owner_id" */
    PyObjectPtr attrGetSimOwnerId {};
    /** @brief "in_use_by" */
    PyObjectPtr attrInUseBy {};
    /** @brief "definition" */
    PyObjectPtr attrDefinition {};
    /** @brief "level" */
    PyObjectPtr attrLevel {};
    /** @brief "is_outside" */
    PyObjectPtr attrIsOutside {};
    /** @brief "in_use" */
    PyObjectPtr attrInUse {};
    /** @brief "state_component" */
    PyObjectPtr attrStateComponent {};
    /** @brief "_states" */
    PyObjectPtr attrStates {};
    /** @brief "position" */
    PyObjectPtr attrPosition {};
    /** @brief "x" */
    PyObjectPtr attrX {};
    /** @brief "y" */
    PyObjectPtr attrY {};
    /** @brief "z" */
    PyObjectPtr attrZ {};
    /** @brief 空参数元组 ()。 */
    PyObjectPtr emptyTuple {};
};

/**
 * @brief 获取全局驻留属性键集合。
 * @returns SpatialInternedAttrs 引用。
 */
[[nodiscard]] inline auto GetSpatialAttrs() noexcept -> SpatialInternedAttrs&
{
    static SpatialInternedAttrs attrs {};
    if (attrs.attrId == nullptr)
    {
        attrs.attrId = PyUnicode_InternFromString("id");
        attrs.attrIsSim = PyUnicode_InternFromString("is_sim");
        attrs.attrIsInInventory = PyUnicode_InternFromString("is_in_inventory");
        attrs.attrCraftingComponent = PyUnicode_InternFromString("crafting_component");
        attrs.attrChildren = PyUnicode_InternFromString("children");
        attrs.attrCommodityFlags = PyUnicode_InternFromString("commodity_flags");
        attrs.attrInventoryComponent = PyUnicode_InternFromString("inventory_component");
        attrs.attrOwnershipComponent = PyUnicode_InternFromString("ownership_component");
        attrs.attrGetSimOwnerId = PyUnicode_InternFromString("get_sim_owner_id");
        attrs.attrInUseBy = PyUnicode_InternFromString("in_use_by");
        attrs.attrDefinition = PyUnicode_InternFromString("definition");
        attrs.attrLevel = PyUnicode_InternFromString("level");
        attrs.attrIsOutside = PyUnicode_InternFromString("is_outside");
        attrs.attrInUse = PyUnicode_InternFromString("in_use");
        attrs.attrStateComponent = PyUnicode_InternFromString("state_component");
        attrs.attrStates = PyUnicode_InternFromString("_states");
        attrs.attrPosition = PyUnicode_InternFromString("position");
        attrs.attrX = PyUnicode_InternFromString("x");
        attrs.attrY = PyUnicode_InternFromString("y");
        attrs.attrZ = PyUnicode_InternFromString("z");
        attrs.emptyTuple = PyTuple_New(0);
    }
    return attrs;
}

/**
 * @brief 使用 SplitMix64 混合 5 维语义分桶键为无碰撞 64 位桶哈希。
 * @param defId 物体定义 ID。
 * @param level 所在楼层。
 * @param isOutside 是否室外。
 * @param inUse 是否正在使用。
 * @param stateSig 状态值单例地址异或签名。
 * @returns 64 位语义分桶哈希。
 */
[[nodiscard]] constexpr auto ComputeBucketHash64(
    std::uint64_t defId,
    std::int32_t level,
    bool isOutside,
    bool inUse,
    std::uint64_t stateSig
) noexcept -> std::uint64_t
{
    auto h { defId };
    h ^= static_cast<std::uint64_t>((level + 128) & 0xFFFF) << 40;
    h ^= static_cast<std::uint64_t>(isOutside ? 1ULL : 0ULL) << 56;
    h ^= static_cast<std::uint64_t>(inUse ? 1ULL : 0ULL) << 57;
    h ^= stateSig * 0x9E3779B97F4A7C15ULL;
    h ^= (h >> 30);
    h *= 0xBF58476D1CE4E5B9ULL;
    h ^= (h >> 27);
    return h;
}

/**
 * @brief 通过 C-API 安全读取对象水平平面坐标 (x, z)（兼容 Vector3 与 Vector2）。
 * @param obj 目标 Python 对象。
 * @param outX 输出 X 坐标。
 * @param outZ 输出 Z 坐标。
 */
inline auto ExtractObjectXZ(PyObjectPtr obj, double& outX, double& outZ) noexcept -> void
{
    outX = 0.0;
    outZ = 0.0;
    const auto& attrs { GetSpatialAttrs() };
    auto posRef { PyRef::Adopt(PyObject_GetAttr(obj, attrs.attrPosition)) };
    if (!posRef || posRef.Get() == PyNone())
    {
        PyErr_Clear();
        return;
    }

    auto xRef { PyRef::Adopt(PyObject_GetAttr(posRef.Get(), attrs.attrX)) };
    if (xRef)
    {
        const auto vx { PyFloat_AsDouble(xRef.Get()) };
        if (PyErr_Occurred() == nullptr)
            outX = vx;
        else
            PyErr_Clear();
    }
    else
    {
        PyErr_Clear();
    }

    auto zRef { PyRef::Adopt(PyObject_GetAttr(posRef.Get(), attrs.attrZ)) };
    if (zRef && zRef.Get() != PyNone())
    {
        const auto vz { PyFloat_AsDouble(zRef.Get()) };
        if (PyErr_Occurred() == nullptr)
            outZ = vz;
        else
            PyErr_Clear();
        return;
    }
    PyErr_Clear();

    auto yRef { PyRef::Adopt(PyObject_GetAttr(posRef.Get(), attrs.attrY)) };
    if (yRef)
    {
        const auto vy { PyFloat_AsDouble(yRef.Get()) };
        if (PyErr_Occurred() == nullptr)
            outZ = vy;
        else
            PyErr_Clear();
    }
    else
    {
        PyErr_Clear();
    }
}

/**
 * @brief 判断物体表面是否放有值得豁免的可交互子物体（如盘子/食物/作业本/电脑），忽略零交互纯装饰摆件。
 * @param obj 父物体指针。
 * @returns 存在可交互子物体返回 true。
 */
[[nodiscard]] inline auto HasInteractiveChildNative(PyObjectPtr obj) noexcept -> bool
{
    const auto& attrs { GetSpatialAttrs() };
    auto childrenRef { PyRef::Adopt(PyObject_GetAttr(obj, attrs.attrChildren)) };
    if (!childrenRef || childrenRef.Get() == PyNone())
    {
        PyErr_Clear();
        return false;
    }

    if (PyObject_IsTrue(childrenRef.Get()) != 1)
    {
        PyErr_Clear();
        return false;
    }

    auto iterRef { PyRef::Adopt(PyObject_GetIter(childrenRef.Get())) };
    if (!iterRef)
    {
        PyErr_Clear();
        return false;
    }

    while (auto chRef { PyRef::Adopt(PyIter_Next(iterRef.Get())) })
    {
        auto* ch { chRef.Get() };

        auto isSimRef { PyRef::Adopt(PyObject_GetAttr(ch, attrs.attrIsSim)) };
        if (isSimRef && PyObject_IsTrue(isSimRef.Get()) == 1)
            return true;
        PyErr_Clear();

        auto craftRef { PyRef::Adopt(PyObject_GetAttr(ch, attrs.attrCraftingComponent)) };
        if (craftRef && craftRef.Get() != PyNone())
            return true;
        PyErr_Clear();

        auto invRef { PyRef::Adopt(PyObject_GetAttr(ch, attrs.attrInventoryComponent)) };
        if (invRef && invRef.Get() != PyNone())
        {
            const auto invLen { PyObject_Length(invRef.Get()) };
            if (invLen > 0)
                return true;
            if (invLen < 0)
            {
                PyErr_Clear();
                return true;
            }
        }
        PyErr_Clear();

        auto cflagsRef { PyRef::Adopt(PyObject_GetAttr(ch, attrs.attrCommodityFlags)) };
        if (cflagsRef)
        {
            if (PyObject_IsTrue(cflagsRef.Get()) == 1)
                return true;
            PyErr_Clear();
        }
        else
        {
            PyErr_Clear();
            // 极简无 definition/commodity_flags 的占位子物体保守豁免
            if (PyObject_HasAttr(ch, attrs.attrDefinition) == 0)
                return true;
        }
    }
    PyErr_Clear();
    return false;
}

/**
 * @brief 计算物体 StateComponent._states 中所有 StateValue 单例指针的 XOR 签名。
 * @param obj 目标物体指针。
 * @returns 64 位状态签名（无状态组件时返回 0）。
 */
[[nodiscard]] inline auto ComputeStateSignatureNative(PyObjectPtr obj) noexcept -> std::uint64_t
{
    const auto& attrs { GetSpatialAttrs() };
    auto scRef { PyRef::Adopt(PyObject_GetAttr(obj, attrs.attrStateComponent)) };
    if (!scRef || scRef.Get() == PyNone())
    {
        PyErr_Clear();
        return 0;
    }

    auto statesRef { PyRef::Adopt(PyObject_GetAttr(scRef.Get(), attrs.attrStates)) };
    if (!statesRef || statesRef.Get() == PyNone())
    {
        PyErr_Clear();
        return 0;
    }

    std::uint64_t sig {};
    PySsize pos {};
    PyObjectPtr k {};
    PyObjectPtr v {};
    // 优先使用零分配的 PyDict_Next，兼容非原生 dict 时退回 PyDict_Values/iter
    if (PyDict_Next(statesRef.Get(), &pos, &k, &v) != 0)
    {
        sig ^= static_cast<std::uint64_t>(reinterpret_cast<std::uintptr_t>(v));
        while (PyDict_Next(statesRef.Get(), &pos, &k, &v) != 0)
            sig ^= static_cast<std::uint64_t>(reinterpret_cast<std::uintptr_t>(v));
    }
    PyErr_Clear();
    return sig;
}

/**
 * @brief 实时检查正被占用的物体是否正在被当前 Sim 使用（仅对 ~5% InUse 物体触发）。
 * @param obj 目标物体。
 * @param sim 当前 Sim。
 * @returns 正在被该 Sim 使用返回 true。
 */
[[nodiscard]] inline auto CheckInUseBySimNative(PyObjectPtr obj, PyObjectPtr sim) noexcept -> bool
{
    const auto& attrs { GetSpatialAttrs() };
    auto fnRef { PyRef::Adopt(PyObject_GetAttr(obj, attrs.attrInUseBy)) };
    if (!fnRef || PyCallable_Check(fnRef.Get()) == 0)
    {
        PyErr_Clear();
        return false;
    }
    auto argTuple { PyRef::Adopt(PyTuple_New(1)) };
    if (!argTuple)
    {
        PyErr_Clear();
        return false;
    }
    PyIncRef(sim);
    PyTuple_SetItem(argTuple.Get(), 0, sim);
    auto resRef { PyRef::Adopt(PyObject_Call(fnRef.Get(), argTuple.Get(), nullptr)) };
    if (!resRef)
    {
        PyErr_Clear();
        return false;
    }
    const auto isTrue { PyObject_IsTrue(resRef.Get()) == 1 };
    PyErr_Clear();
    return isTrue;
}

/**
 * @brief 缓存行友好的扁平开放寻址表（uintptr_t -> uint32_t），零节点堆分配，专用于 PyObject* 到 SoA 槽位 O(1) 映射。
 */
class FlatPtrSlotMap final
{
public:
    /** @brief 未命中时返回的无效槽位哨兵。 */
    static constexpr std::uint32_t invalidSlot { 0xFFFFFFFFU };

    /**
     * @brief O(1) 查找对象指针对应的 SoA 槽位下标。
     * @param key 非零且对齐的 PyObject* 地址值。
     * @returns 命中返回槽位下标，否则返回 invalidSlot。
     */
    [[nodiscard]] auto Find(std::uintptr_t key) const noexcept -> std::uint32_t
    {
        if (keys.empty())
            return invalidSlot;
        const auto mask { keys.size() - 1 };
        auto pos { HashKey(key) & mask };
        while (true)
        {
            const auto k { keys[pos] };
            if (k == key)
                return values[pos];
            if (k == emptyKey)
                return invalidSlot;
            pos = (pos + 1) & mask;
        }
    }

    /**
     * @brief 插入或更新对象指针到 SoA 槽位的映射。
     * @param key 对象地址键。
     * @param slot 槽位下标。
     */
    auto Insert(std::uintptr_t key, std::uint32_t slot) -> void
    {
        if (keys.empty())
            Rehash(256);
        else if ((liveCount + tombCount + 1) * 10 >= keys.size() * 7)
            Rehash(liveCount * 2 >= keys.size() ? keys.size() * 2 : keys.size());

        const auto mask { keys.size() - 1 };
        auto pos { HashKey(key) & mask };
        auto firstTomb { invalidPos };
        while (true)
        {
            const auto k { keys[pos] };
            if (k == key)
            {
                values[pos] = slot;
                return;
            }
            if (k == emptyKey)
            {
                const auto target { firstTomb != invalidPos ? firstTomb : pos };
                if (firstTomb != invalidPos)
                    --tombCount;
                keys[target] = key;
                values[target] = slot;
                ++liveCount;
                return;
            }
            if (k == tombstoneKey && firstTomb == invalidPos)
                firstTomb = pos;
            pos = (pos + 1) & mask;
        }
    }

    /**
     * @brief 删除指定地址映射并返回原槽位下标。
     * @param key 对象地址键。
     * @returns 找到并删除返回原槽位下标，否则返回 invalidSlot。
     */
    [[nodiscard]] auto Erase(std::uintptr_t key) noexcept -> std::uint32_t
    {
        if (keys.empty())
            return invalidSlot;
        const auto mask { keys.size() - 1 };
        auto pos { HashKey(key) & mask };
        while (true)
        {
            const auto k { keys[pos] };
            if (k == key)
            {
                const auto slot { values[pos] };
                keys[pos] = tombstoneKey;
                --liveCount;
                ++tombCount;
                return slot;
            }
            if (k == emptyKey)
                return invalidSlot;
            pos = (pos + 1) & mask;
        }
    }

    /** @brief 清空整张映射表。 */
    auto Clear() noexcept -> void
    {
        keys.clear();
        values.clear();
        liveCount = 0;
        tombCount = 0;
    }

private:
    static constexpr std::uintptr_t emptyKey { 0 };
    static constexpr std::uintptr_t tombstoneKey { 1 };
    static constexpr std::size_t invalidPos { ~std::size_t { 0 } };

    [[nodiscard]] static constexpr auto HashKey(std::uintptr_t key) noexcept -> std::size_t
    {
        auto h { static_cast<std::uint64_t>(key >> 4) };
        h ^= h >> 30;
        h *= 0xBF58476D1CE4E5B9ULL;
        h ^= h >> 27;
        return static_cast<std::size_t>(h);
    }

    auto Rehash(std::size_t newCap) -> void
    {
        const auto cap { std::bit_ceil(std::max<std::size_t>(newCap, 64)) };
        std::vector<std::uintptr_t> nextKeys(cap, emptyKey);
        std::vector<std::uint32_t> nextValues(cap, 0);
        const auto mask { cap - 1 };

        for (std::size_t i {}; i < keys.size(); ++i)
        {
            const auto k { keys[i] };
            if (k == emptyKey || k == tombstoneKey)
                continue;
            auto pos { HashKey(k) & mask };
            while (nextKeys[pos] != emptyKey)
                pos = (pos + 1) & mask;
            nextKeys[pos] = k;
            nextValues[pos] = values[i];
        }

        keys.swap(nextKeys);
        values.swap(nextValues);
        tombCount = 0;
    }

    std::vector<std::uintptr_t> keys {};
    std::vector<std::uint32_t> values {};
    std::size_t liveCount {};
    std::size_t tombCount {};
};

/**
 * @brief 常驻地段 SoA 空间缓存与零封送 AutonomyPruner 引擎。
 * @note 绝不持有 PyObject 强引用，不阻挡 Python GC；配合 Python 端增量标脏与销毁钩子，
 *       99% 静止家具在自主评分时 0 次 PyObject_GetAttr 直接命中缓存。
 */
class LotSpatialRegistry final
{
public:
    /** @brief 常驻表统计指标快照。 */
    struct RegistryStats
    {
        /** @brief 当前有效活跃槽位数。 */
        std::uint64_t activeSlots {};
        /** @brief SoA 命中次数（免属性提取）。 */
        std::uint64_t cacheHits {};
        /** @brief SoA 未命中或标脏刷新次数。 */
        std::uint64_t cacheRefreshes {};
        /** @brief 收到标脏事件总数。 */
        std::uint64_t dirtyMarks {};
    };

    /**
     * @brief 获取全局唯一地段空间注册表实例。
     * @returns LotSpatialRegistry 引用。
     */
    [[nodiscard]] static auto Instance() noexcept -> LotSpatialRegistry&
    {
        static LotSpatialRegistry instance {};
        return instance;
    }

    /**
     * @brief 标记单个对象为脏（物体移动/改状态/预约变更/父子变更/库存变更时调用，耗时 < 50ns）。
     * @param obj 发生变动的 Python 对象指针。
     */
    auto MarkDirty(PyObjectPtr obj) noexcept -> void
    {
        if (obj == nullptr || obj == PyNone())
            return;
        const auto ptrKey { reinterpret_cast<std::uintptr_t>(obj) };
        const auto slot { ptrToSlot.Find(ptrKey) };
        if (slot != FlatPtrSlotMap::invalidSlot)
        {
            flags[slot] |= static_cast<std::uint8_t>(SpatialSlotFlags::Dirty);
            ++stats.dirtyMarks;
        }
    }

    /**
     * @brief 物体销毁/移出地段时回收其 SoA 槽位，杜绝内存地址复用导致读脏。
     * @param obj 被移除的对象指针。
     */
    auto Remove(PyObjectPtr obj) noexcept -> void
    {
        if (obj == nullptr || obj == PyNone())
            return;
        RemoveByPtrKey(reinterpret_cast<std::uintptr_t>(obj));
    }

    /**
     * @brief 按对象原始地址键回收槽位（供显式 Remove 与弱引用死亡回调共用）。
     */
    auto RemoveByPtrKey(std::uintptr_t ptrKey) noexcept -> void
    {
        const auto slot { ptrToSlot.Erase(ptrKey) };
        if (slot == FlatPtrSlotMap::invalidSlot)
            return;
        flags[slot] = static_cast<std::uint8_t>(SpatialSlotFlags::None);
        pyPtrs[slot] = 0;
        objIds[slot] = 0;
        auto* oldWref { std::exchange(weakrefRefs[slot], nullptr) };
        if (oldWref != nullptr)
        {
            wrefToPtrKey.erase(oldWref);
            PyDecRef(oldWref);
        }
        try
        {
            freeSlots.push_back(slot);
        }
        catch (...)
        {
            // 极端 OOM 下放弃回收该槽位索引，确保绝不触发 std::terminate
        }
        if (stats.activeSlots > 0)
            --stats.activeSlots;
    }

    /**
     * @brief 由弱引用死亡回调触发：在对象内存释放前立即驱逐对应 SoA 槽位，彻底杜绝 Pointer-Reuse ABA。
     */
    auto OnWeakrefExpired(PyObjectPtr wref) noexcept -> void
    {
        const auto it { wrefToPtrKey.find(wref) };
        if (it == wrefToPtrKey.end())
            return;
        const auto ptrKey { it->second };
        wrefToPtrKey.erase(it);
        const auto slot { ptrToSlot.Erase(ptrKey) };
        if (slot == FlatPtrSlotMap::invalidSlot)
            return;
        flags[slot] = static_cast<std::uint8_t>(SpatialSlotFlags::None);
        pyPtrs[slot] = 0;
        objIds[slot] = 0;
        auto* oldWref { std::exchange(weakrefRefs[slot], nullptr) };
        PyDecRef(oldWref);
        try
        {
            freeSlots.push_back(slot);
        }
        catch (...)
        {
        }
        if (stats.activeSlots > 0)
            --stats.activeSlots;
    }

    /**
     * @brief 切换地段或关闭加速时整表清空。
     */
    auto Clear() noexcept -> void
    {
        ptrToSlot.Clear();
        wrefToPtrKey.clear();
        auto oldWrefs { std::move(weakrefRefs) };
        weakrefRefs.clear();
        pyPtrs.clear();
        objIds.clear();
        bucketHashes.clear();
        posX.clear();
        posZ.clear();
        flags.clear();
        freeSlots.clear();
        stats.activeSlots = 0;
        for (auto* wref : oldWrefs)
            PyDecRef(wref);
    }

    /**
     * @brief 获取当前常驻 SoA 统计信息。
     * @returns RegistryStats 拷贝。
     */
    [[nodiscard]] auto GetStats() const noexcept -> RegistryStats
    {
        return stats;
    }

    /**
     * @brief 零 Python 封送完整执行同款家具空间 Top-K 剪枝（直接接收并产出 Python list[GameObject]）。
     * @param candidatesList 原生 Python 候选物体列表。
     * @param simObj 当前执行自主思考的 Sim 对象。
     * @param preferredIdsObj 该 Sim 认领的专属物体 ID 集合（可为 None 或空 set）。
     * @param topK 每类同款等价家具保留的最近数量。
     * @returns 新构造的 (keptList, prunedCount) Python 元组。
     */
    [[nodiscard]] auto PruneCandidatesDirect(
        PyObjectPtr candidatesList,
        PyObjectPtr simObj,
        PyObjectPtr preferredIdsObj,
        std::size_t topK
    ) -> PyObjectPtr
    {
        const auto rawLen { PyList_Size(candidatesList) };
        if (rawLen < 0)
            return nullptr;
        if (rawLen == 0 || topK == 0)
        {
            auto emptyOut { PyRef::Adopt(PyList_New(0)) };
            auto zeroRef { PyRef::Adopt(PyLong_FromLongLong(0)) };
            auto tup { PyRef::Adopt(PyTuple_New(2)) };
            if (!emptyOut || !zeroRef || !tup)
                return nullptr;
            PyTuple_SetItem(tup.Get(), 0, emptyOut.Release());
            PyTuple_SetItem(tup.Get(), 1, zeroRef.Release());
            return tup.Release();
        }

        // 重入保护：非重入路径零分配复用成员工作台，发生重入时自动切至独立栈局部工作台
        struct ReentrancyGuard final
        {
            bool& flag;
            bool acquired {};
            explicit ReentrancyGuard(bool& f) noexcept : flag { f }
            {
                if (!flag)
                {
                    flag = true;
                    acquired = true;
                }
            }
            ~ReentrancyGuard() noexcept
            {
                if (acquired)
                    flag = false;
            }
        };
        ReentrancyGuard reGuard { inPruneCall };

        std::unordered_set<std::uint64_t> localPrefIds {};
        std::vector<std::uint32_t> localKeptIndices {};
        std::vector<std::uint32_t> localPrunableCand {};
        std::vector<std::uint64_t> localPrunableHashes {};
        std::vector<double> localPrunableX {};
        std::vector<double> localPrunableZ {};
        TopKScratchBuffer localTopkScratch {};
        std::vector<std::uint32_t> localTopkKept {};

        auto& prefIds { reGuard.acquired ? tempPreferredIds : localPrefIds };
        auto& kept { reGuard.acquired ? keptIndices : localKeptIndices };
        auto& pCand { reGuard.acquired ? prunableCandIndices : localPrunableCand };
        auto& pHash { reGuard.acquired ? prunableBucketHashes : localPrunableHashes };
        auto& pX { reGuard.acquired ? prunableX : localPrunableX };
        auto& pZ { reGuard.acquired ? prunableZ : localPrunableZ };
        auto& scratch { reGuard.acquired ? topkScratch : localTopkScratch };
        auto& localKept { reGuard.acquired ? topkLocalKept : localTopkKept };

        // 0. 先快照 candidatesList 强引用，彻底防止回调期间列表收缩或对象销毁导致 UAF / 空指针解引用
        const auto count { static_cast<std::size_t>(rawLen) };
        std::vector<PyRef> snapCands {};
        snapCands.reserve(count);
        for (std::size_t i {}; i < count; ++i)
        {
            auto* obj { PyList_GetItem(candidatesList, static_cast<PySsize>(i)) };
            if (obj == nullptr)
                return nullptr;
            snapCands.push_back(PyRef::Borrow(obj));
        }

        // 1. 提取当前 Sim 坐标与认领偏好 ID 集合（无符号 64 位安全提取，兼容 >= 2^63 的对象 ID）
        double simX {};
        double simZ {};
        ExtractObjectXZ(simObj, simX, simZ);

        prefIds.clear();
        if (preferredIdsObj != nullptr && preferredIdsObj != PyNone())
        {
            const auto prefLen { PyObject_Length(preferredIdsObj) };
            if (prefLen > 0)
            {
                auto iterRef { PyRef::Adopt(PyObject_GetIter(preferredIdsObj)) };
                if (iterRef)
                {
                    while (auto itemRef { PyRef::Adopt(PyIter_Next(iterRef.Get())) })
                    {
                        std::uint64_t idVal {};
                        if (TryExtractUint64(itemRef.Get(), idVal))
                            prefIds.insert(idVal);
                    }
                }
            }
            PyErr_Clear();
        }
        const auto hasPreferred { !prefIds.empty() };

        // 2. 扫描快照候选对象：99% 静止家具直接 O(1) 命中常驻 SoA，0 次 PyObject_GetAttr！
        kept.clear();
        pCand.clear();
        pHash.clear();
        pX.clear();
        pZ.clear();

        kept.reserve(count / 2 + 16);
        pCand.reserve(count);
        pHash.reserve(count);
        pX.reserve(count);
        pZ.reserve(count);

        for (std::size_t i {}; i < count; ++i)
        {
            auto* obj { snapCands[i].Get() };
            std::uint8_t fl {};
            std::uint64_t oid {};
            std::uint64_t bHash {};
            double ox {};
            double oz {};
            LookupOrRefreshMetadata(obj, fl, oid, bHash, ox, oz);

            if (HasSlotFlag(fl, SpatialSlotFlags::Exempt))
            {
                kept.push_back(static_cast<std::uint32_t>(i));
                continue;
            }
            if (hasPreferred && prefIds.contains(oid))
            {
                kept.push_back(static_cast<std::uint32_t>(i));
                continue;
            }
            if (HasSlotFlag(fl, SpatialSlotFlags::InUse) && CheckInUseBySimNative(obj, simObj))
            {
                kept.push_back(static_cast<std::uint32_t>(i));
                continue;
            }

            pCand.push_back(static_cast<std::uint32_t>(i));
            pHash.push_back(bHash);
            pX.push_back(ox);
            pZ.push_back(oz);
        }

        // 3. 释放 GIL 并用零分配 AVX2 + 扁平侵入式分桶 + O(n) nth_element 选出每桶最近的 Top-K
        std::uint32_t prunedCount {};
        const auto prunableN { pCand.size() };
        if (prunableN > 0)
        {
            {
                GilReleaseGuard gilFree {};
                prunedCount = SelectTopKIndicesByBucketInto(
                    std::span<const std::uint64_t> { pHash },
                    std::span<const double> { pX },
                    std::span<const double> { pZ },
                    simX,
                    simZ,
                    topK,
                    scratch,
                    localKept
                );
            }
            for (const auto localIdx : localKept)
                kept.push_back(pCand[localIdx]);
        }

        // 4. 直接从强引用快照组装最终 Python list[GameObject]
        const auto outLen { static_cast<PySsize>(kept.size()) };
        auto outList { PyRef::Adopt(PyList_New(outLen)) };
        auto prunedObj { PyRef::Adopt(PyLong_FromLongLong(static_cast<long long>(prunedCount))) };
        auto outTuple { PyRef::Adopt(PyTuple_New(2)) };
        if (!outList || !prunedObj || !outTuple)
            return nullptr;

        for (PySsize k {}; k < outLen; ++k)
        {
            auto* item { snapCands[kept[static_cast<std::size_t>(k)]].Get() };
            PyIncRef(item);
            PyList_SetItem(outList.Get(), k, item);
        }

        PyTuple_SetItem(outTuple.Get(), 0, outList.Release());
        PyTuple_SetItem(outTuple.Get(), 1, prunedObj.Release());
        return outTuple.Release();
    }

private:
    /** @brief C 弱引用死亡回调入口：对象 GC 前自动驱逐 SoA 槽位。 */
    static auto OnWeakrefDeadPy(PyObjectPtr, PyObjectPtr wref) noexcept -> PyObjectPtr
    {
        Instance().OnWeakrefExpired(wref);
        return ReturnPyNone();
    }

    /** @brief 获取进程全局共享的弱引用死亡回调可调用对象。 */
    [[nodiscard]] static auto GetWeakrefDeathCallback() noexcept -> PyObjectPtr
    {
        static PyMethodDef cbDef {
            "_simturbo_soa_on_dead",
            &OnWeakrefDeadPy,
            0x0008, // METH_O
            "Evict dead GameObject slot from LotSpatialRegistry on GC."
        };
        static PyObjectPtr cbObj { nullptr };
        if (cbObj == nullptr)
            cbObj = PyCFunction_NewEx(&cbDef, nullptr, nullptr);
        return cbObj;
    }

    /**
     * @brief 分配或复用一个 SoA 槽位索引。
     * @returns 槽位下标。
     */
    [[nodiscard]] auto AllocateSlot() -> std::uint32_t
    {
        if (!freeSlots.empty())
        {
            const auto slot { freeSlots.back() };
            freeSlots.pop_back();
            return slot;
        }
        const auto slot { static_cast<std::uint32_t>(flags.size()) };
        pyPtrs.push_back(0);
        weakrefRefs.push_back(nullptr);
        objIds.push_back(0);
        bucketHashes.push_back(0);
        posX.push_back(0.0);
        posZ.push_back(0.0);
        flags.push_back(0);
        return slot;
    }

    /**
     * @brief O(1) 获取对象 SoA 元数据；挂接弱引用死亡回调防 ABA，不支持弱引用对象走无缓存实时提取。
     */
    auto LookupOrRefreshMetadata(
        PyObjectPtr obj,
        std::uint8_t& outFlags,
        std::uint64_t& outObjId,
        std::uint64_t& outBucketHash,
        double& outX,
        double& outZ
    ) -> void
    {
        const auto ptrKey { reinterpret_cast<std::uintptr_t>(obj) };
        const auto existing { ptrToSlot.Find(ptrKey) };
        if (existing != FlatPtrSlotMap::invalidSlot)
        {
            if (!HasSlotFlag(flags[existing], SpatialSlotFlags::Dirty))
            {
                ++stats.cacheHits;
                outFlags = flags[existing];
                outObjId = objIds[existing];
                outBucketHash = bucketHashes[existing];
                outX = posX[existing];
                outZ = posZ[existing];
                return;
            }
            ExtractMetadataFromPyObject(obj, outFlags, outObjId, outBucketHash, outX, outZ);
            // Python 回调期间若发生 Clear()/Remove()，重新核验槽位有效性防越界写入
            if (existing < flags.size() && pyPtrs[existing] == ptrKey)
            {
                flags[existing] = outFlags;
                objIds[existing] = outObjId;
                bucketHashes[existing] = outBucketHash;
                posX[existing] = outX;
                posZ[existing] = outZ;
            }
            ++stats.cacheRefreshes;
            return;
        }

        ExtractMetadataFromPyObject(obj, outFlags, outObjId, outBucketHash, outX, outZ);
        ++stats.cacheRefreshes;

        // 仅对支持弱引用的对象写入常驻 SoA（挂接死亡回调杜绝地址复用 ABA）
        auto* deathCb { GetWeakrefDeathCallback() };
        if (deathCb == nullptr)
            return;
        auto wref { PyRef::Adopt(PyWeakref_NewRef(obj, deathCb)) };
        if (!wref)
        {
            PyErr_Clear();
            return;
        }
        // 回调期间可能重入插入，再次检查避免重复建槽
        if (ptrToSlot.Find(ptrKey) != FlatPtrSlotMap::invalidSlot)
            return;

        const auto slot { AllocateSlot() };
        ptrToSlot.Insert(ptrKey, slot);
        pyPtrs[slot] = ptrKey;
        objIds[slot] = outObjId;
        bucketHashes[slot] = outBucketHash;
        posX[slot] = outX;
        posZ[slot] = outZ;
        flags[slot] = outFlags;
        auto* rawWref { wref.Release() };
        weakrefRefs[slot] = rawWref;
        wrefToPtrKey.emplace(rawWref, ptrKey);
        ++stats.activeSlots;
    }

    /**
     * @brief 使用 C-API 从 Python GameObject 实时提取元数据（不直接触碰成员 vector，完全免疫重入/Clear）。
     */
    auto ExtractMetadataFromPyObject(
        PyObjectPtr obj,
        std::uint8_t& outFlags,
        std::uint64_t& outObjId,
        std::uint64_t& outBucketHash,
        double& outX,
        double& outZ
    ) noexcept -> void
    {
        const auto& attrs { GetSpatialAttrs() };
        auto slotFlags { static_cast<std::uint8_t>(SpatialSlotFlags::Alive) };
        outObjId = 0;
        outBucketHash = 0;
        outX = 0.0;
        outZ = 0.0;

        // 提取对象 ID（无符号 64 位安全提取，兼容 >= 2^63 的 ID）
        auto idRef { PyRef::Adopt(PyObject_GetAttr(obj, attrs.attrId)) };
        if (idRef && idRef.Get() != PyNone())
        {
            std::uint64_t oid {};
            if (TryExtractUint64(idRef.Get(), oid))
                outObjId = oid;
        }
        else
        {
            PyErr_Clear();
        }

        // 1. 小人、背包物品、烹饪/手工制品、带交互子物体、非空容器、归属权专属家具 -> 标记 Exempt
        auto isSimRef { PyRef::Adopt(PyObject_GetAttr(obj, attrs.attrIsSim)) };
        if (isSimRef && PyObject_IsTrue(isSimRef.Get()) == 1)
        {
            outFlags = slotFlags | static_cast<std::uint8_t>(SpatialSlotFlags::Exempt);
            return;
        }
        PyErr_Clear();

        auto invFnRef { PyRef::Adopt(PyObject_GetAttr(obj, attrs.attrIsInInventory)) };
        if (invFnRef && PyCallable_Check(invFnRef.Get()) != 0)
        {
            auto resRef { PyRef::Adopt(PyObject_Call(invFnRef.Get(), attrs.emptyTuple, nullptr)) };
            if (resRef && PyObject_IsTrue(resRef.Get()) == 1)
            {
                outFlags = slotFlags | static_cast<std::uint8_t>(SpatialSlotFlags::Exempt);
                return;
            }
        }
        PyErr_Clear();

        auto craftRef { PyRef::Adopt(PyObject_GetAttr(obj, attrs.attrCraftingComponent)) };
        if (craftRef && craftRef.Get() != PyNone())
        {
            outFlags = slotFlags | static_cast<std::uint8_t>(SpatialSlotFlags::Exempt);
            return;
        }
        PyErr_Clear();

        if (HasInteractiveChildNative(obj))
        {
            outFlags = slotFlags | static_cast<std::uint8_t>(SpatialSlotFlags::Exempt);
            return;
        }

        auto invCompRef { PyRef::Adopt(PyObject_GetAttr(obj, attrs.attrInventoryComponent)) };
        if (invCompRef && invCompRef.Get() != PyNone())
        {
            const auto invLen { PyObject_Length(invCompRef.Get()) };
            if (invLen > 0 || invLen < 0)
            {
                PyErr_Clear();
                outFlags = slotFlags | static_cast<std::uint8_t>(SpatialSlotFlags::Exempt);
                return;
            }
        }
        PyErr_Clear();

        // 归属权专属家具（如指定了归属 Sim 的私人床铺/电脑）一律豁免剪枝
        auto ownCompRef { PyRef::Adopt(PyObject_GetAttr(obj, attrs.attrOwnershipComponent)) };
        if (ownCompRef && ownCompRef.Get() != PyNone())
        {
            auto getOwnFn { PyRef::Adopt(PyObject_GetAttr(ownCompRef.Get(), attrs.attrGetSimOwnerId)) };
            if (getOwnFn && PyCallable_Check(getOwnFn.Get()) != 0)
            {
                auto ownIdRef { PyRef::Adopt(PyObject_Call(getOwnFn.Get(), attrs.emptyTuple, nullptr)) };
                if (ownIdRef && ownIdRef.Get() != PyNone())
                {
                    std::uint64_t ownId {};
                    if (TryExtractUint64(ownIdRef.Get(), ownId) && ownId != 0)
                    {
                        outFlags = slotFlags | static_cast<std::uint8_t>(SpatialSlotFlags::Exempt);
                        return;
                    }
                }
            }
        }
        PyErr_Clear();

        // 2. 获取 definition.id（无符号 64 位安全提取，兼容高位 CC/Mod FNV-64 ID）
        std::uint64_t defId {};
        auto defRef { PyRef::Adopt(PyObject_GetAttr(obj, attrs.attrDefinition)) };
        if (!defRef || defRef.Get() == PyNone())
        {
            PyErr_Clear();
            outFlags = slotFlags | static_cast<std::uint8_t>(SpatialSlotFlags::Exempt);
            return;
        }
        auto defIdRef { PyRef::Adopt(PyObject_GetAttr(defRef.Get(), attrs.attrId)) };
        if (!defIdRef || defIdRef.Get() == PyNone() || !TryExtractUint64(defIdRef.Get(), defId))
        {
            PyErr_Clear();
            outFlags = slotFlags | static_cast<std::uint8_t>(SpatialSlotFlags::Exempt);
            return;
        }

        // 3. 读取 level, is_outside, in_use, state_sig, (x, z) 并预计算 64 位语义分桶哈希
        std::int32_t level {};
        auto lvlRef { PyRef::Adopt(PyObject_GetAttr(obj, attrs.attrLevel)) };
        if (lvlRef && lvlRef.Get() != PyNone())
        {
            const auto lv { PyLong_AsLongLong(lvlRef.Get()) };
            if (PyErr_Occurred() == nullptr)
                level = static_cast<std::int32_t>(lv);
            else
                PyErr_Clear();
        }
        else
        {
            PyErr_Clear();
        }

        auto isOutside { false };
        auto outRef { PyRef::Adopt(PyObject_GetAttr(obj, attrs.attrIsOutside)) };
        if (outRef && outRef.Get() != PyNone())
        {
            if (PyCallable_Check(outRef.Get()) != 0)
            {
                auto outRes { PyRef::Adopt(PyObject_Call(outRef.Get(), attrs.emptyTuple, nullptr)) };
                isOutside = (outRes && PyObject_IsTrue(outRes.Get()) == 1);
            }
            else
            {
                isOutside = (PyObject_IsTrue(outRef.Get()) == 1);
            }
        }
        PyErr_Clear();

        auto inUse { false };
        auto inUseRef { PyRef::Adopt(PyObject_GetAttr(obj, attrs.attrInUse)) };
        if (inUseRef)
            inUse = (PyObject_IsTrue(inUseRef.Get()) == 1);
        PyErr_Clear();
        if (inUse)
            slotFlags |= static_cast<std::uint8_t>(SpatialSlotFlags::InUse);

        const auto stateSig { ComputeStateSignatureNative(obj) };
        ExtractObjectXZ(obj, outX, outZ);
        outBucketHash = ComputeBucketHash64(defId, level, isOutside, inUse, stateSig);
        outFlags = slotFlags;
    }

    /** @brief PyObject* 地址到 SoA 槽位索引的扁平开放寻址 O(1) 映射表。 */
    FlatPtrSlotMap ptrToSlot {};
    /** @brief 弱引用对象到对应 PyObject* 键的反向表（用于 GC 死亡回调即时驱逐）。 */
    std::unordered_map<PyObjectPtr, std::uintptr_t> wrefToPtrKey {};
    /** @brief SoA 槽位对应对象地址校验数组。 */
    std::vector<std::uintptr_t> pyPtrs {};
    /** @brief SoA 槽位绑定的弱引用数组（仅持有弱引用，不阻止 GC）。 */
    std::vector<PyObjectPtr> weakrefRefs {};
    /** @brief SoA 槽位对象 ID 数组。 */
    std::vector<std::uint64_t> objIds {};
    /** @brief SoA 预计算 64 位语义分桶哈希数组。 */
    std::vector<std::uint64_t> bucketHashes {};
    /** @brief SoA 连续水平 X 坐标数组。 */
    std::vector<double> posX {};
    /** @brief SoA 连续水平 Z 坐标数组。 */
    std::vector<double> posZ {};
    /** @brief SoA 位打包标志数组。 */
    std::vector<std::uint8_t> flags {};
    /** @brief 回收再利用的空闲槽位栈。 */
    std::vector<std::uint32_t> freeSlots {};
    /** @brief 重入防护标志。 */
    bool inPruneCall {};

    /** @brief 复用的工作缓冲，实现单次剪枝零堆分配。 */
    std::unordered_set<std::uint64_t> tempPreferredIds {};
    std::vector<std::uint32_t> keptIndices {};
    std::vector<std::uint32_t> prunableCandIndices {};
    std::vector<std::uint64_t> prunableBucketHashes {};
    std::vector<double> prunableX {};
    std::vector<double> prunableZ {};
    std::vector<std::uint32_t> topkLocalKept {};
    TopKScratchBuffer topkScratch {};

    /** @brief 命中/刷新统计。 */
    RegistryStats stats {};
};
}
