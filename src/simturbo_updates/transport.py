"""One public HTTPS request, only after opt-in. No account, cookies, redirects or downloads.
The Windows game ships _ctypes and no _ssl. Use the system TLS stack with its default
certificate validation. Nothing from the response is ever passed to a URL or executed.
"""
import os

HOST = "api.github.com"
PATH = "/repos/SupersetFish/SimTurbo/releases/latest"
LIMIT = 262144


def fetch_latest():
    import _ctypes as c

    class UInt(c._SimpleCData):
        _type_ = "I"

    class Port(c._SimpleCData):
        _type_ = "H"

    class Handle(c._SimpleCData):
        _type_ = "P"

    class Text(c._SimpleCData):
        _type_ = "Z"

    class WinHTTP:
        pass

    library = WinHTTP()
    library._handle = c.LoadLibrary(os.path.join(os.environ["SystemRoot"], "System32", "winhttp.dll"))

    def bind(name, result, *parameters):
        class Function(c.CFuncPtr):
            _flags_ = c.FUNCFLAG_STDCALL
            _argtypes_ = parameters
            _restype_ = result
        return Function((name, library))

    handles = []

    def require(value):
        if not value:
            raise OSError("GitHub HTTPS request failed")
        return value

    try:
        close = bind("WinHttpCloseHandle", UInt, Handle)
        session = require(bind("WinHttpOpen", Handle, Text, UInt, Text, Text, UInt)(
            "SimTurbo-UpdateChecker", 0, None, None, 0))
        handles.append(session)
        require(bind("WinHttpSetTimeouts", UInt, Handle, UInt, UInt, UInt, UInt)(
            session, 4000, 4000, 4000, 6000))
        connection = require(bind("WinHttpConnect", Handle, Handle, Text, Port, UInt)(
            session, HOST, 443, 0))
        handles.append(connection)
        request = require(bind("WinHttpOpenRequest", Handle, Handle, Text, Text, Text, Text, Handle, UInt)(
            connection, "GET", PATH, None, None, None, 0x00800000))  # WINHTTP_FLAG_SECURE
        handles.append(request)
        disabled = UInt(1 | 2 | 4)  # cookies, redirects, automatic authentication
        require(bind("WinHttpSetOption", UInt, Handle, UInt, Handle, UInt)(
            request, 63, c.addressof(disabled), c.sizeof(disabled)))
        require(bind("WinHttpSendRequest", UInt, Handle, Text, UInt, Handle, UInt, UInt, Handle)(
            request, None, 0, None, 0, 0, None))
        require(bind("WinHttpReceiveResponse", UInt, Handle, Handle)(request, None))
        status = UInt()
        length = UInt(c.sizeof(status))
        require(bind("WinHttpQueryHeaders", UInt, Handle, UInt, Text, Handle, Handle, Handle)(
            request, 19 | 0x20000000, None, c.addressof(status), c.addressof(length), None))
        if status.value != 200:
            raise OSError("HTTP {}".format(status.value))
        read = bind("WinHttpReadData", UInt, Handle, Handle, UInt, Handle)
        buffer = (UInt * 2048)()
        size = UInt()
        data = bytearray()
        while True:
            require(read(request, c.addressof(buffer), c.sizeof(buffer), c.addressof(size)))
            if not size.value:
                return data.decode("utf8")
            if len(data) + size.value > LIMIT:
                raise ValueError("Oversized release metadata")
            data.extend(bytes(buffer)[:size.value])
    finally:
        for handle in reversed(handles):
            close(handle)
        c.FreeLibrary(library._handle)
