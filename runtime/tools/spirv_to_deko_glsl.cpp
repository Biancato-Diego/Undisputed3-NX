// Offline adapter for the pinned SDK's SPIRV-Cross conversion, shared with its
// Switch renderer. The resulting GLSL still requires uam compilation.
#include <rex/ui/deko3d/glsl.h>
#include <cstdint>
#include <cstdlib>
#include <cstdio>
#include <fstream>
#include <stdexcept>
#include <vector>

int main(int argc, char** argv) try {
    if (argc != 3 && argc != 5) throw std::runtime_error("Expected input.spv output.glsl [specialization outputs]");
    std::ifstream input(argv[1], std::ios::binary | std::ios::ate);
    const auto length = input.tellg();
    if (!input || length < 20 || length > 64 * 1024 * 1024 || length % 4)
        throw std::runtime_error("Invalid SPIR-V input size");
    std::vector<uint32_t> words(static_cast<size_t>(length) / 4);
    input.seekg(0);
    if (!input.read(reinterpret_cast<char*>(words.data()), length))
        throw std::runtime_error("Incomplete SPIR-V read");
    // UBO constants + original texture inverse-size path. The optional NFS
    // approximations for shadows/blur are deliberately absent.
    const uint32_t specialization=argc==5?uint32_t(std::strtoul(argv[3],nullptr,0)):((1u<<8)|(1u<<9));
    const uint32_t outputs=argc==5?uint32_t(std::strtoul(argv[4],nullptr,0)):~0u;
    const auto shader = rex::deko3d::SpirvAGlsl(words, specialization, outputs);
    if (shader.glsl.empty()) throw std::runtime_error(shader.error);
    std::ofstream output(argv[2], std::ios::binary);
    if (!output.write(shader.glsl.data(), shader.glsl.size()) || !output.flush())
        throw std::runtime_error("Incomplete GLSL output");
    for (const auto& warning : shader.avisos) std::fprintf(stderr, "warning: %s\n", warning.c_str());
    std::printf("stage=%s ubos=%08X textures=%08X varyings=%08X warnings=%zu\n",
                shader.vertices ? "vertex" : "pixel", shader.ubos, shader.texturas,
                shader.interpoladores, shader.avisos.size());
    return 0;
} catch (const std::exception& error) {
    std::fprintf(stderr, "%s\n", error.what());
    return 1;
}
