#include "portuguese_assets.inc"
bool VerifyPortugueseAssets() {
    std::array<uint8_t,16384> buffer{};
    for(const auto& asset:kPortugueseAssets) {
        const std::string path=std::string("sdmc:/switch/ufc3/game/DAT/ytx/PT/")+asset.name;
        FILE* file=std::fopen(path.c_str(),"rb");
        if(!file){REXLOG_ERROR("Portuguese text file missing: {}",path);return false;}
        sha256::SHA256 hash;uint64_t count=0;size_t got=0;
        while((got=std::fread(buffer.data(),1,buffer.size(),file))!=0){hash.add(buffer.data(),got);count+=got;}
        const bool good=!std::ferror(file)&&count==asset.bytes&&hash.getHash()==asset.sha256;
        std::fclose(file);
        if(!good){REXLOG_ERROR("Portuguese text file differs from original DAT: {}",path);return false;}
    }
    REXLOG_INFO("Original Portuguese text resources / language9 / unchanged YTX / full SHA256: PASS (30 files)");
    return true;
}
