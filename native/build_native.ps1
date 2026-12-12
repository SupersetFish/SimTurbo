#Requires -Version 5.1
<#
.SYNOPSIS
  自动生成 CPython 3.7 导入库，并使用 MSVC C++23 + AVX2 编译 simturbo_native_x64.pyd。
#>
param(
    [string]$PythonDllName = 'python37_x64.dll',
    [string]$OutPydPath = ''
)
$ErrorActionPreference = 'Stop'

$NativeDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RootDir = Split-Path -Parent $NativeDir
$BuildDir = Join-Path $NativeDir 'build'
$DistDir = Join-Path $RootDir 'dist'

New-Item -ItemType Directory -Path $BuildDir -Force | Out-Null
New-Item -ItemType Directory -Path $DistDir -Force | Out-Null

# 1. 仅在发现 LF 时规范为 UTF-8 + CRLF，避免无谓刷新文件时间戳
foreach ($f in @('CPythonAbi.ixx', 'SpatialKernel.ixx', 'FastCache.ixx', 'LotSpatialRegistry.ixx', 'PostureHeuristic.ixx', 'FastDispatch.ixx', 'FastGraphSearch.ixx', 'FastEvalKernel.ixx', 'FastAopPipeline.ixx', 'TimelineEngine.ixx', 'ModuleEntry.cpp')) {
    $fp = Join-Path $NativeDir $f
    $txt = [IO.File]::ReadAllText($fp, [Text.UTF8Encoding]::new($false))
    $norm = $txt -replace "`r?`n", "`r`n"
    if ($norm -cne $txt) {
        [IO.File]::WriteAllText($fp, $norm, [Text.UTF8Encoding]::new($false))
    }
}

# 2. 生成 CPython 3.7 .def（仅导出本扩展引用的 CPython 3.7 标准符号）
$DefStem = [IO.Path]::GetFileNameWithoutExtension($PythonDllName)
$DefPath = Join-Path $BuildDir "$DefStem.def"
$LibPath = Join-Path $BuildDir "$DefStem.lib"
$DefContent = @"
LIBRARY $PythonDllName
EXPORTS
    _Py_NoneStruct DATA
    _Py_TrueStruct DATA
    _Py_FalseStruct DATA
    PyExc_TypeError DATA
    PyExc_ValueError DATA
    PyExc_RuntimeError DATA
    PyExc_AttributeError DATA
    PyExc_KeyError DATA
    PyBaseObject_Type DATA
    PyType_Type DATA
    PyList_Type DATA
    PyTuple_Type DATA
    PyDict_Type DATA
    PyFloat_Type DATA
    PyLong_Type DATA
    PySet_Type DATA
    PyFrozenSet_Type DATA
    PyClassMethod_Type DATA
    PyMethod_Type DATA
    PyMemberDescr_Type DATA
    PyGetSetDescr_Type DATA
    PyProperty_Type DATA
    _PyWeakref_RefType DATA
    _Py_Dealloc
    PyModule_Create2
    PyType_Ready
    PyType_GenericAlloc
    PyObject_Free
    PyObject_ClearWeakRefs
    PyObject_GC_Track
    PyObject_GC_UnTrack
    PyObject_GC_Del
    PyCFunction_NewEx
    PyWeakref_NewRef
    PyWeakref_GetObject
    PyEval_SaveThread
    PyEval_RestoreThread
    PyDict_New
    PyDict_Copy
    PyDict_GetItem
    PyDict_GetItemWithError
    PyDict_GetItemString
    PyDict_SetItem
    PyDict_Clear
    PyDict_Next
    PyDict_Size
    PyDict_DelItem
    PyDict_Values
    PyTuple_New
    PyTuple_Size
    PyTuple_GetItem
    PyTuple_SetItem
    PyList_New
    PyList_Size
    PyList_GetItem
    PyList_SetItem
    PyList_Append
    PyLong_FromLongLong
    PyLong_AsLongLong
    PyLong_AsUnsignedLongLong
    PyLong_AsUnsignedLongLongMask
    PyFloat_AsDouble
    PyFloat_FromDouble
    PyUnicode_FromString
    PyUnicode_InternFromString
    PyBool_FromLong
    PyObject_Call
    PyObject_CallFunctionObjArgs
    PyObject_CallMethod
    PyObject_GetAttr
    PyObject_SetAttr
    PyObject_HasAttr
    PyObject_GetItem
    _PyObject_GetDictPtr
    _PyType_Lookup
    PyObject_IsTrue
    PyObject_Length
    PyObject_GetIter
    PyIter_Next
    PyCallable_Check
    PySet_New
    PySet_Add
    PySet_Size
    PySet_Contains
    _PySet_NextEntry
    PySequence_Contains
    PyNumber_Add
    PyObject_IsInstance
    PyType_IsSubtype
    PyObject_SelfIter
    PyObject_RichCompareBool
    PyObject_GetBuffer
    PyBuffer_Release
    PyMethod_New
    PyModule_GetDict
    PyArg_ParseTuple
    Py_BuildValue
    PyErr_Occurred
    PyErr_ExceptionMatches
    PyErr_Clear
    PyErr_NoMemory
    PyErr_SetString
    PyErr_Format
