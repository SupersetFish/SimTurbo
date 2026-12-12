module;

#include <cstddef>
#include <cstdint>
#include <type_traits>
#include <utility>

export module BBXY.SimTurbo.CPythonAbi;

export namespace BBXY::SimTurbo
{
/**
 * @brief CPython 3.7.0 x64 Release 平台有符号尺寸类型。
 */
using PySsize = std::intptr_t;

/**
 * @brief CPython 3.7.0 x64 哈希值类型。
 */
using PyHash = std::intptr_t;

struct PyObject;
struct PyVarObject;
struct PyTypeObject;
struct PyThreadState;

/**
 * @brief 明确表达非拥有语义的裸指针别名模板。
 * @tparam T 指向的对象类型。
 */
template <typename T>
using RawPtr = std::add_pointer_t<T>;

/**
 * @brief 指向 CPython 对象的非拥有指针。
 */
using PyObjectPtr = RawPtr<PyObject>;

/**
 * @brief 指向 CPython 类型对象的非拥有指针。
 */
using PyTypePtr = RawPtr<PyTypeObject>;

/**
 * @brief 指向 CPython 线程状态的非拥有指针。
 */
using PyThreadStatePtr = RawPtr<PyThreadState>;

/**
 * @brief CPython C 函数签名（METH_VARARGS / METH_NOARGS）。
 */
using PyCFunction = auto(PyObjectPtr, PyObjectPtr) -> PyObjectPtr;

/**
 * @brief CPython C 函数指针类型。
 */
using PyCFunctionPtr = RawPtr<PyCFunction>;

/**
 * @brief CPython 析构回调类型。
 */
using DestructorFunc = auto(PyObjectPtr) -> void;

/**
 * @brief CPython 可调用对象 tp_call 回调类型。
 */
using TernaryFunc = auto(PyObjectPtr, PyObjectPtr, PyObjectPtr) -> PyObjectPtr;

/**
 * @brief CPython 描述符 tp_descr_get 回调类型。
 */
using DescrGetFunc = auto(PyObjectPtr, PyObjectPtr, PyObjectPtr) -> PyObjectPtr;

/**
 * @brief CPython 描述符 tp_descr_set 回调类型。
 */
using DescrSetFunc = auto(PyObjectPtr, PyObjectPtr, PyObjectPtr) -> int;

/**
 * @brief CPython 单参对象回调类型（tp_iter / tp_iternext）。
 */
using UnaryFunc = auto(PyObjectPtr) -> PyObjectPtr;

/**
 * @brief CPython 属性 Getter 回调类型。
 */
using GetterFunc = auto(PyObjectPtr, RawPtr<void>) -> PyObjectPtr;

/**
 * @brief CPython 属性 Setter 回调类型。
 */
using SetterFunc = auto(PyObjectPtr, PyObjectPtr, RawPtr<void>) -> int;

/**
 * @brief CPython 循环 GC 访问回调类型（visitproc）。
 */
using VisitProc = auto(PyObjectPtr, RawPtr<void>) -> int;

/**
 * @brief CPython 循环 GC 遍历槽回调类型（traverseproc）。
 */
using TraverseProc = auto(PyObjectPtr, RawPtr<VisitProc>, RawPtr<void>) -> int;

/**
 * @brief CPython 循环 GC 清理槽回调类型（inquiry）。
 */
using InquiryProc = auto(PyObjectPtr) -> int;

/**
 * @brief CPython 3.7.0 x64 Release 标准对象头（16 字节）。
 */
struct PyObject
{
    /** @brief 引用计数。 */
    PySsize obRefcnt;
    /** @brief 所属类型对象指针。 */
    PyTypePtr obType;
};

static_assert(sizeof(PyObject) == 16, "CPython 3.7 x64 Release PyObject must be 16 bytes.");

/**
 * @brief CPython 3.7.0 x64 Release 浮点数对象精确布局（24 字节）。
 */
struct PyFloatObject
{
    /** @brief 基础对象头（16 字节）。 */
    PyObject obBase;
    /** @brief IEEE-754 双精度浮点值（offset 16）。 */
    double obFval;
};

static_assert(sizeof(PyFloatObject) == 24, "CPython 3.7 x64 Release PyFloatObject must be 24 bytes.");
static_assert(offsetof(PyFloatObject, obFval) == 16, "PyFloatObject ob_fval offset mismatch.");

/**
 * @brief CPython 3.7.0 x64 Release 变长对象头（24 字节）。
 */
struct PyVarObject
{
    /** @brief 基础对象头。 */
    PyObject obBase;
    /** @brief 元素个数。 */
    PySsize obSize;
};

static_assert(sizeof(PyVarObject) == 24, "CPython 3.7 x64 Release PyVarObject must be 24 bytes.");

/**
 * @brief CPython 模块方法定义项。
 */
struct PyMethodDef
{
    /** @brief 方法名称。 */
    RawPtr<const char> mlName;
    /** @brief 方法函数指针。 */
    PyCFunctionPtr mlMeth;
    /** @brief 调用约定标志位。 */
    int mlFlags;
    /** @brief 方法文档字符串。 */
    RawPtr<const char> mlDoc;
};

/**
 * @brief CPython 属性访问器定义项。
 */
struct PyGetSetDef
{
    /** @brief 属性名。 */
    RawPtr<const char> name;
    /** @brief 读取器回调。 */
    RawPtr<GetterFunc> get;
    /** @brief 写入器回调。 */
    RawPtr<SetterFunc> set;
    /** @brief 属性文档。 */
    RawPtr<const char> doc;
    /** @brief 透传上下文指针。 */
    RawPtr<void> closure;
};

/**
 * @brief CPython 3.7 模块定义基础头。
 */
struct PyModuleDefBase
{
    /** @brief 基础对象头。 */
    PyObject obBase;
    /** @brief 模块初始化函数。 */
    RawPtr<auto() -> PyObjectPtr> mInit;
    /** @brief 模块索引。 */
    PySsize mIndex;
    /** @brief 模块字典拷贝。 */
    PyObjectPtr mCopy;
};

/**
 * @brief CPython 3.7 扩展模块定义结构。
 */
struct PyModuleDef
{
    /** @brief 模块基础头。 */
    PyModuleDefBase mBase;
    /** @brief 模块名。 */
    RawPtr<const char> mName;
    /** @brief 模块文档。 */
    RawPtr<const char> mDoc;
    /** @brief 模块每解释器状态大小（-1 表示全局状态）。 */
    PySsize mSize;
    /** @brief 导出方法表。 */
    RawPtr<PyMethodDef> mMethods;
    /** @brief 多阶段初始化槽位。 */
    RawPtr<void> mSlots;
    /** @brief GC 遍历回调。 */
    RawPtr<void> mTraverse;
    /** @brief GC 清理回调。 */
    RawPtr<void> mClear;
    /** @brief 模块释放回调。 */
    RawPtr<void> mFree;
};

/**
 * @brief CPython 3.7.0 缓冲协议视图结构。
 */
struct PyBuffer
{
    /** @brief 连续内存数据基址。 */
    RawPtr<void> buf;
    /** @brief 导出缓冲区的源对象。 */
    PyObjectPtr obj;
    /** @brief 总字节长度。 */
    PySsize len;
    /** @brief 单元素字节大小。 */
    PySsize itemSize;
    /** @brief 是否只读。 */
    int readonly;
    /** @brief 维度数量。 */
    int ndim;
    /** @brief struct 格式描述符。 */
    RawPtr<char> format;
    /** @brief 各维度尺寸。 */
    RawPtr<PySsize> shape;
    /** @brief 各维度步长。 */
    RawPtr<PySsize> strides;
    /** @brief 子偏移表。 */
    RawPtr<PySsize> subOffsets;
    /** @brief 内部保留字段。 */
    RawPtr<void> internal;
};

/**
 * @brief CPython 3.7.0 x64 Release 精确对齐的 PyTypeObject（严格 400 字节）。
 */
struct PyTypeObject
{
    /** @brief 变长对象头（offset 0, 24B）。 */
    PyVarObject obBase;
    /** @brief 类型名称（offset 24）。 */
    RawPtr<const char> tpName;
    /** @brief 基础实例大小（offset 32）。 */
    PySsize tpBasicsize;
    /** @brief 变长项大小（offset 40）。 */
    PySsize tpItemsize;
    /** @brief 析构函数（offset 48）。 */
    RawPtr<DestructorFunc> tpDealloc;
    /** @brief CPython 3.7 保留打印槽（offset 56）。 */
    RawPtr<void> tpPrint;
    /** @brief 旧版 getattr（offset 64）。 */
    RawPtr<void> tpGetattr;
    /** @brief 旧版 setattr（offset 72）。 */
    RawPtr<void> tpSetattr;
    /** @brief 异步方法表（offset 80）。 */
    RawPtr<void> tpAsAsync;
    /** @brief repr 方法（offset 88）。 */
    RawPtr<void> tpRepr;
    /** @brief 数值协议表（offset 96）。 */
    RawPtr<void> tpAsNumber;
    /** @brief 序列协议表（offset 104）。 */
    RawPtr<void> tpAsSequence;
    /** @brief 映射协议表（offset 112）。 */
    RawPtr<void> tpAsMapping;
    /** @brief 哈希函数（offset 120）。 */
    RawPtr<void> tpHash;
    /** @brief 可调用入口（offset 128）。 */
    RawPtr<TernaryFunc> tpCall;
    /** @brief str 方法（offset 136）。 */
    RawPtr<void> tpStr;
    /** @brief 现代 getattro（offset 144）。 */
    RawPtr<void> tpGetattro;
    /** @brief 现代 setattro（offset 152）。 */
    RawPtr<void> tpSetattro;
    /** @brief 缓冲协议表（offset 160）。 */
    RawPtr<void> tpAsBuffer;
    /** @brief 类型标志位（offset 168，Windows x64 unsigned long 为 4 字节）。 */
    unsigned long tpFlags;
    /** @brief 类型文档（offset 176）。 */
    RawPtr<const char> tpDoc;
    /** @brief GC 遍历（offset 184）。 */
    RawPtr<TraverseProc> tpTraverse;
    /** @brief GC 清理（offset 192）。 */
    RawPtr<InquiryProc> tpClear;
    /** @brief 富比较（offset 200）。 */
    RawPtr<void> tpRichcompare;
    /** @brief 弱引用链偏移（offset 208）。 */
    PySsize tpWeaklistoffset;
    /** @brief 迭代器构造（offset 216）。 */
    RawPtr<UnaryFunc> tpIter;
    /** @brief 迭代器步进（offset 224）。 */
    RawPtr<UnaryFunc> tpIternext;
    /** @brief 方法表（offset 232）。 */
    RawPtr<PyMethodDef> tpMethods;
    /** @brief 成员表（offset 240）。 */
    RawPtr<void> tpMembers;
    /** @brief GetSet 属性表（offset 248）。 */
    RawPtr<PyGetSetDef> tpGetset;
    /** @brief 基类指针（offset 256）。 */
    PyTypePtr tpBase;
    /** @brief 类型字典（offset 264）。 */
    PyObjectPtr tpDict;
    /** @brief 描述符读取协议（offset 272）。 */
    RawPtr<DescrGetFunc> tpDescrGet;
    /** @brief 描述符写入协议（offset 280）。 */
    RawPtr<DescrSetFunc> tpDescrSet;
    /** @brief 实例字典偏移（offset 288）。 */
    PySsize tpDictoffset;
    /** @brief 初始化槽（offset 296）。 */
    RawPtr<void> tpInit;
    /** @brief 内存分配槽（offset 304）。 */
    RawPtr<void> tpAlloc;
    /** @brief 构造槽（offset 312）。 */
    RawPtr<void> tpNew;
    /** @brief 释放槽（offset 320）。 */
    RawPtr<void> tpFree;
    /** @brief GC 判定槽（offset 328）。 */
    RawPtr<void> tpIsGc;
    /** @brief 基类元组（offset 336）。 */
    PyObjectPtr tpBases;
    /** @brief MRO 元组（offset 344）。 */
    PyObjectPtr tpMro;
    /** @brief 内部缓存（offset 352）。 */
    PyObjectPtr tpCache;
    /** @brief 子类列表（offset 360）。 */
    PyObjectPtr tpSubclasses;
    /** @brief 弱引用列表（offset 368）。 */
    PyObjectPtr tpWeaklist;
    /** @brief 析构槽（offset 376）。 */
    RawPtr<DestructorFunc> tpDel;
    /** @brief 版本标签（offset 384）。 */
    unsigned int tpVersionTag;
    /** @brief 终结器（offset 392）。 */
    RawPtr<DestructorFunc> tpFinalize;
};

static_assert(sizeof(PyTypeObject) == 400, "CPython 3.7 x64 Release PyTypeObject must be exactly 400 bytes.");
static_assert(offsetof(PyTypeObject, tpDealloc) == 48, "tp_dealloc offset mismatch.");
static_assert(offsetof(PyTypeObject, tpCall) == 128, "tp_call offset mismatch.");
static_assert(offsetof(PyTypeObject, tpGetattro) == 144, "tp_getattro offset mismatch.");
static_assert(offsetof(PyTypeObject, tpFlags) == 168, "tp_flags offset mismatch.");
static_assert(offsetof(PyTypeObject, tpDoc) == 176, "tp_doc offset mismatch.");
static_assert(offsetof(PyTypeObject, tpWeaklistoffset) == 208, "tp_weaklistoffset offset mismatch.");
static_assert(offsetof(PyTypeObject, tpIter) == 216, "tp_iter offset mismatch.");
static_assert(offsetof(PyTypeObject, tpIternext) == 224, "tp_iternext offset mismatch.");
static_assert(offsetof(PyTypeObject, tpGetset) == 248, "tp_getset offset mismatch.");
static_assert(offsetof(PyTypeObject, tpDescrGet) == 272, "tp_descr_get offset mismatch.");
static_assert(offsetof(PyTypeObject, tpDescrSet) == 280, "tp_descr_set offset mismatch.");
static_assert(offsetof(PyTypeObject, tpVersionTag) == 384, "tp_version_tag offset mismatch.");

/** @brief CPython 3.7 模块 ABI 版本号。 */
inline constexpr auto pyApiVersion { 1013 };

/** @brief PyMethodDef 调用约定：位置参数元组。 */
inline constexpr auto methVarargs { 0x0001 };

/** @brief PyMethodDef 调用约定：无参数。 */
inline constexpr auto methNoargs { 0x0004 };

/** @brief PyTypeObject 默认标志位（CPython 3.7：Py_TPFLAGS_HAVE_VERSION_TAG）。 */
inline constexpr unsigned long tpFlagsDefault { (1UL << 18) };

/** @brief PyTypeObject 版本号有效标志位（CPython 3.7：Py_TPFLAGS_VALID_VERSION_TAG；PyType_Modified 仅清除此位而不清零 tp_version_tag）。 */
inline constexpr unsigned long tpFlagsValidVersionTag { (1UL << 19) };

/** @brief PyTypeObject 循环 GC 标志位（CPython 3.7：Py_TPFLAGS_HAVE_GC）。 */
inline constexpr unsigned long tpFlagsHaveGc { (1UL << 14) };

/** @brief PyTypeObject 默认标志位 + 循环 GC 支持。 */
inline constexpr unsigned long tpFlagsDefaultGc { tpFlagsDefault | tpFlagsHaveGc };

/** @brief PyObject_GetBuffer 简易连续缓冲标志。 */
inline constexpr auto pyBufSimple { 0 };

/** @brief PyObject_GetBuffer 带格式描述符的缓冲标志（PyBUF_FORMAT）。 */
inline constexpr auto pyBufFormat { 0x0004 };

/** @brief PyObject_GetBuffer 维度形状标志（PyBUF_ND）。 */
inline constexpr auto pyBufNd { 0x0008 };

/** @brief PyObject_GetBuffer 步长标志（PyBUF_STRIDES）。 */
inline constexpr auto pyBufStrides { 0x0010 | pyBufNd };

/** @brief PyObject_GetBuffer C 连续布局标志（PyBUF_C_CONTIGUOUS）。 */
inline constexpr auto pyBufCContiguous { 0x0020 | pyBufStrides };

/** @brief PyObject_GetBuffer C 连续 + 格式描述符组合标志（严格校验维度与步长）。 */
inline constexpr auto pyBufCContiguousFormat { pyBufCContiguous | pyBufFormat };

/** @brief PyObject_RichCompareBool 小于比较操作符（CPython 3.7 Py_LT）。 */
inline constexpr auto pyLt { 0 };

/** @brief PyObject_RichCompareBool 相等比较操作符（CPython 3.7 Py_EQ）。 */
inline constexpr auto pyEq { 2 };

/** @brief CPython 3.7.0 python37_x64.dll 官方导出符号声明。 */
extern "C"
{
    __declspec(dllimport) extern PyObject _Py_NoneStruct;
    __declspec(dllimport) extern PyObject _Py_TrueStruct;
    __declspec(dllimport) extern PyObject _Py_FalseStruct;
    __declspec(dllimport) extern PyObjectPtr PyExc_TypeError;
    __declspec(dllimport) extern PyObjectPtr PyExc_ValueError;
    __declspec(dllimport) extern PyObjectPtr PyExc_RuntimeError;
    __declspec(dllimport) extern PyObjectPtr PyExc_AttributeError;
    __declspec(dllimport) extern PyObjectPtr PyExc_KeyError;
    __declspec(dllimport) extern PyTypeObject PyBaseObject_Type;
    __declspec(dllimport) extern PyTypeObject PyType_Type;
    __declspec(dllimport) extern PyTypeObject PyList_Type;
    __declspec(dllimport) extern PyTypeObject PyTuple_Type;
    __declspec(dllimport) extern PyTypeObject PyDict_Type;
    __declspec(dllimport) extern PyTypeObject PyFloat_Type;
    __declspec(dllimport) extern PyTypeObject PyLong_Type;
    __declspec(dllimport) extern PyTypeObject PySet_Type;
    __declspec(dllimport) extern PyTypeObject PyFrozenSet_Type;
    __declspec(dllimport) extern PyTypeObject PyClassMethod_Type;
    __declspec(dllimport) extern PyTypeObject PyMethod_Type;
    __declspec(dllimport) extern PyTypeObject PyMemberDescr_Type;
    __declspec(dllimport) extern PyTypeObject PyGetSetDescr_Type;
    __declspec(dllimport) extern PyTypeObject PyProperty_Type;
    __declspec(dllimport) extern PyTypeObject _PyWeakref_RefType;

    __declspec(dllimport) auto _Py_Dealloc(PyObjectPtr obj) -> void;

    __declspec(dllimport) auto PyModule_Create2(RawPtr<PyModuleDef> def, int apiVersion) -> PyObjectPtr;
    __declspec(dllimport) auto PyType_Ready(PyTypePtr type) -> int;
    __declspec(dllimport) auto PyType_GenericAlloc(PyTypePtr type, PySsize nitems) -> PyObjectPtr;
    __declspec(dllimport) auto PyObject_Free(RawPtr<void> ptr) -> void;
    __declspec(dllimport) auto PyObject_ClearWeakRefs(PyObjectPtr obj) -> void;
    __declspec(dllimport) auto PyObject_GC_Track(RawPtr<void> op) -> void;
    __declspec(dllimport) auto PyObject_GC_UnTrack(RawPtr<void> op) -> void;
    __declspec(dllimport) auto PyObject_GC_Del(RawPtr<void> op) -> void;

    __declspec(dllimport) auto PyEval_SaveThread() -> PyThreadStatePtr;
    __declspec(dllimport) auto PyEval_RestoreThread(PyThreadStatePtr state) -> void;

    __declspec(dllimport) auto PyDict_New() -> PyObjectPtr;
    __declspec(dllimport) auto PyDict_Copy(PyObjectPtr dict) -> PyObjectPtr;
    __declspec(dllimport) auto PyDict_GetItem(PyObjectPtr dict, PyObjectPtr key) -> PyObjectPtr;
    __declspec(dllimport) auto PyDict_GetItemWithError(PyObjectPtr dict, PyObjectPtr key) -> PyObjectPtr;
    __declspec(dllimport) auto PyDict_GetItemString(PyObjectPtr dict, RawPtr<const char> key) -> PyObjectPtr;
    __declspec(dllimport) auto PyDict_SetItem(PyObjectPtr dict, PyObjectPtr key, PyObjectPtr val) -> int;
    __declspec(dllimport) auto PyDict_Clear(PyObjectPtr dict) -> void;
    __declspec(dllimport) auto PyDict_Next(PyObjectPtr dict, RawPtr<PySsize> pos, RawPtr<PyObjectPtr> key, RawPtr<PyObjectPtr> val) -> int;
    __declspec(dllimport) auto PyDict_Size(PyObjectPtr dict) -> PySsize;
    __declspec(dllimport) auto PyDict_DelItem(PyObjectPtr dict, PyObjectPtr key) -> int;

    __declspec(dllimport) auto PyTuple_New(PySsize size) -> PyObjectPtr;
    __declspec(dllimport) auto PyTuple_Size(PyObjectPtr tuple) -> PySsize;
    __declspec(dllimport) auto PyTuple_GetItem(PyObjectPtr tuple, PySsize idx) -> PyObjectPtr;
    __declspec(dllimport) auto PyTuple_SetItem(PyObjectPtr tuple, PySsize idx, PyObjectPtr item) -> int;

    __declspec(dllimport) auto PyList_New(PySsize size) -> PyObjectPtr;
    __declspec(dllimport) auto PyList_Size(PyObjectPtr list) -> PySsize;
    __declspec(dllimport) auto PyList_GetItem(PyObjectPtr list, PySsize idx) -> PyObjectPtr;
    __declspec(dllimport) auto PyList_SetItem(PyObjectPtr list, PySsize idx, PyObjectPtr item) -> int;
    __declspec(dllimport) auto PyList_Append(PyObjectPtr list, PyObjectPtr item) -> int;

    __declspec(dllimport) auto PyLong_FromLongLong(long long val) -> PyObjectPtr;
    __declspec(dllimport) auto PyLong_AsLongLong(PyObjectPtr obj) -> long long;
    __declspec(dllimport) auto PyLong_AsUnsignedLongLong(PyObjectPtr obj) -> unsigned long long;
    __declspec(dllimport) auto PyLong_AsUnsignedLongLongMask(PyObjectPtr obj) -> unsigned long long;
    __declspec(dllimport) auto PyFloat_AsDouble(PyObjectPtr obj) -> double;
    __declspec(dllimport) auto PyFloat_FromDouble(double val) -> PyObjectPtr;
    __declspec(dllimport) auto PyUnicode_FromString(RawPtr<const char> str) -> PyObjectPtr;
    __declspec(dllimport) auto PyUnicode_InternFromString(RawPtr<const char> str) -> PyObjectPtr;
    __declspec(dllimport) auto PyBool_FromLong(long val) -> PyObjectPtr;

    __declspec(dllimport) auto PyObject_Call(PyObjectPtr callable, PyObjectPtr args, PyObjectPtr kwargs) -> PyObjectPtr;
    __declspec(dllimport) auto PyObject_CallFunctionObjArgs(PyObjectPtr callable, ...) -> PyObjectPtr;
    __declspec(dllimport) auto PyObject_CallMethod(PyObjectPtr obj, RawPtr<const char> name, RawPtr<const char> format, ...) -> PyObjectPtr;
    __declspec(dllimport) auto PyObject_GetAttr(PyObjectPtr obj, PyObjectPtr name) -> PyObjectPtr;
    __declspec(dllimport) auto PyObject_SetAttr(PyObjectPtr obj, PyObjectPtr name, PyObjectPtr val) -> int;
    __declspec(dllimport) auto PyObject_HasAttr(PyObjectPtr obj, PyObjectPtr name) -> int;
    __declspec(dllimport) auto PyObject_GetItem(PyObjectPtr obj, PyObjectPtr key) -> PyObjectPtr;
    __declspec(dllimport) auto _PyObject_GetDictPtr(PyObjectPtr obj) -> RawPtr<PyObjectPtr>;
    __declspec(dllimport) auto _PyType_Lookup(PyTypePtr type, PyObjectPtr name) -> PyObjectPtr;
    __declspec(dllimport) auto PyObject_IsTrue(PyObjectPtr obj) -> int;
    __declspec(dllimport) auto PyObject_Length(PyObjectPtr obj) -> PySsize;
    __declspec(dllimport) auto PyObject_GetIter(PyObjectPtr obj) -> PyObjectPtr;
    __declspec(dllimport) auto PyIter_Next(PyObjectPtr iter) -> PyObjectPtr;
    __declspec(dllimport) auto PyCallable_Check(PyObjectPtr obj) -> int;
    __declspec(dllimport) auto PyDict_Values(PyObjectPtr dict) -> PyObjectPtr;
    __declspec(dllimport) auto PySet_New(PyObjectPtr iterable) -> PyObjectPtr;
    __declspec(dllimport) auto PySet_Add(PyObjectPtr set, PyObjectPtr key) -> int;
    __declspec(dllimport) auto PySet_Size(PyObjectPtr anyset) -> PySsize;
    __declspec(dllimport) auto PySet_Contains(PyObjectPtr anyset, PyObjectPtr key) -> int;
    /** @brief CPython 3.7 集合扫描接口。返回借用引用，仅对保活的精确 frozenset 使用。 */
    __declspec(dllimport) auto _PySet_NextEntry(PyObjectPtr set, PySsize* pos, PyObjectPtr* key, PyHash* hash) -> int;
    __declspec(dllimport) auto PySequence_Contains(PyObjectPtr seq, PyObjectPtr value) -> int;
    __declspec(dllimport) auto PyNumber_Add(PyObjectPtr o1, PyObjectPtr o2) -> PyObjectPtr;
    __declspec(dllimport) auto PyObject_IsInstance(PyObjectPtr inst, PyObjectPtr cls) -> int;
    __declspec(dllimport) auto PyType_IsSubtype(PyTypePtr a, PyTypePtr b) -> int;
    __declspec(dllimport) auto PyObject_SelfIter(PyObjectPtr obj) -> PyObjectPtr;
    __declspec(dllimport) auto PyObject_RichCompareBool(PyObjectPtr o1, PyObjectPtr o2, int opid) -> int;
    __declspec(dllimport) auto PyObject_GetBuffer(PyObjectPtr exporter, RawPtr<PyBuffer> view, int flags) -> int;
    __declspec(dllimport) auto PyBuffer_Release(RawPtr<PyBuffer> view) -> void;

    __declspec(dllimport) auto PyMethod_New(PyObjectPtr func, PyObjectPtr self) -> PyObjectPtr;
    __declspec(dllimport) auto PyCFunction_NewEx(RawPtr<PyMethodDef> ml, PyObjectPtr self, PyObjectPtr module) -> PyObjectPtr;
    __declspec(dllimport) auto PyWeakref_NewRef(PyObjectPtr ob, PyObjectPtr callback) -> PyObjectPtr;
    __declspec(dllimport) auto PyWeakref_GetObject(PyObjectPtr ref) -> PyObjectPtr;
    __declspec(dllimport) auto PyModule_GetDict(PyObjectPtr mod) -> PyObjectPtr;

    __declspec(dllimport) auto PyArg_ParseTuple(PyObjectPtr args, RawPtr<const char> format, ...) -> int;
    __declspec(dllimport) auto Py_BuildValue(RawPtr<const char> format, ...) -> PyObjectPtr;

    __declspec(dllimport) auto PyErr_Occurred() -> PyObjectPtr;
    __declspec(dllimport) auto PyErr_ExceptionMatches(PyObjectPtr exc) -> int;
    __declspec(dllimport) auto PyErr_Clear() -> void;
    __declspec(dllimport) auto PyErr_NoMemory() -> PyObjectPtr;
    __declspec(dllimport) auto PyErr_SetString(PyObjectPtr exc, RawPtr<const char> msg) -> void;
    __declspec(dllimport) auto PyErr_Format(PyObjectPtr exc, RawPtr<const char> format, ...) -> PyObjectPtr;
}

/**
 * @brief 无溢出地从 Python 整数提取 64 位无符号整数（兼容 Sims 4 >= 2^63 的 FNV-64 ID 与负整数回退）。
 * @param obj 输入 Python 对象。
 * @param outVal 成功时写入的 uint64 值。
 * @returns 提取成功返回 true（失败时已清除异常）。
 */
[[nodiscard]] inline auto TryExtractUint64(PyObjectPtr obj, std::uint64_t& outVal) noexcept -> bool
{
    if (obj == nullptr)
        return false;
    const auto uVal { PyLong_AsUnsignedLongLong(obj) };
    if (uVal != static_cast<unsigned long long>(-1) || PyErr_Occurred() == nullptr)
    {
        outVal = static_cast<std::uint64_t>(uVal);
        return true;
    }
    PyErr_Clear();
    const auto sVal { PyLong_AsLongLong(obj) };
    if (sVal != -1 || PyErr_Occurred() == nullptr)
    {
        outVal = static_cast<std::uint64_t>(sVal);
        return true;
    }
    PyErr_Clear();
    return false;
}

/**
 * @brief 判断对象是否为 Python 类型对象（等价于 CPython PyType_Check）。
 */
[[nodiscard]] inline auto IsPyTypeObject(PyObjectPtr obj) noexcept -> bool
{
    return obj != nullptr && (obj->obType == &PyType_Type || PyType_IsSubtype(obj->obType, &PyType_Type) != 0);
}

/**
 * @brief 零调用开销地尝试从常见数值对象提取 double（PyFloat 直接读寄存器，PyLong 走转换）。
 * @param obj 输入对象指针。
 * @param outVal 成功时写入的双精度浮点值。
 * @returns 若为标准 float/int 且未发生错误返回 true，否则返回 false（并保证清除或未产生异常）。
 */
[[nodiscard]] inline auto TryFastExtractDouble(PyObjectPtr obj, double& outVal) noexcept -> bool
{
    if (obj == nullptr)
        return false;
    if (obj->obType == &PyFloat_Type)
    {
        outVal = reinterpret_cast<RawPtr<const PyFloatObject>>(obj)->obFval;
        return true;
    }
    if (obj->obType == &PyLong_Type)
    {
        const auto v { PyFloat_AsDouble(obj) };
        if (v == -1.0 && PyErr_Occurred() != nullptr)
        {
            PyErr_Clear();
            return false;
        }
        outVal = v;
        return true;
    }
    return false;
}

/**
 * @brief 判断对象是否为标准 set 或 frozenset（或其子类）。
 * @param obj 待检测对象。
 * @returns 若支持 O(1) PySet_Contains/PySet_Size 返回 true。
 */
[[nodiscard]] inline auto IsAnySetObject(PyObjectPtr obj) noexcept -> bool
{
    if (obj == nullptr)
        return false;
    auto* tp { obj->obType };
    return tp == &PySet_Type || tp == &PyFrozenSet_Type
        || PyType_IsSubtype(tp, &PySet_Type) != 0
        || PyType_IsSubtype(tp, &PyFrozenSet_Type) != 0;
}

/**
 * @brief 获取 CPython 全局 None 单例指针（非拥有）。
 * @returns Py_None 非拥有指针。
 */
[[nodiscard]] inline auto PyNone() noexcept -> PyObjectPtr
{
    return &_Py_NoneStruct;
}

/**
 * @brief 获取 CPython 全局 True 单例指针（非拥有）。
 * @returns Py_True 非拥有指针。
 */
[[nodiscard]] inline auto PyTrue() noexcept -> PyObjectPtr
{
    return &_Py_TrueStruct;
}

/**
 * @brief 获取 CPython 全局 False 单例指针（非拥有）。
 * @returns Py_False 非拥有指针。
 */
[[nodiscard]] inline auto PyFalse() noexcept -> PyObjectPtr
{
    return &_Py_FalseStruct;
}

/**
 * @brief 增加对象引用计数（忽略空指针）。
 * @param obj 目标对象指针。
 */
inline auto PyIncRef(PyObjectPtr obj) noexcept -> void
{
    if (obj != nullptr)
        ++obj->obRefcnt;
}

/**
 * @brief 减少对象引用计数并在归零时释放（忽略空指针）。
 * @param obj 目标对象指针。
 */
inline auto PyDecRef(PyObjectPtr obj) noexcept -> void
{
    if (obj != nullptr && --obj->obRefcnt == 0)
        _Py_Dealloc(obj);
}

/**
 * @brief 遵循 CPython Py_CLEAR 顺序（先置空再递减计数），防止析构回调重入导致二次释放。
 * @param field 目标字段引用。
 */
inline auto PyClear(PyObjectPtr& field) noexcept -> void
{
    auto* old { std::exchange(field, nullptr) };
    PyDecRef(old);
}

/**
 * @brief 遵循 CPython Py_VISIT 协议访问单个子对象引用。
 * @param obj 待访问子对象指针（可为 nullptr）。
 * @param visit GC 访问回调。
 * @param arg GC 回调透传上下文。
 * @returns 访问回调非零时透传该非零值，否则返回 0。
 */
[[nodiscard]] inline auto PyVisit(PyObjectPtr obj, RawPtr<VisitProc> visit, RawPtr<void> arg) noexcept -> int
{
    if (obj != nullptr)
    {
        const auto res { visit(obj, arg) };
        if (res != 0)
            return res;
    }
    return 0;
}

/**
 * @brief 返回带新增引用的 None 单例（用于 C-API 正常返回 None）。
 * @returns 拥有引用的 Py_None。
 */
[[nodiscard]] inline auto ReturnPyNone() noexcept -> PyObjectPtr
{
    auto* noneObj { PyNone() };
    PyIncRef(noneObj);
    return noneObj;
}

/**
 * @brief 独占拥有 CPython 对象引用的零开销 RAII 句柄，防止异常或早退导致引用计数泄漏。
 */
class PyRef final
{
public:
    /** @brief 默认构造空句柄。 */
    constexpr PyRef() noexcept = default;

