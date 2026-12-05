#pragma once
namespace rex::thread { class Thread;
// Native SDK audio services have deadlines independent of guest priorities.
bool ConfigureAudioServiceThread(Thread* thread,bool decoder);
}
