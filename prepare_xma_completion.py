"""Preserve the final decoded frame; match the pinned NX/Xenia output contract."""
def patch(text):
 start=text.index('  decoded_frame_.fill(0);',text.index('void XmaContext::Decode('))
 end=text.index('  // Compute where to go next.',start)
 assert 'carry_valid_ = true;' in text[start:end]
 # The pinned NX implementation delivers each decoder block in full. The
 # title owns source padding/trimming. A second one-block carry here loses
 # the last512 samples and can prevent the Wwise EndOfEvent callback.
 block='''  raw_frame_.fill(0);
  if (PrepareDecoder(data->sample_rate, bool(data->is_stereo)) < 0) {
    data->error_status = 4;
    return;
  }
  PreparePacket(packet_info.current_frame_size_, padding_start);
  const bool decoded = DecodePacket(av_context_, av_packet_, av_frame_);
  if (decoded) {
    ConvertFrame(reinterpret_cast<const uint8_t**>(&av_frame_->data), bool(data->is_stereo),
                 raw_frame_.data());
    // No extra carry: the title consumes the decoder's complete block,
    // including the final block of a finite voice. Source padding belongs
    // to its XMA/Wwise consumer, not an additional frame-delay queue.
    current_frame_remaining_subframes_ = 4 << data->is_stereo;
    loop_frame_output_limit_ =
        is_loop_end_frame ? static_cast<uint8_t>((data->loop_subframe_end + 1) << data->is_stereo)
                          : 0;
    const uint8_t decoded_start_skip =
        loop_start_skip_pending_ ? static_cast<uint8_t>(data->loop_subframe_skip << data->is_stereo)
                                 : 0;
    loop_start_skip_pending_ = false;
    current_frame_remaining_subframes_ -=
        std::min(decoded_start_skip, current_frame_remaining_subframes_);
  }

'''
 return text[:start]+block+text[end:]