    /**
     * @brief 从已有新引用构造句柄（接管所有权，不增加引用计数）。
     * @param owned 已拥有引用的指针。
     */
    constexpr explicit PyRef(PyObjectPtr owned) noexcept : ptr { owned } {}

    /** @brief 禁止拷贝，避免隐式引用计数操作。 */
    PyRef(const PyRef&) = delete;

    /** @brief 禁止拷贝赋值。 */
    auto operator=(const PyRef&) -> PyRef& = delete;

    /**
     * @brief 移动构造，转移引用所有权。
     * @param other 源句柄。
     */
    constexpr PyRef(PyRef&& other) noexcept : ptr { std::exchange(other.ptr, nullptr) } {}

    /**
     * @brief 移动赋值，先释放当前引用再接管新引用。
     * @param other 源句柄。
     * @returns 当前句柄引用。
     */
    auto operator=(PyRef&& other) noexcept -> PyRef&
    {
        if (this != &other)
        {
            auto* old { std::exchange(ptr, std::exchange(other.ptr, nullptr)) };
            PyDecRef(old);
        }
        return *this;
    }

    /** @brief 析构时自动递减引用计数。 */
    ~PyRef() noexcept
    {
        PyDecRef(ptr);
    }

    /**
     * @brief 从借用引用构造新拥有句柄（自动 PyIncRef）。
     * @param borrowed 借用指针。
     * @returns 拥有新引用的 PyRef。
     */
    [[nodiscard]] static auto Borrow(PyObjectPtr borrowed) noexcept -> PyRef
    {
        PyIncRef(borrowed);
        return PyRef { borrowed };
    }

