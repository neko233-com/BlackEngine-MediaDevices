# Latest official Wang qualification

This manual-only shared workflow covers exactly the five public MIT device packages. No physical camera, microphone, speaker, inference model or OS permission is accessed. No old compiler compatibility or paid/private/larger runners.

Once the next official stable Wang release is actually published, resolve the latest release from the canonical `neko233-com/wang-mig` public API, peel its tag to a concrete commit, verify its SHA256SUMS asset digest, and choose the current reviewed commit of the module and its expected positive test count. Every tracked wang.toml must have an adjacent tracked wang-toolchain.toml with exact schema wang-toolchain/1 and required stable version/tag. The maintainer gate checks all selected package declarations and the exact locked dependency declaration before compilation; actual release commit and SHA256SUMS are recorded only after official publication. Wang 1.0.11 does not natively parse this sidecar; first-class compiler enforcement is a future language contract. The agent computes these inputs automatically; the workflow refuses drift, drafts, prereleases, older than v1.0.11, wrong architecture or mismatched source/lock. Do not dispatch before the official release exists.

One run covers one exact package/architecture on a standard free public Linux ARM64 or x64 runner. It checks ownership, every tracked tests/**/*.test.wang leaf and exact total inventory, strict source/WBC and native result counts/identities, and executes one stock native target probe. MediaDevices additionally compares private/readonly refusal fixtures against a positive control. Consumers acquire only the exact v3 MediaDevices lock commit, using the authorized named-branch history and checking lock bytes before/after; ordinary resolution is offline, no `--update`. Installed-v3 custody verifies Git metadata on every load, so consumer tests use a private PATH with only trusted /usr/bin/git and Git transports disabled; base MediaDevices and standalone native ABI probe use empty PATH. No C compiler/SDK is available.

The one-day artifact contains bounded receipts and exact hashes, not compiler binaries, module source, raw device streams or physical telemetry. A failed, skipped, missing or watchdog-limited run is not passing. A successful run proves exactly the selected pure package/commit, compiler release and native ISA; it is not production hardware or timing qualification.

## Separate performance validation

Performance is independent of the strict correctness gate. Do not run a benchmark as a substitute for tests or claim measurements from source review. Follow each module's reviewed performance fixture/README. Where a benchmark is a Wang entry (e.g. AudioInput/AudioOutput), copy the exact package into an isolated runner workspace, change only that copy's manifest entry to the named benchmark, preserve its lock bytes, then run:

```sh
CWANG=0 wang check . --ownership
CWANG=0 wang run .
```

Keep actual benchmark OS/ISA/compiler digest, backend, fixture size, raw elapsed and sample counts separate; use the package's documented affected WBC/native benchmark path only when actually supported. No routine local or full-engine measurement. Bounded mock samples do not prove physical callback latency, inference throughput or real device support.
