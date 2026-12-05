// Local XGI context/property state. No Xbox Live publication is claimed.
#include <array>
#include <cstdint>
#include <mutex>
#include <unordered_map>
#include <vector>
namespace ufc3::nx::xgi {
inline constexpr uint32_t kInvalid=0x80070057, kMissing=0x80070490, kLimit=0x8007000E;
struct User {
  std::unordered_map<uint32_t,uint32_t> contexts;
  std::unordered_map<uint32_t,std::vector<uint8_t>> properties;
};
class Store {
 public:
  template<class Read> uint32_t Dispatch(uint32_t message,uint32_t address,uint32_t length,Read read) {
    const uint32_t expected=message==0xB0006?24:message==0xB0007?28:0;
    if (!expected) return kMissing;
    if (!address || address>UINT32_MAX-(expected-1) || (length && length!=expected)) return kInvalid;
    std::array<uint8_t,28> bytes{};
    if (!read(address,bytes.data(),expected)) return kInvalid;
    auto be=[&](uint32_t p){return uint32_t(bytes[p])<<24|uint32_t(bytes[p+1])<<16|uint32_t(bytes[p+2])<<8|bytes[p+3];};
    const uint32_t user=be(0),id=be(16),value=be(20);
    if (user>=4) return kInvalid;
    std::vector<uint8_t> property;
    if (message==0xB0007) {
      const uint32_t pointer=be(24);
      if (value>4096 || (value && (!pointer || pointer>UINT32_MAX-(value-1)))) return kInvalid;
      property.resize(value);
      if (value && !read(pointer,property.data(),value)) return kInvalid;
    }
    std::lock_guard lock(mutex);
    auto& state=users[user];
    if (message==0xB0006) {
      if (!state.contexts.contains(id) && state.contexts.size()>=64) return kLimit;
      state.contexts[id]=value;
    } else {
      if (!state.properties.contains(id) && state.properties.size()>=64) return kLimit;
      state.properties[id]=std::move(property);
    }
    return 0;
  }
  bool Context(uint32_t user,uint32_t id,uint32_t& output) {
    std::lock_guard lock(mutex);if(user>=4)return false;
    const auto i=users[user].contexts.find(id);if(i==users[user].contexts.end())return false;
    output=i->second;return true;
  }
  bool Property(uint32_t user,uint32_t id,std::vector<uint8_t>& output) {
    std::lock_guard lock(mutex);if(user>=4)return false;
    const auto i=users[user].properties.find(id);if(i==users[user].properties.end())return false;
    output=i->second;return true;
  }
 private:
  std::mutex mutex;
  std::array<User,4> users;
};
}
