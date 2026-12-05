#pragma once
#include <rex/memory/utils.h>
namespace rex::memory::nx {
uint8_t* MappingBase(FileMappingHandle handle);
bool ReleaseMappingPages(FileMappingHandle handle);
bool IsGuestReservation(void* address, size_t length);
}