    /**
     * @brief 接管已拥有引用（不递增计数）。
     * @param owned 已拥有指针。
     * @returns 接管后的 PyRef。
     */
    [[nodiscard]] static constexpr auto Adopt(PyObjectPtr owned) noexcept -> PyRef
    {
        return PyRef { owned };
    }

    /**
     * @brief 获取底层非拥有指针。
     * @returns 原始 PyObjectPtr。
     */
    [[nodiscard]] constexpr auto Get() const noexcept -> PyObjectPtr
    {
        return ptr;
    }

    /**
     * @brief 释放所有权并返回原始指针（常用于返回给 CPython 调用方）。
     * @returns 转移所有权后的 PyObjectPtr。
     */
    [[nodiscard]] constexpr auto Release() noexcept -> PyObjectPtr
    {
        return std::exchange(ptr, nullptr);
    }

    /**
     * @brief 销毁当前对象并重置为空或新拥有指针。
     * @param next 新的已拥有指针。
     */
    auto Reset(PyObjectPtr next = nullptr) noexcept -> void
    {
        auto* old { std::exchange(ptr, next) };
        PyDecRef(old);
    }

    /**
     * @brief 判断是否持有非空对象。
     * @returns 非空返回 true。
     */
    [[nodiscard]] constexpr explicit operator bool() const noexcept
    {
        return ptr != nullptr;
    }

private:
    /** @brief 托管的 CPython 对象指针。 */
    PyObjectPtr ptr {};
};

/**
 * @brief CPython 缓冲协议视图 RAII 守卫，保证离开作用域自动 PyBuffer_Release。
 */
class PyBufferGuard final
{
public:
    /** @brief 默认构造未绑定视图。 */
    constexpr PyBufferGuard() noexcept = default;

