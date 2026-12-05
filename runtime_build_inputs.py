"""Baseline objects replaced by current-source providers in startup builds.

Both the linker and the emitted build inventory must use this same list.
"""
STARTUP_BASELINE_REPLACEMENTS = {
    'memory_access_switch': 'game/ports/switch/memory_access_switch.cpp',
    'sdk_memory_bridge': 'game/ports/switch/sdk_memory_bridge.cpp',
    'function_dispatcher': 'sdk-overlay-src/function_dispatcher_startup.cpp',
    'exception_switch': 'game/ports/switch/exception_switch.cpp',
    'exception_entry_switch': 'game/ports/switch/exception_entry_switch.S',
    'xmemory_switch': 'sdk-overlay-src/xmemory_switch.cpp',
}
