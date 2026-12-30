# BlackEngine-MediaDevices

A small pure Wang contract shared by independently upgradable camera, audio input/output and motion capture packages. It includes deterministic mock ownership but does not enumerate, open or capture physical media devices.

**Public development checkpoint (MIT).** No official package release, compiler qualification or physical-device tests are asserted. Pin the exact next qualified Wang release and an immutable module version/commit before consuming it as a dependency.

## Contract

- `DeviceIdentity`: provider-scoped opaque identifier, monotonically changing generation.
- `DevicePermissionLease` / `DeviceSession`: deterministic mock owner + generation + serial. State on the receipt is a snapshot, not authority.
- `MockDeviceRegistry`: one explicitly named mock device, one live session, kind 1 Camera / 2 AudioInput / 3 AudioOutput. `Grant` is simulation only, never OS permission. An invalid result has Serial=0. `SessionState` is 0 invalid, 1 Open, 2 Started, 3 Paused, 4 Closed, 5 Revoked. Close/revoke/hotplug retire old authority, no fallback.
- `VideoFormat` / `VideoFrame`: checked packed single plane Gray8(1), RGBA8(2), BGRA8(3), exact row stride/length, 64 MiB cap. Multi-plane/GPU contracts require a separately verified version; do not reinterpret packed data.
- `AudioFormat` / `AudioBlock`: interleaved PCM16LE(1), Float32LE(2), 8–192 kHz, channels 1–8, 1–8192 frames and exact bytes. 48k PCM16 is the baseline, not an implicit conversion.
- Frames have a provider-owned monotone nanosecond clock within the session/generation; nondecreasing timestamps and strictly increasing positive sequence. No cross-device clock equivalence is implied; calibration is a consumer responsibility.
- Validation never retains payload or opens hardware. `CopyMediaBytes` is explicit bounded copy. Consumers own buffers and separately bounded rings; frame/data fields are not immutable or transferable native handles. Mock owner IDs are deterministic unique names chosen by the test application, not cryptographic capabilities.

## Scope

CameraCapture, AudioInput, AudioOutput depend on this contract. MotionCapture may consume shared VideoFrame without depending on CameraCapture. AudioMixer and TeamVoice remain separate optional adapters. No physical provider, model, codec, DSP, network, global registry or engine runtime package dependency belongs here.

Public provider design references (not dependencies): [Microsoft Media Foundation capture](https://learn.microsoft.com/en-us/windows/win32/medfound/audio-video-capture-in-media-foundation), [WASAPI](https://learn.microsoft.com/en-us/windows/win32/coreaudio/wasapi), [Apple capture sessions](https://developer.apple.com/documentation/avfoundation/avcapturesession), [Android CameraManager](https://developer.android.com/reference/android/hardware/camera2/CameraManager), [Linux V4L2](https://docs.kernel.org/userspace-api/media/v4l/mmap.html), [W3C Media Capture](https://www.w3.org/TR/mediacapture-streams/). These do not grant permissions or imply implementation.

[中文 API 文档](docs/Api.zh-CN.md).
