#pragma once
// GCC requires attributes after the declaration's language-linkage specifier.
// The upstream Clang-oriented placement silently drops the weak alias in GCC.
// Retain hook overrides and direct calls to the original __imp__ entry point.
#define DEFINE_REX_FUNC(name) \
    extern "C" REX_FUNC(name) __attribute__((weak, noinline, alias("__imp__" #name))); \
    REX_EXTERN(__imp__##name)
