"""Device drivers. Every driver can connect, read and list tags. None of them can write: there is no write
method anywhere in the agent, and the PLC libraries' own write commands are switched off on every connection
(see refuse_writes). tests/test_agent.py fails if a write call ever appears in this package."""


class ReadError(Exception):
    """A single tag couldn't be read (wrong name, wrong type, PLC said no)."""


def _refuse(*_a, **_k):
    raise PermissionError("The Bin to Bottle agent only reads from equipment.")


def refuse_writes(obj, names):
    """Switch off a library's write commands on this connection, as a second guard. Objects that don't allow
    replacing methods (pylogix uses __slots__) get a read-only version of their own class instead."""
    names = [n for n in names if hasattr(obj, n)]
    try:
        for n in names:
            setattr(obj, n, _refuse)
    except AttributeError:
        cls = type(obj)
        obj.__class__ = type("ReadOnly" + cls.__name__, (cls,), {"__slots__": (), **{n: _refuse for n in names}})
    for n in names:  # never carry on unless every write command is ours (checked without calling anything)
        f = getattr(obj, n)
        if getattr(f, "__func__", f) is not _refuse:
            raise RuntimeError(f"Couldn't switch off {type(obj).__name__}.{n}; refusing to connect.")
    return obj


class Driver:
    """Base class. address is what the person typed in the app; options holds driver settings."""

    def __init__(self, address, options=None):
        self.address = address
        self.options = options or {}

    def connect(self):
        raise NotImplementedError

    def read(self, tags):
        """Return {tag: value or ReadError} for every tag asked for."""
        raise NotImplementedError

    def discover(self):
        """Return [{"name", "type", "dims"}] for the tags on the device, or [] if it can't list them."""
        return []

    def close(self):
        pass


def make(driver, address, options=None):
    if driver in ("logix", "micro800"):
        from .logix import LogixDriver
        return LogixDriver(address, dict(options or {}, micro800=(driver == "micro800") or (options or {}).get("micro800", False)))
    if driver == "slc":
        from .slc import SLCDriver
        return SLCDriver(address, options)
    if driver == "modbus":
        from .modbus import ModbusDriver
        return ModbusDriver(address, options)
    if driver == "opcua":
        from .opcua import OPCUADriver
        return OPCUADriver(address, options)
    if driver == "simulate":
        from .simulate import SimulatedDriver
        return SimulatedDriver(address, options)
    raise ValueError(f"Unknown driver {driver!r}")