"@
[IO.File]::WriteAllText($DefPath, $DefContent, [Text.UTF8Encoding]::new($false))

# 3. 定位 Visual Studio 64 位 C++ 编译环境并生成 .lib + 编译 C++23 命名模块与 .pyd
#    说明：
#      - 使用 /MT 静态链接 CRT，彻底消除玩家机器缺少新版 MSVCP140.dll 导致的加载失败或崩溃；
#      - 仅对 SIMD 数值核 SpatialKernel.ixx 与 PostureHeuristic.ixx 启用 /arch:AVX2；
#      - 入口 ModuleEntry.cpp 等保持标准 x64 SSE2，使 PyInit_* 能先执行 CPUID + XGETBV 安全校验 AVX2，
#        在老旧非 AVX2 CPU 上优雅回退纯 Python 而绝不触发 0xC000001D 非法指令硬崩！
$VsWhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
$VsPath = & $VsWhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (-not $VsPath) { $VsPath = & $VsWhere -latest -products * -property installationPath }
if (-not $VsPath) { throw "Visual Studio installation not found." }
$VcVars = Join-Path $VsPath 'VC\Auxiliary\Build\vcvars64.bat'
if (-not (Test-Path $VcVars)) { throw "vcvars64.bat not found at $VcVars" }

$OutPyd = if ($OutPydPath) { $OutPydPath } else { Join-Path $DistDir 'simturbo_native_x64.pyd' }
$OutPydDir = Split-Path -Parent $OutPyd
if ($OutPydDir) { New-Item -ItemType Directory -Path $OutPydDir -Force | Out-Null }
$CmdBat = Join-Path $BuildDir 'compile.cmd'
$BatBody = @"
@echo off
chcp 65001 >nul
call "$VcVars" >nul
if errorlevel 1 exit /b 1
lib /NOLOGO /MACHINE:X64 /DEF:"$DefPath" /OUT:"$LibPath"
if errorlevel 1 exit /b 1
cd /d "$BuildDir"
cl /nologo /std:c++latest /O2 /Oi /Ot /MT /EHsc /utf-8 /W4 /WX /c /interface /TP "$NativeDir\CPythonAbi.ixx" /FoCPythonAbi.obj /ifcOutput CPythonAbi.ifc
if errorlevel 1 exit /b 1
cl /nologo /std:c++latest /O2 /Oi /Ot /arch:AVX2 /MT /EHsc /utf-8 /W4 /WX /c /interface /TP "$NativeDir\SpatialKernel.ixx" /FoSpatialKernel.obj /ifcOutput SpatialKernel.ifc
if errorlevel 1 exit /b 1
cl /nologo /std:c++latest /O2 /Oi /Ot /MT /EHsc /utf-8 /W4 /WX /c /interface /TP /reference BBXY.SimTurbo.CPythonAbi=CPythonAbi.ifc "$NativeDir\FastCache.ixx" /FoFastCache.obj /ifcOutput FastCache.ifc
if errorlevel 1 exit /b 1
cl /nologo /std:c++latest /O2 /Oi /Ot /MT /EHsc /utf-8 /W4 /WX /c /interface /TP /reference BBXY.SimTurbo.CPythonAbi=CPythonAbi.ifc /reference BBXY.SimTurbo.SpatialKernel=SpatialKernel.ifc "$NativeDir\LotSpatialRegistry.ixx" /FoLotSpatialRegistry.obj /ifcOutput LotSpatialRegistry.ifc
if errorlevel 1 exit /b 1
cl /nologo /std:c++latest /O2 /Oi /Ot /arch:AVX2 /MT /EHsc /utf-8 /W4 /WX /c /interface /TP /reference BBXY.SimTurbo.CPythonAbi=CPythonAbi.ifc /reference BBXY.SimTurbo.SpatialKernel=SpatialKernel.ifc "$NativeDir\PostureHeuristic.ixx" /FoPostureHeuristic.obj /ifcOutput PostureHeuristic.ifc
if errorlevel 1 exit /b 1
cl /nologo /std:c++latest /O2 /Oi /Ot /MT /EHsc /utf-8 /W4 /WX /c /interface /TP /reference BBXY.SimTurbo.CPythonAbi=CPythonAbi.ifc "$NativeDir\FastDispatch.ixx" /FoFastDispatch.obj /ifcOutput FastDispatch.ifc
if errorlevel 1 exit /b 1
cl /nologo /std:c++latest /O2 /Oi /Ot /MT /EHsc /utf-8 /W4 /WX /c /interface /TP /reference BBXY.SimTurbo.CPythonAbi=CPythonAbi.ifc "$NativeDir\FastGraphSearch.ixx" /FoFastGraphSearch.obj /ifcOutput FastGraphSearch.ifc
if errorlevel 1 exit /b 1
cl /nologo /std:c++latest /O2 /Oi /Ot /MT /EHsc /utf-8 /W4 /WX /c /interface /TP /reference BBXY.SimTurbo.CPythonAbi=CPythonAbi.ifc "$NativeDir\FastEvalKernel.ixx" /FoFastEvalKernel.obj /ifcOutput FastEvalKernel.ifc
if errorlevel 1 exit /b 1
cl /nologo /std:c++latest /O2 /Oi /Ot /MT /EHsc /utf-8 /W4 /WX /c /interface /TP /reference BBXY.SimTurbo.CPythonAbi=CPythonAbi.ifc "$NativeDir\FastAopPipeline.ixx" /FoFastAopPipeline.obj /ifcOutput FastAopPipeline.ifc
if errorlevel 1 exit /b 1
cl /nologo /std:c++latest /O2 /Oi /Ot /MT /EHsc /utf-8 /W4 /WX /c /interface /TP /reference BBXY.SimTurbo.CPythonAbi=CPythonAbi.ifc "$NativeDir\TimelineEngine.ixx" /FoTimelineEngine.obj /ifcOutput TimelineEngine.ifc
if errorlevel 1 exit /b 1
cl /nologo /std:c++latest /O2 /Oi /Ot /MT /EHsc /utf-8 /W4 /WX /c /TP /reference BBXY.SimTurbo.CPythonAbi=CPythonAbi.ifc /reference BBXY.SimTurbo.SpatialKernel=SpatialKernel.ifc /reference BBXY.SimTurbo.FastCache=FastCache.ifc /reference BBXY.SimTurbo.LotSpatialRegistry=LotSpatialRegistry.ifc /reference BBXY.SimTurbo.PostureHeuristic=PostureHeuristic.ifc /reference BBXY.SimTurbo.FastDispatch=FastDispatch.ifc /reference BBXY.SimTurbo.FastGraphSearch=FastGraphSearch.ifc /reference BBXY.SimTurbo.FastEvalKernel=FastEvalKernel.ifc /reference BBXY.SimTurbo.FastAopPipeline=FastAopPipeline.ifc /reference BBXY.SimTurbo.TimelineEngine=TimelineEngine.ifc "$NativeDir\ModuleEntry.cpp" /FoModuleEntry.obj
if errorlevel 1 exit /b 1
link /NOLOGO /DLL /OPT:REF /OPT:ICF /IMPLIB:"$BuildDir\simturbo_native_x64.lib" /OUT:"$OutPyd" CPythonAbi.obj ModuleEntry.obj FastCache.obj LotSpatialRegistry.obj FastDispatch.obj FastGraphSearch.obj FastEvalKernel.obj FastAopPipeline.obj TimelineEngine.obj SpatialKernel.obj PostureHeuristic.obj "$LibPath" kernel32.lib
if errorlevel 1 exit /b 1
"@
[IO.File]::WriteAllText($CmdBat, $BatBody, [Text.UTF8Encoding]::new($false))

& cmd.exe /c "`"$CmdBat`""
if ($LASTEXITCODE -ne 0) {
    throw "MSVC C++23 native build failed with exit code $LASTEXITCODE"
}
$fi = Get-Item $OutPyd
Write-Output "[NATIVE BUILD OK] $($fi.FullName) ($($fi.Length) bytes)"
