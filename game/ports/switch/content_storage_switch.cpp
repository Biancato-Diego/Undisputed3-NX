// XAM content ABI adapted from the ReXGlue/Xenia SDK (BSD, Copyright Ben Vanik).
// Logical device1 is this application's writable SD storage, with real capacity.
#include <switch.h>
#include <rex/hook.h>
#include <rex/kernel/xam/private.h>
#include <rex/system/kernel_state.h>
#include <rex/system/xam/content_manager.h>
#include <rex/system/xam/user_profile.h>
#include <rex/system/xenumerator.h>
#include <rex/system/xevent.h>
#include <rex/system/xfile.h>
#include <rex/system/xio.h>
#include <rex/filesystem/devices/host_path_entry.h>
#include <rex/thread.h>
#include <algorithm>
#include <atomic>
#include <cstdio>
#include <cstring>
#include <functional>
#include <memory>
#include <mutex>

namespace ufc3::nx {
bool FlushNativeStoragePath(const std::filesystem::path&,bool);
}
namespace {
using namespace rex;
using namespace rex::system;
using namespace rex::system::xam;
constexpr uint32_t kSdDevice=1,kDiskFull=112;
std::recursive_mutex storage_mutex;
thread_local std::unique_ptr<ContentManager> probe_manager;
thread_local std::string probe_root;
std::atomic<unsigned> probe_serial{0};
ContentManager* Manager() {return probe_manager?probe_manager.get():REX_KERNEL_STATE()->content_manager();}
std::string StorageRoot() {return probe_manager?probe_root:"sdmc:/switch/ufc3/user";}
bool Range(uint32_t address,uint32_t size,bool write) {
    if(!address||!size||uint64_t(address)+size>0x100000000ull)return false;
    auto* memory=REX_KERNEL_MEMORY();auto* heap=memory->LookupHeap(address);
    if(!heap||memory->LookupHeap(address+size-1)!=heap)return false;
    const auto want=write?memory::PageAccess::kReadWrite:memory::PageAccess::kReadOnly;
    return (uint32_t(heap->QueryRangeAccess(address,address+size-1))&uint32_t(want))==uint32_t(want);
}
bool Overlapped(uint32_t ov) {
    if(!ov)return true;
    if(!Range(ov,sizeof(XAM_OVERLAPPED),true))return false;
    const auto* value=REX_KERNEL_MEMORY()->TranslateVirtual<XAM_OVERLAPPED*>(ov);
    return !value->event||bool(REX_KERNEL_OBJECTS()->LookupObject<XEvent>(value->event));
}
bool Output(uint32_t p,uint32_t bytes=4) {return !p||Range(p,bytes,true);}
uint32_t User(uint32_t user) {return user==0||user==0xFF?X_ERROR_SUCCESS:user<4?X_ERROR_NO_SUCH_USER:X_ERROR_INVALID_PARAMETER;}
bool ContentType(uint32_t value) {return value==1||value==2||value==3||value==0x40000;}
bool Component(std::string_view value) {
    if(value.empty()||value=="."||value=="..")return false;
    return std::none_of(value.begin(),value.end(),[](unsigned char c){return c<32||c=='/'||c=='\\'||c==':'||c==127;});
}
bool RootName(mapped_string pointer,std::string& name) {
    name.clear();const uint32_t address=pointer.guest_address();
    for(unsigned i=0;i<32;++i){
        if(address>UINT32_MAX-i||!Range(address+i,1,false))return false;
        const char c=*REX_KERNEL_MEMORY()->TranslateVirtual<const char*>(address+i);
        if(!c){if(!name.empty()&&name.back()==':')name.pop_back();return Component(name);}
        name+=c;
    }
    return false;
}
bool Decode(uint32_t address,XCONTENT_AGGREGATE_DATA& data) {
    if(!Range(address,sizeof(XCONTENT_DATA),false))return false;
    const auto* raw=REX_KERNEL_MEMORY()->TranslateVirtual<const XCONTENT_DATA*>(address);
    const size_t length=strnlen(raw->file_name_raw,sizeof(raw->file_name_raw));
    const std::string_view file(raw->file_name_raw,length);
    if(raw->device_id!=kSdDevice||!ContentType(uint32_t(XContentType(raw->content_type)))||!Component(file))return false;
    std::u16string display;
    for(unsigned i=0;i<128;++i){
        const uint16_t c=rex::byte_swap(raw->display_name_raw.uint[i]);
        if(!c)break;
        display+=char16_t(c);
    }
    data.device_id=kSdDevice;data.content_type=raw->content_type;
    data.set_display_name(display);data.set_file_name(file);data.xuid=0;data.title_id=UINT32_MAX;
    return true;
}
uint32_t Finish(uint32_t result,uint32_t ov) {
    if(!ov)return result;
    REX_KERNEL_STATE()->CompleteOverlappedImmediate(ov,result);
    return X_ERROR_IO_PENDING;
}
using Operation=std::function<uint32_t(uint32_t&)>;
uint32_t Dispatch(Operation operation,uint32_t ov,bool ui=false) {
    auto run=[operation,ui](uint32_t& extended,uint32_t& length)->X_RESULT {
        std::lock_guard lock(storage_mutex);length=0;
        uint32_t result;
        try{result=operation(length);}
        catch(const std::filesystem::filesystem_error& e){REXKRNL_ERROR("SD content IO failed: {}",e.what());result=X_ERROR_ACCESS_DENIED;}
        extended=ui?result:X_HRESULT_FROM_WIN32(result);return result;
    };
    const auto before=[](){REX_KERNEL_STATE()->BroadcastNotification(9,true);};
    const auto after=[](){rex::thread::Sleep(std::chrono::milliseconds(100));REX_KERNEL_STATE()->BroadcastNotification(9,false);};
    if(ov){REX_KERNEL_STATE()->CompleteOverlappedDeferredEx(run,ov,ui?before:std::function<void()>{},ui?after:std::function<void()>{});return X_ERROR_IO_PENDING;}
    if(ui)before();
    uint32_t extended,length;const auto result=run(extended,length);
    if(ui)after();
    return result;
}
struct CardSpace {uint64_t total=0,free=0;};
uint32_t QueryCard(CardSpace& space) {
    auto* fs=fsdevGetDeviceFileSystem("sdmc");if(!fs)return X_ERROR_DEVICE_NOT_CONNECTED;
    s64 total=0,free=0;
    if(R_FAILED(fsFsGetTotalSpace(fs,"/",&total))||R_FAILED(fsFsGetFreeSpace(fs,"/",&free))||total<=0||free<0||free>total)return X_ERROR_FUNCTION_FAILED;
    space={uint64_t(total),uint64_t(free)};return X_ERROR_SUCCESS;
}
uint32_t WritableRoot(const std::string& root) {
    std::error_code ec;std::filesystem::create_directories(root,ec);if(ec)return X_ERROR_ACCESS_DENIED;
    const auto path=root+"/.__ufc3_device_probe_"+std::to_string(probe_serial.fetch_add(1))+".tmp";
    auto* f=std::fopen(path.c_str(),"wb");if(!f)return X_ERROR_ACCESS_DENIED;
    const uint8_t marker=0x58;const bool wrote=std::fwrite(&marker,1,1,f)==1;
    const bool closed=std::fclose(f)==0;const bool removed=std::remove(path.c_str())==0;
    return wrote&&closed&&removed?X_ERROR_SUCCESS:X_ERROR_FUNCTION_FAILED;
}
struct DeviceData {be<uint32_t> id,type;be<uint64_t> total,free;be<uint16_t> name[28];};
static_assert(sizeof(DeviceData)==0x50);
uint32_t FlushContent(ContentManager* manager,const std::string& name) {
    const auto path=manager->GetOpenPackagePath(name);if(path.empty())return X_ERROR_FILE_NOT_FOUND;
    return ufc3::nx::FlushNativeStoragePath(path,true)?X_ERROR_SUCCESS:X_ERROR_FUNCTION_FAILED;
}
}

