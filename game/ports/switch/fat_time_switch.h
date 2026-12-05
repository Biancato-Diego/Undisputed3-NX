#pragma once
#include <chrono>
#include <cstdint>
#include <ctime>

namespace ufc3::nx {
// UTC conversion for the bounded fields decoded from FAT timestamps. Adding
// day/hour/minute/second offsets preserves timegm's normalization, including
// zero month/day encodings, without changing the process timezone.
constexpr int64_t FatCalendarUtc(const std::tm& value) {
    if (value.tm_year < 80 || value.tm_year > 207 || value.tm_mon < -1 || value.tm_mon > 14 ||
        value.tm_mday < 0 || value.tm_mday > 31 || value.tm_hour < 0 || value.tm_hour > 31 ||
        value.tm_min < 0 || value.tm_min > 63 || value.tm_sec < 0 || value.tm_sec > 62) return -1;
    int year = value.tm_year + 1900, month = value.tm_mon;
    if (month < 0) { month += 12; --year; }
    else if (month >= 12) { month -= 12; ++year; }
    using namespace std::chrono;
    const auto first = sys_days{std::chrono::year{year} / std::chrono::month{unsigned(month + 1)} / 1};
    return duration_cast<seconds>(first.time_since_epoch()).count() +
        int64_t(value.tm_mday - 1) * 86400 + int64_t(value.tm_hour) * 3600 +
        int64_t(value.tm_min) * 60 + value.tm_sec;
}
constexpr std::tm FatCalendar(int year, int month, int day, int hour = 0, int minute = 0, int second = 0) {
    std::tm result{};
    result.tm_year = year - 1900; result.tm_mon = month - 1; result.tm_mday = day;
    result.tm_hour = hour; result.tm_min = minute; result.tm_sec = second;
    return result;
}
static_assert(FatCalendarUtc(FatCalendar(1980, 1, 1)) == 315532800);
static_assert(FatCalendarUtc(FatCalendar(2000, 2, 29)) == 951782400);
static_assert(FatCalendarUtc(FatCalendar(2100, 2, 29)) == FatCalendarUtc(FatCalendar(2100, 3, 1)));
static_assert(FatCalendarUtc(FatCalendar(2026, 11, 1, 23, 59, 62)) == FatCalendarUtc(FatCalendar(2026, 11, 2, 0, 0, 2)));
static_assert(FatCalendarUtc(FatCalendar(1980, 0, 0)) == 312768000);
}
