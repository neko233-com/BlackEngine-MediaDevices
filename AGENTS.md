# BlackEngine-MediaDevices engineering rules

- Repository policy: BlackEngine-* repositories are Public under MIT by default; be-* projects are Private by default. Do not include private project code, credentials, personal device identifiers, or capture data in public artifacts.

- Pure, independently versioned Wang contract. Do not add camera, microphone, network, model, device enumeration, native pointer, system permission, GUI or platform provider dependencies.
- Canonical PascalCase public identifiers, imports, filenames and annotations, const/var, parenthesized conditionals. No nested classes, no old aliases. Keep English implementation and bilingual API documentation.
- Every consumer pins an exact qualified released Wang compiler hash and package version/commit lock. CWANG=0 only; no developer-side C toolchain. Do not claim a compiler release that does not exist.
- Registry counters and owner fields are private; mutate through admitted methods only. Registry is deterministic test ownership only, not OS authority. Distinct mock owner namespaces, exact generation, serial, kind and live state before every effect. Never treat receipt State as authority. Never open or request real hardware from unit tests.
- Validate ranges before multiplication; bounded payload and frame ring budgets; signed 64-bit timestamps and serials, explicit exhaustion instead of wrap. No implicit buffer copy on validation or unbounded allocations.
- Keep actual device sessions and permissions in separately versioned provider modules. Host callbacks, close/detach drain, and physical permission remain provider qualification responsibilities.
- Run only affected strict tests on a current qualified compiler during development; final public CI only genuinely free standard public runners. Synthetic results are not physical camera/audio evidence. Clean only owned disposable outputs; preserve reusable verified cache and user artifacts.
- Record actual exact test evidence, no invented pass or pending scope promotion; no huge files, global installs, or automatic OS access.
