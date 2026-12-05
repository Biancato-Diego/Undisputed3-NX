#pragma once
#include <stdint.h>
#include <stdio.h>
#include <string.h>

struct XexProbe {
    bool valid = false;
    bool has_title_id = false;
    uint32_t title_id = 0;
    uint32_t entry_point = 0;
    uint32_t image_base = 0;
    uint64_t file_size = 0;
    const char* error = "arquivo ausente";
};

static uint32_t ReadBE32(const unsigned char* p) {
    return (uint32_t(p[0]) << 24) | (uint32_t(p[1]) << 16) |
           (uint32_t(p[2]) << 8) | uint32_t(p[3]);
}

// Metadata probe only: no decryption, loading or execution of PPC code.
static XexProbe ProbeXex(const char* path) {
    XexProbe result;
    FILE* f = fopen(path, "rb");
    if (!f) return result;
    unsigned char header[24];
    if (fseek(f, 0, SEEK_END) != 0 || ftell(f) < 24) {
        result.error = "XEX truncado";
        fclose(f); return result;
    }
    result.file_size = static_cast<uint64_t>(ftell(f));
    rewind(f);
    if (fread(header, 1, sizeof(header), f) != sizeof(header) ||
        memcmp(header, "XEX2", 4) != 0) {
        result.error = "assinatura XEX2 ausente";
        fclose(f); return result;
    }
    const uint32_t count = ReadBE32(header + 20);
    const uint32_t image_offset = ReadBE32(header + 8);
    const uint64_t table_end = 24ull + uint64_t(count) * 8;
    if (count > 4096 || table_end > result.file_size ||
        image_offset < table_end || image_offset >= result.file_size) {
        result.error = "cabecalho XEX invalido";
        fclose(f); return result;
    }
    for (uint32_t i = 0; i < count; ++i) {
        unsigned char item[8];
        if (fseek(f, 24 + long(i) * 8, SEEK_SET) != 0 || fread(item, 1, 8, f) != 8) {
            result.error = "tabela XEX truncada";
            fclose(f); return result;
        }
        uint32_t key = ReadBE32(item), value = ReadBE32(item + 4);
        if (key == 0x00010100u) result.entry_point = value;
        if (key == 0x00010201u) result.image_base = value;
        if (key == 0x00040006u) {
            unsigned char execution[24];
            if (uint64_t(value) + sizeof(execution) > image_offset ||
                fseek(f, long(value), SEEK_SET) != 0 ||
                fread(execution, 1, sizeof(execution), f) != sizeof(execution)) {
                result.error = "execution info invalido";
                fclose(f); return result;
            }
            result.title_id = ReadBE32(execution + 12);
            result.has_title_id = true;
        }
    }
    result.valid = true;
    result.error = "ok (metadados; integridade nao verificada)";
    fclose(f);
    return result;
}