    /** @brief 禁止拷贝。 */
    PyBufferGuard(const PyBufferGuard&) = delete;
    auto operator=(const PyBufferGuard&) -> PyBufferGuard& = delete;

    /** @brief 析构时释放已获取的缓冲视图。 */
    ~PyBufferGuard() noexcept
    {
        if (acquired)
            PyBuffer_Release(&view);
    }

    /**
     * @brief 尝试从导出者对象获取简单只读连续缓冲区。
     * @param exporter 支持 buffer protocol 的对象（如 array('d') / memoryview / bytes）。
     * @returns 成功返回 true。
     */
    [[nodiscard]] auto Acquire(PyObjectPtr exporter, int flags = pyBufSimple) noexcept -> bool
    {
        if (acquired)
        {
            PyBuffer_Release(&view);
            acquired = false;
        }
        acquired = (PyObject_GetBuffer(exporter, &view, flags) == 0);
        return acquired;
    }

    /** @brief 显式提前释放已获取的缓冲视图。 */
    auto Release() noexcept -> void
    {
        if (acquired)
        {
            PyBuffer_Release(&view);
            acquired = false;
        }
    }

    /**
     * @brief 获取缓冲视图引用。
     * @returns 只读 PyBuffer 引用。
     */
    [[nodiscard]] constexpr auto View() const noexcept -> const PyBuffer&
    {
        return view;
    }

private:
    /** @brief 底层 CPython 缓冲视图。 */
    PyBuffer view {};
    /** @brief 是否已成功持有视图。 */
    bool acquired {};
};

/**
 * @brief CPython GIL 释放守卫：进入原生纯计算区时释放 GIL，离开作用域自动恢复。
 * @note 持有期间禁止访问任何 CPython API 或 PyObject 内存。
 */
class GilReleaseGuard final
{
public:
    /** @brief 构造并立即释放当前线程持有的 GIL。 */
    GilReleaseGuard() noexcept : savedState { PyEval_SaveThread() } {}

