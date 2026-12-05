#pragma once
#include <stdint.h>

// Requested measurement conditions, not clock-setting commands.
static const uint32_t kTargetCpuHz = 2091000000u;
static const uint32_t kTargetGpuHz = 960000000u;
static const uint32_t kTargetEmcHz = 1600000000u;
static const uint32_t kUfcTitleId = 0x5451087Du;
static const char kGamePath[] = "sdmc:/switch/ufc3/game/default.xex";
static const char kLogPath[] = "sdmc:/switch/ufc3/diagnostic.txt";
