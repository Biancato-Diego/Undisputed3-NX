"""Build the pinned ReXGlue XMA codec and prepare its Horizon audio sources."""
import argparse
import hashlib
import json
import os
import subprocess
import tarfile
from pathlib import Path

root = Path(__file__).resolve().parent
revision = '0604b464c7cb4ebc94940cf1f324a3b26b87717c'
archive_sha256 = 'cb05b8b2a0ea051150bd70bc98091cd1e27f92f5000b48bbfe3828b0e89d4991'
codec = root / 'external/rex-deps' / ('FFmpeg-' + revision)
codec_libraries = [codec / name / (name + '.a') for name in ('libavcodec', 'libavutil')]
overlay = root / 'build/audio-sdk'
sdk = root / 'external/rexglue-source/rexglue-sdk-0.10.0/src/audio'
headers = root / 'external/rexglue-win/win-amd64/include/rex/audio'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def replace(text, old, new):
    if text.count(old) != 1:
        raise SystemExit(f'Unexpected ReXGlue audio source: expected one {old[:60]!r}')
    return text.replace(old, new, 1)


def prepare_codec(devkit):
    archive = codec.with_suffix('.tar.gz')
    if not archive.is_file():
        pending = archive.with_suffix('.download')
        url = f'https://codeload.github.com/wmarti/FFmpeg/tar.gz/{revision}'
        subprocess.run(['curl.exe', '-fL', '--retry', '2', '-o', str(pending), url], check=True)
        if digest(pending) != archive_sha256:
            raise SystemExit('FFmpeg source hash mismatch')
        pending.replace(archive)
    if digest(archive) != archive_sha256:
        raise SystemExit('FFmpeg source hash mismatch')
    if not (codec / 'configure').is_file():
        with tarfile.open(archive) as source:
            source.extractall(codec.parent, filter='data')

    flags = ['--arch=aarch64', '--cpu=cortex-a57', '--target-os=none', '--enable-cross-compile',
             '--cross-prefix=aarch64-none-elf-', '--disable-autodetect', '--disable-x86asm', '--disable-asm',
             '--disable-all', '--enable-avcodec', '--enable-avutil', '--enable-decoder=xmaframes',
             '--disable-pthreads', '--disable-network', '--enable-pic',
             '--extra-cflags=-O2 -march=armv8-a+crc+crypto -mtune=cortex-a57 -mtp=soft -D__SWITCH__',
             '--extra-ldflags=-specs=nosys.specs']
    env = os.environ.copy()
    env['DEVKITPRO'] = devkit.as_posix()
    msys = devkit / 'msys2/usr/bin'
    toolchain = devkit / 'devkitA64/bin'
    env['PATH'] = os.pathsep.join([str(msys), str(toolchain), env['PATH']])
    provenance = root / 'reports/switch-audio-codec.json'
    identity = {'revision': revision, 'archive_sha256': archive_sha256, 'flags': flags,
                'compiler': digest(toolchain / 'aarch64-none-elf-gcc.exe')}
    hashes = {path.name: digest(path) for path in codec_libraries if path.is_file()}
    previous = json.loads(provenance.read_text(encoding='utf-8')) if provenance.is_file() else {}
    if len(hashes) == len(codec_libraries) and previous == dict(identity, libraries=hashes):
        return

    with (root / 'build/audio-codec-configure.log').open('w', encoding='utf-8') as log:
        subprocess.run([str(msys / 'bash.exe'), './configure', *flags], cwd=codec, env=env,
                       stdout=log, stderr=subprocess.STDOUT, check=True)
    with (root / 'build/audio-codec-build.log').open('w', encoding='utf-8') as log:
        subprocess.run([str(msys / 'make.exe'), '-j8', *(str(p.relative_to(codec).as_posix()) for p in codec_libraries)],
                       cwd=codec, env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
    nm = subprocess.check_output([str(toolchain / 'aarch64-none-elf-nm.exe'), '--defined-only',
                                  str(codec_libraries[0])], text=True, stderr=subprocess.DEVNULL)
    if 'ff_xmaframes_decoder' not in nm or 'ff_wmapro_decoder' not in nm:
        raise SystemExit('The Switch codec library is missing the pinned XMA decoder')
    provenance.write_text(json.dumps(dict(identity, libraries={p.name: digest(p) for p in codec_libraries}),
                                     indent=2), encoding='utf-8')


def prepare_sdk_audio():
    audio_headers = overlay / 'rex/audio'
    (audio_headers / 'xma').mkdir(parents=True, exist_ok=True)
    text = (headers / 'audio_system.h').read_text(encoding='utf-8')
    text = replace(text, '  int FindFreeClient();', '''  int FindFreeClient();
  size_t running_client_ = kMaximumClientCount;
  uint32_t retired_callback_arg_ = 0;''')
    (audio_headers / 'audio_system.h').write_text(text, encoding='utf-8')
    text = (headers / 'xma/decoder.h').read_text(encoding='utf-8')
    text = replace(text, '  void ReleaseContext(uint32_t guest_ptr);', '''  bool ReleaseContext(uint32_t guest_ptr);
  uint32_t MapPhysicalContext(uint32_t physical);''')
    (audio_headers / 'xma/decoder.h').write_text(text, encoding='utf-8')

    text = (sdk / 'audio_system.cpp').read_text(encoding='utf-8')
    # 12 x 256 samples at 48kHz: 64ms instead of 42.7ms. The extra 21.3ms
    # covers the measured 36-42ms producer gaps across 1024-sample SDL bursts.
    text = replace(text,'audio_maxqframes, 8,','audio_maxqframes, 12,')
    text = replace(text, '''  worker_thread_->Create();

  return X_STATUS_SUCCESS;''', '''  const auto status = worker_thread_->Create();
  if (status != X_STATUS_SUCCESS) {
    worker_running_ = false;
    worker_thread_.reset();
    xma_decoder_->Shutdown();
  }
  return status;''')
    text = replace(text, '''      global_lock.unlock();

      if (client_callback) {''', '''      if (client_callback) running_client_ = index;
      global_lock.unlock();

      if (client_callback) {''')
    text = replace(text, '        diag_pump_count++;', '''        diag_pump_count++;
        global_lock.lock();
        if (retired_callback_arg_) {
          memory()->SystemHeapFree(retired_callback_arg_);
          retired_callback_arg_ = 0;
        }
        running_client_ = kMaximumClientCount;
        global_lock.unlock();''')
    text = replace(text, '    if (!client.in_use) {\n      return i;', '    if (!client.in_use && i != running_client_) {\n      return i;')
    text = replace(text, '''      worker_thread_->Terminate(0);''', '''      std::abort();''')
    text = replace(text, 'Audio worker did not exit within {} ms; terminating', 'Audio worker did not exit within {} ms')
    start = text.index('  auto index = FindFreeClient();')
    end = text.index('  clients_[index] = {driver, callback, callback_arg, ptr, true};', start)
    text = text[:start] + '''  const auto index = FindFreeClient();
  if (index < 0) return X_STATUS_INSUFFICIENT_RESOURCES;

  const uint32_t ptr = memory()->SystemHeapAlloc(sizeof(uint32_t));
  if (!ptr) return X_STATUS_NO_MEMORY;
  memory::store_and_swap<uint32_t>(memory()->TranslateVirtual(ptr), callback_arg);

  auto* semaphore = client_semaphores_[index].get();
  AudioDriver* driver = nullptr;
  const auto result = CreateDriver(index, semaphore, &driver);
  if (result != X_STATUS_SUCCESS) {
    memory()->SystemHeapFree(ptr);
    return result;
  }
  if (!semaphore->Release(queued_frames_, nullptr)) {
    DestroyDriver(driver);
    memory()->SystemHeapFree(ptr);
    return X_STATUS_UNSUCCESSFUL;
  }

''' + text[end:]
    text = replace(text, '''  memory()->SystemHeapFree(clients_[index].wrapped_callback_arg);''', '''  const uint32_t callback_arg = clients_[index].wrapped_callback_arg;
  if (index == running_client_) retired_callback_arg_ = callback_arg;
  else memory()->SystemHeapFree(callback_arg);''')
    text=replace(text,'void AudioSystem::WorkerThreadMain() {','void AudioSystem::WorkerThreadMain() {\n  rex::thread::ConfigureAudioServiceThread(rex::thread::Thread::GetCurrentThread(),false);')
    text=replace(text,'        function_dispatcher_->Execute(worker_thread_->thread_state(), client_callback, args,',
                 '        Ufc3AudioCallbackState(true);\n        function_dispatcher_->Execute(worker_thread_->thread_state(), client_callback, args,')
    text=replace(text,'        diag_pump_count++;','        Ufc3AudioCallbackState(false);\n        diag_pump_count++;')
    text='extern "C" void Ufc3AudioCallbackState(bool);\n#include "audio_thread_policy.h"\n'+text
    (overlay / 'audio_system_switch.cpp').write_text(text, encoding='utf-8')

    text = (sdk / 'xma_context.cpp').read_text(encoding='utf-8')
    text = replace(text, 'XmaContext::~XmaContext() {', 'XmaContext::~XmaContext() {\n  av_packet_free(&av_packet_);')
    text = replace(text, '''  assert_not_null(av_packet_);
  av_packet_->buf = av_buffer_alloc(128 * 1024);''', '''  // The packet references the context's frame buffer. Without a foreign
  // ref-counted buffer, FFmpeg can copy the bytes if it retains the packet.
  if (!av_packet_) return 1;''')
    from prepare_xma_completion import patch as xma_completion
    text = xma_completion(text)
    (overlay / 'xma_context_switch.cpp').write_text(text, encoding='utf-8')

    text = (sdk / 'xma_decoder.cpp').read_text(encoding='utf-8')
    # This build capability warning repeats for every decoder opening. Keep
    # its first occurrence and every other warning/error; avoid repeated SD log
    # writes on the audio worker without changing decoded samples or timing.
    text = '#include <atomic>\n#include <cstring>\n'+text
    text = replace(text,'void av_log_callback(void* avcl, int level, const char* fmt, va_list va) {',
                   '''void av_log_callback(void* avcl, int level, const char* fmt, va_list va) {
  if(level==AV_LOG_WARNING && std::strcmp(fmt,"Warning: not compiled with thread support, using thread emulation\\n")==0){
    static std::atomic_bool reported{false};
    if(reported.exchange(true,std::memory_order_relaxed))return;
  }''')
    text = replace(text, '  memory()->AddVirtualMappedRange(', '  if (!memory()->AddVirtualMappedRange(')
    text = replace(text, 'reinterpret_cast<runtime::MMIOWriteCallback>(MMIOWriteRegisterThunk));',
                   'reinterpret_cast<runtime::MMIOWriteCallback>(MMIOWriteRegisterThunk))) return X_STATUS_UNSUCCESSFUL;')
    text = replace(text, '  context_data_last_ptr_ = context_data_first_ptr_',
                   '  if (!context_data_first_ptr_) return X_STATUS_NO_MEMORY;\n  context_data_last_ptr_ = context_data_first_ptr_')
    text = replace(text, '''    if (context.Setup(i, memory(), guest_ptr)) {
      assert_always();
    }''', '''    if (context.Setup(i, memory(), guest_ptr)) {
      Shutdown();
      return X_STATUS_UNSUCCESSFUL;
    }''')
    text = replace(text, '''  worker_thread_->Create();

  return X_STATUS_SUCCESS;''', '''  const auto status = worker_thread_->Create();
  if (status != X_STATUS_SUCCESS) {
    worker_thread_.reset();
    Shutdown();
  }
  return status;''')
    start = text.index('  if (!worker_thread_) {', text.index('void XmaDecoder::Shutdown()'))
    end = text.index('  if (context_data_first_ptr_) {', start)
    text = text[:start] + '''  worker_running_ = false;
  if (worker_thread_) {
    work_event_->Set();
    if (paused_) Resume();
    const auto result = rex::thread::Wait(worker_thread_->thread(), false, std::chrono::milliseconds(2000));
    if (result != rex::thread::WaitResult::kSuccess) {
      REXAPU_ERROR("XMA worker could not be joined");
      std::abort();
    }
    worker_thread_.reset();
  }

''' + text[end:]
    start = text.index('void XmaDecoder::ReleaseContext(')
    end = text.index('bool XmaDecoder::BlockOnContext(', start)
    text = text[:start] + '''bool XmaDecoder::ReleaseContext(uint32_t guest_ptr) {
  if (!context_data_first_ptr_ || (guest_ptr & 0x3F)) return false;
  const auto context_id = GetContextId(guest_ptr);
  if (context_id < 0 || !contexts_[context_id].is_allocated()) return false;
  contexts_[context_id].Release();
  context_bitmap_.Release(context_id);
  return true;
}

uint32_t XmaDecoder::MapPhysicalContext(uint32_t physical) {
  if (!context_data_first_ptr_ || physical < context_array_ptr() || (physical & 0x3F)) return 0;
  const uint32_t offset = physical - context_array_ptr();
  if (offset >= kContextCount * sizeof(XMA_CONTEXT_DATA)) return 0;
  const uint32_t index = offset / sizeof(XMA_CONTEXT_DATA);
  return contexts_[index].is_allocated() ? context_data_first_ptr_ + offset : 0;
}

''' + text[end:]
    text=replace(text,'void XmaDecoder::WorkerThreadMain() {','void XmaDecoder::WorkerThreadMain() {\n  rex::thread::ConfigureAudioServiceThread(rex::thread::Thread::GetCurrentThread(),true);')
    text='#include "audio_thread_policy.h"\n'+text
    (overlay / 'xma_decoder_switch.cpp').write_text(text, encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--devkit', type=Path, default=Path('C:/devkitPro'))
    args = parser.parse_args()
    prepare_codec(args.devkit)
    prepare_sdk_audio()
