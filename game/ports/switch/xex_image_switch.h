#pragma once
#include <cstdint>
namespace rex::memory { class Memory; }
namespace rex::filesystem { class VirtualFileSystem; }
namespace ufc3::nx {
struct LoadedImage { uint32_t base = 0, size = 0, entry = 0; };
bool LoadOriginalXexImage(rex::memory::Memory& memory, rex::filesystem::VirtualFileSystem& filesystem,
                          const char* guest_path, LoadedImage& result);
}