namespace ufc3::nx {
void BeginContentSelftest(unsigned worker) {
    std::lock_guard lock(storage_mutex);
    probe_root="sdmc:/switch/ufc3/content-selftest-0.136/worker-"+std::to_string(worker);
    probe_manager=std::make_unique<rex::system::xam::ContentManager>(REX_KERNEL_STATE(),probe_root);
}
void EndContentSelftest() {std::lock_guard lock(storage_mutex);probe_manager.reset();probe_root.clear();}
rex::X_STATUS FlushGuestStorageFile(uint32_t handle) {
    auto file=REX_KERNEL_OBJECTS()->LookupObject<rex::system::XFile>(handle);
    if(!file)return X_STATUS_INVALID_HANDLE;
    auto* entry=dynamic_cast<rex::filesystem::HostPathEntry*>(file->entry());
    if(!entry)return X_STATUS_NOT_SUPPORTED;
    return FlushNativeStoragePath(entry->host_path(),false)?X_STATUS_SUCCESS:X_STATUS_UNSUCCESSFUL;
}
}

namespace rex::kernel::xam {
u32 XamShowDeviceSelectorUI_entry(u32 user,u32 type,u32 flags,u64 requested,mapped_u32 output,mapped_void overlapped) {
    const uint32_t ov=overlapped.guest_address();
    if(!Range(output.guest_address(),4,true)||!Overlapped(ov)||!ContentType(type))return X_ERROR_INVALID_PARAMETER;
    const auto root=StorageRoot();
    return Dispatch([=](uint32_t&)->uint32_t{
        auto result=User(user);CardSpace space;
        if(!result)result=QueryCard(space);
        if(!result&&uint64_t(requested)>space.free)result=kDiskFull;
        if(!result)result=WritableRoot(root);
        if(!result)*output=kSdDevice;
        REXKRNL_INFO("SD content selector: user={} type={} flags={:X} requested={} free={} device={} result={}",uint32_t(user),uint32_t(type),uint32_t(flags),uint64_t(requested),space.free,result?0:kSdDevice,result);
        return result;
    },ov,true);
}
u32 XamContentGetDeviceState_entry(u32 device,mapped_void overlapped) {
    const auto ov=overlapped.guest_address();if(!Overlapped(ov))return X_ERROR_INVALID_PARAMETER;
    CardSpace space;const auto result=device==kSdDevice?QueryCard(space):X_ERROR_DEVICE_NOT_CONNECTED;
    if(ov){REX_KERNEL_STATE()->CompleteOverlappedImmediateEx(ov,result?X_ERROR_FUNCTION_FAILED:X_ERROR_SUCCESS,result,0);return X_ERROR_IO_PENDING;}
    return result;
}
u32 XamContentGetDeviceData_entry(u32 device,mapped_void output) {
    if(!Range(output.guest_address(),sizeof(DeviceData),true))return X_ERROR_INVALID_PARAMETER;
    if(device!=kSdDevice)return X_ERROR_DEVICE_NOT_CONNECTED;
    CardSpace space;const auto result=QueryCard(space);if(result)return result;
    DeviceData value{};value.id=kSdDevice;value.type=1;value.total=space.total;value.free=space.free;
    constexpr char16_t name[]=u"SD Card";for(size_t i=0;i<std::size(name);++i)value.name[i]=name[i];
    std::memcpy(output.as<void*>(),&value,sizeof(value));return X_ERROR_SUCCESS;
}
u32 XamContentCreateEx_entry(u32 user,mapped_string root,mapped_void descriptor,u32 flags,mapped_u32 disposition,
                            mapped_u32 license,u32 cache_size,u64 content_size,mapped_void overlapped) {
    const auto ov=overlapped.guest_address();std::string name;XCONTENT_AGGREGATE_DATA data{};
    if(!RootName(root,name)||!Decode(descriptor.guest_address(),data)||!Output(disposition.guest_address())||!Output(license.guest_address())||!Overlapped(ov)||!(uint32_t(flags)&15)|| (uint32_t(flags)&15)>5)return X_ERROR_INVALID_PARAMETER;
    auto* manager=Manager();const auto xuid=REX_KERNEL_STATE()->user_profile()->xuid();
    return Dispatch([=](uint32_t& length)->uint32_t{
        if(disposition)*disposition=0;
        auto result=User(user);if(result)return result;
        CardSpace space;result=QueryCard(space);if(result)return result;
        if(uint64_t(content_size)>space.free)return kDiskFull;
        const unsigned mode=uint32_t(flags)&15;const bool existed=manager->ContentExists(xuid,data);
        if(mode==1&&existed)return X_ERROR_ALREADY_EXISTS;
        if((mode==3||mode==5)&&!existed)return X_ERROR_PATH_NOT_FOUND;
        bool create=!existed;
        if(mode==2||mode==5){
            if(!manager->GetOpenPackagePath(name).empty()){
                result=FlushContent(manager,name);if(result)return result;
                result=manager->CloseContent(name);if(result)return result;
            }
            if(existed){result=manager->DeleteContent(xuid,data);if(result)return result;}
            create=true;
        }
        uint32_t mask=0;
        result=create?manager->CreateContent(name,xuid,data):manager->OpenContent(name,xuid,data,mask);
        if(!result&&create){
            result=manager->WriteContentHeaderFile(xuid,data);
            // The upstream writer does not report short fwrite/fclose errors.
            // Read the complete header back and commit before exposing success.
            if(!result){
                XCONTENT_AGGREGATE_DATA read_back{},expected=data;
                expected.title_id=REX_KERNEL_STATE()->title_id();
                result=manager->ReadContentHeaderFile(data.file_name(),xuid,UINT32_MAX,
                    XContentType(data.content_type),read_back);
                if(!result&&(std::memcmp(static_cast<const XCONTENT_DATA*>(&read_back),
                    static_cast<const XCONTENT_DATA*>(&expected),sizeof(XCONTENT_DATA))||
                    read_back.xuid!=expected.xuid||read_back.title_id!=expected.title_id))result=X_ERROR_FUNCTION_FAILED;
                if(!result)result=FlushContent(manager,name);
            }
            if(result){manager->CloseContent(name);manager->DeleteContent(xuid,data);}
        }
        if(!result){length=create?1:2;if(disposition)*disposition=length;if(license)*license=mask;}
        return result;
    },ov);
}
u32 XamContentClose_entry(mapped_string root,mapped_void overlapped) {
    std::string name;const auto ov=overlapped.guest_address();if(!RootName(root,name)||!Overlapped(ov))return X_ERROR_INVALID_PARAMETER;
    std::lock_guard lock(storage_mutex);auto* manager=Manager();auto result=FlushContent(manager,name);
    if(!result)result=manager->CloseContent(name);
    return Finish(result,ov);
}
u32 XamContentFlush_entry(mapped_string root,mapped_void overlapped) {
    std::string name;const auto ov=overlapped.guest_address();if(!RootName(root,name)||!Overlapped(ov))return X_ERROR_INVALID_PARAMETER;
    std::lock_guard lock(storage_mutex);return Finish(FlushContent(Manager(),name),ov);
}
u32 XamContentDelete_entry(u32 user,mapped_void descriptor,mapped_void overlapped) {
    const auto ov=overlapped.guest_address();XCONTENT_AGGREGATE_DATA data{};
    if(!Decode(descriptor.guest_address(),data)||!Overlapped(ov))return X_ERROR_INVALID_PARAMETER;
    std::lock_guard lock(storage_mutex);const auto status=User(user);
    return Finish(status?status:Manager()->DeleteContent(REX_KERNEL_STATE()->user_profile()->xuid(),data),ov);
}
u32 XamContentGetCreator_entry(u32 user,mapped_void descriptor,mapped_u32 is_creator,mapped_u64 creator,mapped_void overlapped) {
    const auto ov=overlapped.guest_address();XCONTENT_AGGREGATE_DATA data{};
    if(!Decode(descriptor.guest_address(),data)||!Range(is_creator.guest_address(),4,true)||!Output(creator.guest_address(),8)||!Overlapped(ov))return X_ERROR_INVALID_PARAMETER;
    std::lock_guard lock(storage_mutex);auto result=User(user);const auto xuid=REX_KERNEL_STATE()->user_profile()->xuid();
    if(!result&&!Manager()->ContentExists(xuid,data))result=X_ERROR_PATH_NOT_FOUND;
    if(!result){const bool owned=data.content_type==XContentType::kSavedGame;*is_creator=owned?1:0;if(creator)*creator=owned?xuid:0;}
    return Finish(result,ov);
}
u32 XamContentCreateEnumerator_entry(u32 user,u32 device,u32 type,u32 flags,u32 count,mapped_u32 bytes,mapped_u32 output) {
    if(!count||count>4096||!ContentType(type)||!Output(bytes.guest_address())||!Range(output.guest_address(),4,true))return X_ERROR_INVALID_PARAMETER;
    const auto user_status=User(user);if(user_status)return user_status;
    if(device!=0&&device!=kSdDevice)return X_ERROR_DEVICE_NOT_CONNECTED;
    std::lock_guard lock(storage_mutex);CardSpace space;const auto card=QueryCard(space);if(card)return card;
    auto values=Manager()->ListContent(kSdDevice,REX_KERNEL_STATE()->user_profile()->xuid(),XContentType(uint32_t(type)));
    if(type==uint32_t(XContentType::kMarketplaceContent)){
        auto common=Manager()->ListContent(kSdDevice,0,XContentType(uint32_t(type)));values.insert(values.end(),common.begin(),common.end());
    }
    auto e=make_object<XStaticEnumerator<XCONTENT_DATA>>(REX_KERNEL_STATE(),count);
    const auto status=e->Initialize(0xFF,0xFE,0x20005,0x20007,0);if(XFAILED(status)){e->ReleaseHandle();return status;}
    for(const auto& value:values)*e->AppendItem()=static_cast<const XCONTENT_DATA&>(value);
    if(bytes)*bytes=uint32_t(sizeof(XCONTENT_DATA)*uint32_t(count));
    *output=e->handle();return X_ERROR_SUCCESS;
}
u32 XamEnumerate_entry(u32 handle,u32 flags,mapped_void buffer,u32 capacity,mapped_u32 count,mapped_void overlapped) {
    const auto ov=overlapped.guest_address();if(flags||!Overlapped(ov)||!Output(count.guest_address()))return X_ERROR_INVALID_PARAMETER;
    auto e=REX_KERNEL_OBJECTS()->LookupObject<XEnumerator>(handle);if(!e)return X_ERROR_INVALID_HANDLE;
    const uint64_t required=e->item_size()*e->items_per_enumerate();
    if(required>uint32_t(capacity)||required>UINT32_MAX)return X_ERROR_INSUFFICIENT_BUFFER;
    if(!Range(buffer.guest_address(),uint32_t(required),true))return X_ERROR_INVALID_PARAMETER;
    return Dispatch([=](uint32_t& length)->uint32_t{
        uint32_t n=0;const auto result=e->WriteItems(buffer.guest_address(),buffer.as<uint8_t*>(),&n);
        length=result==X_ERROR_SUCCESS?n:0;if(!ov&&count)*count=length;return result;
    },ov);
}
}
#include "storage_import_thunks.inc"
REX_EXPORT(__imp__XamContentGetDeviceState,rex::kernel::xam::XamContentGetDeviceState_entry)
REX_EXPORT(__imp__XamContentGetDeviceData,rex::kernel::xam::XamContentGetDeviceData_entry)
REX_EXPORT(__imp__XamContentClose,rex::kernel::xam::XamContentClose_entry)
REX_EXPORT(__imp__XamContentFlush,rex::kernel::xam::XamContentFlush_entry)
REX_EXPORT(__imp__XamContentDelete,rex::kernel::xam::XamContentDelete_entry)
REX_EXPORT(__imp__XamContentGetCreator,rex::kernel::xam::XamContentGetCreator_entry)
REX_EXPORT(__imp__XamContentCreateEnumerator,rex::kernel::xam::XamContentCreateEnumerator_entry)
REX_EXPORT(__imp__XamEnumerate,rex::kernel::xam::XamEnumerate_entry)
