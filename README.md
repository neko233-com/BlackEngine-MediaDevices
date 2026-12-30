# BlackEngine-MediaDevices

A small pure Wang contract shared by independently upgradable camera, audio input/output and motion capture packages. It includes deterministic mock ownership but does not enumerate, open or capture physical media devices.

**Public development checkpoint (MIT).** No official package release or physical-device tests are asserted. Pin the exact qualified Wang release and an immutable module version/commit before consuming it as a dependency.

## Contract

All seven exported descriptors and receipts are ordinary top-level classes with readonly fields, not wide value structs. A readonly field does not freeze the contents of a mutable bytes buffer; copy or retain explicit ownership before asynchronous or buffered use. Owner validation directly compares scalar fields without constructing descriptor objects; immutable identity snapshots are created only at grant/open.

- `DeviceIdentity`: provider-scoped opaque identifier, monotonically changing generation.
- `DevicePermissionLease` / `DeviceSession`: deterministic mock owner + generation + serial. State on the receipt is a snapshot, not authority.
- `MockDeviceRegistry`: one explicitly named mock device, one live session, kind 1 Camera / 2 AudioInput / 3 AudioOutput. `Grant` is simulation only, never OS permission. An invalid result has Serial=0. `SessionState` is 0 invalid, 1 Open, 2 Started, 3 Paused, 4 Closed, 5 Revoked. Close/revoke/hotplug retire old authority, no fallback. `MatchesOwnerDevice` checks stable mock owner/provider/identifier independent of generation; it grants no permission and validates no session.
- `VideoFormat` / `VideoFrame`: checked packed single plane Gray8(1), RGBA8(2), BGRA8(3), exact row stride/length, 64 MiB cap. Multi-plane/GPU contracts require a separately verified version; do not reinterpret packed data.
- `AudioFormat` / `AudioBlock`: interleaved PCM16LE(1), Float32LE(2), 8–192 kHz, channels 1–8, 1–8192 frames and exact bytes. 48k PCM16 is the baseline, not an implicit conversion.
- Frames have a provider-owned monotone nanosecond clock within the session/generation; nondecreasing timestamps and strictly increasing positive sequence. No cross-device clock equivalence is implied; calibration is a consumer responsibility.
- Validation never retains payload or opens hardware. `CopyMediaBytes` is explicit bounded copy. Consumers own buffers and separately bounded rings; frame/data fields are not immutable or transferable native handles. Mock owner IDs are deterministic unique names chosen by the test application, not cryptographic capabilities.

## Compatibility evidence

The [single official Wang 1.0.10 ARM64 compatibility run](https://github.com/neko233-com/BlackEngine-MediaDevices/actions/runs/52724754553) acquired and verified the compiler, then failed ownership checking on the new private-field syntax and two wide exported records. It executed zero tests and proves no private-access refusal. The current 1.0.11 source also restricts value structs to POD and wide local export, so this checkpoint uses readonly-field classes without weakening that rule. The official 1.0.10 test CLI has no WBC test lane. No rerun of this old compatibility job. Official Wang 1.0.11 Linux x64, CWANG=0, exact source checkpoint `72e8eb30b8d2e2354252626e90283055f1565aef`, passed strict ownership and all 12 cases each in source/WBC/native (36 executions), including separate external private/readonly access refusals. [Run 52744348770](https://github.com/neko233-com/BlackEngine-MediaDevices/actions/runs/52744348770), qualification receipt SHA256 `e0929f0db5fe305292e52bf15cf1a50fd0cb7aa2cb87c4e721a562a2a9069005`. The additive stable identity predicate independently passed strict ownership and its exact single case in source/WBC/native on official Wang 1.0.11 Mac ARM64 (three executions). This is not a full new cross-target suite run. The [manual scoped target gate](docs/Qualification.md) can use the independently verified official v1.0.11 Mac ARM64 target before global Latest moves, with strict receipt/target/SUMS/compiler/host custody and actual source/WBC/native counts. No device or performance qualification is implied.

## Scope

CameraCapture, AudioInput, AudioOutput depend on this contract. MotionCapture may consume shared VideoFrame without depending on CameraCapture. AudioMixer and TeamVoice remain separate optional adapters. No physical provider, model, codec, DSP, network, global registry or engine runtime package dependency belongs here.

Public provider design references (not dependencies): [Microsoft Media Foundation capture](https://learn.microsoft.com/en-us/windows/win32/medfound/audio-video-capture-in-media-foundation), [WASAPI](https://learn.microsoft.com/en-us/windows/win32/coreaudio/wasapi), [Apple capture sessions](https://developer.apple.com/documentation/avfoundation/avcapturesession), [Android CameraManager](https://developer.android.com/reference/android/hardware/camera2/CameraManager), [Linux V4L2](https://docs.kernel.org/userspace-api/media/v4l/mmap.html), [W3C Media Capture](https://www.w3.org/TR/mediacapture-streams/). These do not grant permissions or imply implementation.

[中文 API 文档](docs/Api.zh-CN.md).