    /** @brief 禁止拷贝与移动。 */
    GilReleaseGuard(const GilReleaseGuard&) = delete;
    auto operator=(const GilReleaseGuard&) -> GilReleaseGuard& = delete;

    /** @brief 析构并恢复 GIL。 */
    ~GilReleaseGuard() noexcept
    {
        if (savedState != nullptr)
            PyEval_RestoreThread(savedState);
    }

private:
    /** @brief 保存的线程状态句柄。 */
    PyThreadStatePtr savedState {};
};

/**
 * @brief CPython 3.7 标准对象属性访问协议元数据（区分原生 object.__getattribute__ 与仅定义 __getattr__ 的 slot_tp_getattr_hook）。
 */
struct StandardGetattroInfo
{
    /** @brief "__getattribute__" 驻留字符串。 */
    PyObjectPtr attrGetattribute {};
    /** @brief PyBaseObject_Type 原生 __getattribute__ 描述符单例。 */
    PyObjectPtr baseGetattributeDescr {};
    /** @brief CPython 3.7 为仅定义 __getattr__ 的堆类型安装的唯一 slot_tp_getattr_hook 函数指针。 */
    RawPtr<void> slotTpGetattrHook {};

    /**
     * @brief 校验协议元数据全部初始化成功。
     * @returns 全部非空返回 true。
     */
    [[nodiscard]] constexpr auto IsReady() const noexcept -> bool
    {
        return attrGetattribute != nullptr && baseGetattributeDescr != nullptr && slotTpGetattrHook != nullptr;
    }
};

/**
 * @brief 获取并一次性探测 CPython 3.7 slot_tp_getattr_hook 精确函数地址与原生 __getattribute__ 描述符。
 * @note 构造一次性探针类型 type("_SimTurboGetattrProbe", (object,), {"__getattr__": object}) 并立即释放；
 *       先填满 basesRef 再分配后续对象，保证零 <NULL> 元组槽位跨越 GC 窗口。
 */
[[nodiscard]] inline auto GetStandardGetattroInfo() noexcept -> StandardGetattroInfo&
{
    static StandardGetattroInfo info {};
    if (info.slotTpGetattrHook == nullptr)
    {
        if (info.attrGetattribute == nullptr)
            info.attrGetattribute = PyUnicode_InternFromString("__getattribute__");
        if (info.attrGetattribute != nullptr && info.baseGetattributeDescr == nullptr)
            info.baseGetattributeDescr = _PyType_Lookup(&PyBaseObject_Type, info.attrGetattribute);
        if (info.attrGetattribute != nullptr && info.baseGetattributeDescr != nullptr)
        {
            auto basesRef { PyRef::Adopt(PyTuple_New(1)) };
            auto* baseObjType { reinterpret_cast<PyObjectPtr>(&PyBaseObject_Type) };
            if (basesRef)
            {
                PyIncRef(baseObjType);
                PyTuple_SetItem(basesRef.Get(), 0, baseObjType);
            }
            auto nameRef { PyRef::Adopt(PyUnicode_FromString("_SimTurboGetattrProbe")) };
            auto nsRef { PyRef::Adopt(PyDict_New()) };
            auto getattrKey { PyRef::Adopt(PyUnicode_FromString("__getattr__")) };
            if (basesRef && nameRef && nsRef && getattrKey)
            {
                if (PyDict_SetItem(nsRef.Get(), getattrKey.Get(), baseObjType) == 0)
                {
                    auto probeRef { PyRef::Adopt(PyObject_CallFunctionObjArgs(
                        reinterpret_cast<PyObjectPtr>(&PyType_Type),
                        nameRef.Get(),
                        basesRef.Get(),
                        nsRef.Get(),
                        nullptr
                    )) };
                    if (probeRef && IsPyTypeObject(probeRef.Get()))
                    {
                        auto* probeType { reinterpret_cast<PyTypePtr>(probeRef.Get()) };
                        if (probeType->tpGetattro != nullptr && probeType->tpGetattro != PyBaseObject_Type.tpGetattro)
                            info.slotTpGetattrHook = probeType->tpGetattro;
                    }
                    else
                    {
                        PyErr_Clear();
                    }
                }
                else
                {
                    PyErr_Clear();
                }
            }
            else
            {
                PyErr_Clear();
            }
        }
    }
    return info;
}

/**
 * @brief 判断实例类型是否保持标准 object.__getattribute__ 属性查找顺序（允许 EA ComponentContainer / ProxyObject 等仅定义 __getattr__ 的类型）。
 * @note 仅当调用方随后在实例 __dict__ 或类 MRO 上确有静态命中时才可短路（slot_tp_getattr_hook 仅在 AttributeError 时调用 __getattr__）；
 *       覆写 Python __getattribute__、自定义 C tp_getattro 及 type 元类实例均严格返回 false。
 */
[[nodiscard]] inline auto HasStandardObjectGetattro(PyTypePtr tp) noexcept -> bool
{
    if (tp == nullptr)
        return false;
    if (tp->tpGetattro == PyBaseObject_Type.tpGetattro)
        return true;
    const auto& info { GetStandardGetattroInfo() };
    if (info.slotTpGetattrHook != nullptr && tp->tpGetattro == info.slotTpGetattrHook)
        return _PyType_Lookup(tp, info.attrGetattribute) == info.baseGetattributeDescr;
    return false;
}

/**
 * @brief 纯 C 零 Python 回调读取对象静态属性（共享基础工具）。
 * @details 支持普通实例 __dict__、官方 PyMemberDescr_Type (__slots__)、非描述符类属性及仅定义 __getattr__ 的标准类；
 *          当 allowGetSet 为 true 时额外放行原生 C PyGetSetDescr_Type（如 EA C++ BaseSimInfo.age），
 *          但始终严格拒绝 Python @property / 自定义描述符 / 覆写 __getattribute__，杜绝回退前双重求值。
 *          若底层描述符抛非 AttributeError 异常，保留挂起异常并返回 false。
 */
[[nodiscard]] inline auto TryPeekStaticInstanceAttr(
    PyObjectPtr obj,
    PyObjectPtr attrName,
    PyRef& outVal,
    bool allowGetSet = false
) noexcept -> bool
{
    outVal.Reset();
    if (obj == nullptr || !HasStandardObjectGetattro(obj->obType))
        return false;
    auto* descr { _PyType_Lookup(obj->obType, attrName) };
    if (descr != nullptr && descr->obType != nullptr)
    {
        if (descr->obType->tpDescrGet != nullptr || descr->obType->tpDescrSet != nullptr)
        {
            const auto isSafeNativeDescr {
                descr->obType == &PyMemberDescr_Type
                || (allowGetSet && descr->obType == &PyGetSetDescr_Type)
            };
            if (isSafeNativeDescr && descr->obType->tpDescrGet != nullptr)
            {
                auto slotVal { PyRef::Adopt(descr->obType->tpDescrGet(
                    descr, obj, reinterpret_cast<PyObjectPtr>(obj->obType)
                )) };
                if (!slotVal)
                {
                    if (PyErr_Occurred() != nullptr && PyErr_ExceptionMatches(PyExc_AttributeError) != 0)
                        PyErr_Clear();
                    return false;
                }
                outVal = std::move(slotVal);
                return true;
            }
            return false;
        }
    }
    auto* dictPtr { _PyObject_GetDictPtr(obj) };
    if (dictPtr != nullptr && *dictPtr != nullptr)
    {
        auto* instVal { PyDict_GetItemWithError(*dictPtr, attrName) };
        if (instVal == nullptr && PyErr_Occurred() != nullptr)
        {
            PyErr_Clear();
            return false;
        }
        if (instVal != nullptr)
        {
            outVal = PyRef::Borrow(instVal);
            return true;
        }
    }
    if (descr != nullptr)
    {
        outVal = PyRef::Borrow(descr);
        return true;
    }
    return false;
}
}
