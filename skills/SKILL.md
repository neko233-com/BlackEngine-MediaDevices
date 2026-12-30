---
name: blackengine-media-devices
description: Integrate the BlackEngine shared media descriptors and pure mock session lifecycle, validate bounded frame and PCM blocks, and distinguish actual provider permission from deterministic test state.
---
Use this package for exact device identity, generation, kind-scoped mock permission/session receipts, checked video/PCM formats, and simulated lifecycle validation. See README.md and docs/Api.zh-CN.md.
1. Check exact current qualified Wang release and package lock; use CWANG=0.
2. Enumerate simulation inputs externally; choose explicit device identity and unique mock owner. No device discovery via this library.
3. Grant a simulated lease, then open; require nonzero serial. Before operations validate exact owner, generation, serial, kind and current state. Never use the receipt's State snapshot as authoritative.
4. Start, pause, stop, close or revoke; consumers must reject stale receipts after owner mutation/generation change. Do not silently switch devices.
5. Validate format and actual byte length before accepting payload. Copy explicitly only if obtaining ownership; no hidden device access or payload retention.
6. Use tiny deterministic strict tests. On actual provider work require explicit permission, bounded callbacks and per-provider real hardware qualification; never use synthetic receipts to claim physical support.
