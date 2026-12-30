#!/usr/bin/env python3
"""Public standard Linux/macOS ARM64 qualification; no device, service, or legacy fallback."""
import base64, hashlib, json, os, pathlib, re, runpy, shutil, signal, struct, subprocess, sys, tarfile, time, tomllib

P = pathlib.Path
E = os.environ
API_TOKEN = E.pop("WANG_PUBLIC_API_TOKEN","")  # do not inherit in compiler/Git/CDN subprocesses
MODULES = {
    "BlackEngine-MediaDevices": "MediaDevices",
    "BlackEngine-CameraCapture": "CameraCapture",
    "BlackEngine-AudioInput": "AudioInput",
    "BlackEngine-AudioOutput": "AudioOutput",
    "BlackEngine-MotionCapture": "MotionCapture",
}
REPO = "neko233-com/wang-mig"
DEPENDENCY = "https://github.com/neko233-com/BlackEngine-MediaDevices"
MODULE = E["MODULE"]
SHORT = MODULES[MODULE]
SOURCE_COMMIT = E["SOURCE_COMMIT"]
TAG = E["RELEASE_TAG"]
RELEASE_COMMIT = E["RELEASE_COMMIT"]
RELEASE_TREE = E["RELEASE_TREE"]
RELEASE_RECEIPT_SHA = E["RELEASE_RECEIPT_SHA256"]
SUMS_SHA = E["SUMS_SHA256"]
EXPECTED = int(E["EXPECTED_TESTS"])
MAC = E["QUAL_ARCH"] == "macos-arm64"
ARCH = {"arm64": "aarch64", "x64": "x86_64", "macos-arm64": "aarch64"}[E["QUAL_ARCH"]]
TARGET = "aarch64-apple-darwin" if MAC else ARCH + "-unknown-linux-musl"
MACHINE = {"aarch64": 183, "x86_64": 62}[ARCH]
NATIVE = "macos" if MAC else {"aarch64": "linux-arm64", "x86_64": "linux"}[ARCH]
HOST_OS = "macos" if MAC else "linux"
HOST_LEAF = "libwang_host.dylib" if MAC else "libwang_host.so"
TEMP = P(E["RUNNER_TEMP"]).resolve(strict=True)
WORK, RECEIPTS = TEMP / "media-qualification-work", TEMP / "media-qualification-receipts"
ROOT = P(sys.argv[1]).resolve(strict=True)
GATE = P(__file__).resolve().parent.parent
TARGET_HELPER = P(__file__).resolve().with_name("ReleaseTarget.py")
MAX_LOG = 1024 * 1024
MAX_RECEIPTS = 8 * 1024 * 1024

def need(condition, message):
    if not condition:
        raise RuntimeError(message)

def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def exact(text, size):
    return isinstance(text, str) and re.fullmatch(r"[0-9a-f]{" + str(size) + "}", text) is not None

def save():
    (RECEIPTS / "qualification.json").write_text(json.dumps(receipt, sort_keys=True, indent=2) + "\n")

def receipt_bytes():
    return sum(p.stat().st_size for p in RECEIPTS.iterdir() if p.is_file())

def capture(label, args, cwd=ROOT, env=None, timeout=90, expect=0):
    """Only own launched process group, fail closed and terminate lane on watchdog."""
    out, err = RECEIPTS / (label + ".out"), RECEIPTS / (label + ".err")
    with out.open("xb") as so, err.open("xb") as se:
        proc = subprocess.Popen(list(map(str, args)), cwd=cwd, env=env, stdout=so, stderr=se, start_new_session=True)
        end = time.monotonic() + timeout
        while proc.poll() is None:
            if (time.monotonic() > end or out.stat().st_size > MAX_LOG or err.stat().st_size > MAX_LOG
                    or receipt_bytes() > MAX_RECEIPTS or shutil.disk_usage(WORK).free < 1024**3):
                # The child leader is still ours and unreaped. Its exact
                # group is owned. Other internal groups are not presumed
                # retired; fail the whole lane, do not continue on timeout.
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                proc.wait(timeout=5)
                for path in (out, err):
                    if path.stat().st_size > MAX_LOG:
                        with path.open("r+b") as stream:
                            stream.truncate(MAX_LOG)
                receipt["steps"][label] = {"exit": proc.returncode, "watchdog": True, "stdout_sha256": digest(out), "stderr_sha256": digest(err)}
                save()
                raise RuntimeError(label + " bounded watchdog; lane incomplete")
            time.sleep(.1)
    for path in (out, err):
        if path.stat().st_size > MAX_LOG:
            with path.open("r+b") as stream:
                stream.truncate(MAX_LOG)
            raise RuntimeError(label + " log exceeded bound")
    need(receipt_bytes() <= MAX_RECEIPTS, "aggregate receipt bound")
    receipt["steps"][label] = {"exit": proc.returncode, "stdout_sha256": digest(out), "stderr_sha256": digest(err)}
    save()
    if expect == "negative":
        need(proc.returncode > 0 and proc.returncode not in (124, 137), label + " did not refuse normally")
    else:
        need(proc.returncode == expect, label + " failed; exact logs retained")
    return out.read_text()

def git(root, *args):
    return subprocess.check_output(["/usr/bin/git", "--no-replace-objects", "-C", str(root), *args], text=True, timeout=20).strip()

def clean_source():
    need(git(ROOT, "rev-parse", "HEAD") == SOURCE_COMMIT and git(ROOT, "status", "--porcelain") == "", "module checkout not exact/clean")

def fetch(url, path, limit, seconds=40):
    need(url.startswith("https://api.github.com/") or url.startswith("https://github.com/"), "unexpected download root")
    # Only exact public repository API metadata uses the runner's read-only
    # token. Supply Authorization on stdin (never command args/logs), do
    # not redirect it; public release CDN downloads remain unauthenticated.
    api_call=url.startswith("https://api.github.com/repos/neko233-com/")
    token=API_TOKEN if api_call else ""
    need(not api_call or (0<len(token)<=512 and "\n" not in token and "\r" not in token),"required scoped public API read token")
    auth=["--header","@-","--max-redirs","0"] if api_call else ["--location"]
    header=("Authorization: Bearer "+token+"\n").encode() if api_call else None
    subprocess.run(["/usr/bin/curl", "-q", "--fail", "--silent", "--show-error", *auth,
                    "--proto", "=https", "--proto-redir", "=https", "--max-time", str(seconds),
                    "--max-filesize", str(limit), "-o", str(path), url], input=header,check=True, timeout=seconds + 5)
    need(path.is_file() and not path.is_symlink() and 0 < path.stat().st_size <= limit, "download extent")

def api(path, label):
    target = WORK / (label + ".json")
    fetch("https://api.github.com/repos/" + path, target, 1024 * 1024)
    return json.loads(target.read_text())

def elf(path, stock=False):
    need(path.is_file() and not path.is_symlink() and 64 <= path.stat().st_size <= 128*1024**2, "ELF file extent")
    data = path.read_bytes()
    need(data[:7] == b"\x7fELF\x02\x01\x01", "ELF64 little endian")
    kind, machine = struct.unpack_from("<HH", data, 16)
    need(machine == MACHINE and kind in (2, 3), "wrong ELF ISA/type")
    if stock:
        offset = struct.unpack_from("<Q", data, 32)[0]
        entry, count = struct.unpack_from("<HH", data, 54)
        need(kind == 3 and entry == 56 and 0 < count <= 128 and offset + entry * count <= len(data), "stock PIE envelope")
        headers = [struct.unpack_from("<IIQQQQQQ", data, offset + i*entry) for i in range(count)]
        need(all(t != 3 and (f&3) != 3 and o+fs <= len(data) and fs <= ms for t,f,o,v,pa,fs,ms,al in headers), "stock ELF interp/W^X/extent")
        dynamic = [(o, fs) for t,f,o,v,pa,fs,ms,al in headers if t == 2]
        need(len(dynamic) == 1, "stock dynamic table")
        o, fs = dynamic[0]
        need(fs % 16 == 0, "dynamic entry extent")
        for at in range(o, o+fs, 16):
            tag, value = struct.unpack_from("<qQ", data, at)
            need(tag != 1, "stock ELF DT_NEEDED")
            if tag == 0:
                break
        else:
            raise RuntimeError("missing dynamic terminator")
    return {"machine": machine, "type": kind, "sha256": digest(path), "bytes": len(data)}

def native_image(path, stock=False):
    if not MAC:
        return elf(path, stock=stock)
    need(path.is_file() and not path.is_symlink() and 32 <= path.stat().st_size <= 128*1024**2, "Mach-O extent")
    with path.open("rb") as stream:
        header=stream.read(32)
    magic,cpu,subtype,kind=struct.unpack_from("<IIII",header)
    need(magic==0xfeedfacf and cpu==0x0100000c and kind==2, "thin Mach-O ARM64 executable")
    if stock:
        capture("native-image-signature", ["/usr/bin/codesign","--verify","--strict",path],cwd=WORK)
    return {"format":"mach-o64","machine":cpu,"type":kind,"sha256":digest(path),"bytes":path.stat().st_size}

def release_assets(label):
    explicit=api(REPO + "/releases/tags/" + TAG,label+"-tag")
    latest=api(REPO + "/releases/latest",label+"-global-latest")
    # Read complete bounded release inventory; newer scoped stable tags may
    # not be designated global Latest or ordered by semver/creation date.
    recent=rt["bounded_release_inventory"](lambda page:api(REPO+f"/releases?per_page=30&page={page}",label+f"-recent-{page:02}"))
    assets=rt["release_scope"](explicit,latest,recent,TAG,REPO)
    return explicit,latest,assets

def acquire():
    release,latest,assets=release_assets("release")
    version=rt["stable_version"](TAG)
    need(version>=(1,0,11),"legacy Wang unsupported")

    ref = api(REPO + "/git/ref/tags/" + TAG, "release-ref")
    need(ref.get("ref") == "refs/tags/" + TAG, "exact release ref")
    ref_object = ref["object"].copy()
    obj = ref["object"]
    for i in range(4):
        if obj["type"] == "commit":
            break
        need(obj["type"] == "tag" and exact(obj["sha"], 40), "invalid annotated release ref")
        tag = api(REPO + "/git/tags/" + obj["sha"], "release-tag-" + str(i))
        obj = tag["object"]
    need(obj["type"] == "commit" and obj["sha"] == RELEASE_COMMIT, "release commit pin mismatch")
    commit=api(REPO+"/commits/"+RELEASE_COMMIT,"release-source")
    need(commit["sha"]==RELEASE_COMMIT and commit["commit"]["tree"]["sha"]==RELEASE_TREE,"official release source tree pin")
    proof_name="wang-release-target-"+TARGET+".json"
    proof=assets[proof_name]
    need(proof.get("digest")=="sha256:"+RELEASE_RECEIPT_SHA and type(proof.get("size")) is int and 0<proof["size"]<=65536,"approved target receipt unavailable or digest mismatch")
    proof_row={"name":proof_name,"bytes":proof["size"],"sha256":RELEASE_RECEIPT_SHA}
    rt["asset_identity"](assets,proof_row,REPO,TAG)
    base="https://github.com/"+REPO+"/releases/download/"+TAG+"/"
    proof_path=WORK/proof_name
    fetch(base+proof_name,proof_path,65536)
    need(proof_path.stat().st_size==proof_row["bytes"],"target receipt byte extent")
    scoped,rows=rt["receipt_metadata"](proof_path.read_bytes(),proof_name,RELEASE_RECEIPT_SHA,TAG,TARGET,RELEASE_COMMIT,RELEASE_TREE)
    identities=rt["verify_asset_rows"](assets,rows,REPO,TAG)
    need(scoped["checksums"]["sha256"]==SUMS_SHA,"reviewed target SHA256SUMS pin mismatch")
    # Exact evidence is bound through independently reviewed receipt SHA
    # and official asset identity. Do not replay/download the large raw
    # qualification evidence for each tiny downstream package.
    shutil.copyfile(proof_path,RECEIPTS/"release-target.json")
    name=scoped["package"]["name"];sum_name=scoped["checksums"]["name"]
    for leaf,limit in ((sum_name,1024*1024),(name,64*1024**2)):
        expected=identities[leaf];target=WORK/leaf
        fetch(base+leaf,target,limit,120)
        need(target.stat().st_size==expected["bytes"] and digest(target)==expected["sha256"],"exact target package/checksum bytes")
    need((WORK/sum_name).read_bytes()==f'{scoped["package"]["sha256"]}  {name}\n'.encode(),"exact target one-row SHA256SUMS mismatch")
    payload=rt["unpack_verified_unix"](WORK/name,scoped,WORK/"verified-payload")
    wang=payload["compiler"]
    receipt["host_payload_sha256"]=digest(payload["host"]) if payload["host"] is not None else None
    receipt["release"]={"repo":REPO,"tag":TAG,"commit":RELEASE_COMMIT,"tree":RELEASE_TREE,"release_id":release["id"],"ref_object":ref_object,"global_latest_at_acquisition":latest["tag_name"],"target_receipt_sha256":RELEASE_RECEIPT_SHA,"target_sums_sha256":SUMS_SHA,"archive_sha256":digest(WORK/name),"archive_bytes":(WORK/name).stat().st_size,"asset_identities":identities,"scope":scoped["qualification"]["scope"],"qualification_kind":scoped["qualification"]["kind"],"provider":scoped["qualification"]["provider"],"raw_evidence_sha256":scoped["qualification"]["raw_evidence_sha256"],"public_evidence_downloaded":False}

    receipt["compiler"]=native_image(wang)
    (WORK/name).unlink()
    save()
    return wang

def toolchain_metadata(raw):
    need(0<len(raw)<=4096,"toolchain sidecar extent")
    document=tomllib.loads(raw.decode("utf-8"))
    need(document=={"schema":"wang-toolchain/1","wang":{"version":TAG[1:],"tag":TAG}},"toolchain sidecar requires exact latest stable release; absent/unknown fields refused")
    return hashlib.sha256(raw).hexdigest()

def toolchain_sidecars(root):
    tracked={p for p in git(root,"ls-files","-z").split("\0") if p}
    manifests=sorted(p for p in tracked if p=="wang.toml" or p.endswith("/wang.toml"))
    need(manifests and len(manifests)<=64,"toolchain declaration project scope")
    expected=set()
    rows=[]
    for manifest in manifests:
        source=root/manifest
        side=source.parent/"wang-toolchain.toml"
        rel=side.relative_to(root).as_posix()
        need(source.is_file() and source.resolve()==source and side.is_file() and side.resolve()==side and rel in tracked,"each tracked manifest requires adjacent ordinary tracked toolchain sidecar")
        expected.add(rel)
        need(0<side.stat().st_size<=4096,"toolchain declaration exceeds byte bound")
        rows.append({"manifest":manifest,"sidecar":rel,"sha256":toolchain_metadata(side.read_bytes())})
    need(expected=={p for p in tracked if p=="wang-toolchain.toml" or p.endswith("/wang-toolchain.toml")},"orphan or missing toolchain declaration")
    return rows

def dependency(wang, stock, acquire_env):
    lock = ROOT / "wang.lock"
    manifest = tomllib.loads((ROOT/"wang.toml").read_text())
    deps = manifest.get("dependencies", {})
    if MODULE == "BlackEngine-MediaDevices":
        need(not deps and not lock.exists(), "unexpected dependency or lock for base module")
        capture("ordinary-get",[wang,"get","."],env=stock)
        need(not lock.exists(), "base module generated unexpected lock")
        return None
    need(lock.is_file() and not lock.is_symlink(), "missing immutable v3 dependency lock")
    before = digest(lock)
    doc=tomllib.loads(lock.read_text())
    need(doc.get("version")==3 and set(doc)=={"version","packages"} and len(doc["packages"])==1, "unsupported dependency graph")
    entry=doc["packages"][0]
    need(set(entry)=={"name","git","selector","tag","commit"} and entry["name"]=="MediaDevices" and entry["git"]==DEPENDENCY and entry["selector"]=="branch" and entry["tag"]=="main" and exact(entry["commit"],40), "exact MediaDevices dependency only")
    need(set(deps)=={"MediaDevices"} and deps["MediaDevices"]=={"git":DEPENDENCY,"branch":"main"}, "canonical dependency declaration")
    # Explicit current family graph: verify required language metadata at
    # the exact locked public commit before the source acquisition.
    side=api("neko233-com/BlackEngine-MediaDevices/contents/wang-toolchain.toml?ref="+entry["commit"],"locked-toolchain")
    need(side.get("type")=="file" and side.get("path")=="wang-toolchain.toml" and side.get("encoding")=="base64" and 0<side.get("size",0)<=4096,"locked dependency lacks explicit toolchain declaration")
    raw=base64.b64decode(side["content"].replace("\n",""),validate=True)
    need(len(raw)==side["size"],"dependency metadata extent")
    side_hash=toolchain_metadata(raw)
    installed=capture("exact-install",[wang,"get",".","--install","MediaDevices","--commit",entry["commit"],"--reachable"],env=acquire_env,timeout=120)
    need(digest(lock)==before, "exact installation changed reviewed lock")
    # Use Wang's own exact resolution receipt, not a guessed cache slot.
    lines=installed.splitlines()
    need(len(lines)==2 and lines[0]=="resolved 1 package(s)" and lines[1].startswith("  "),"unexpected exact installed package receipt")
    checkout=P(lines[1][2:])
    namespace=(P(stock["WANG_HOME"])/"pkg"/"installed-v1").resolve(strict=True)
    need(checkout.is_absolute() and checkout.resolve()==checkout and checkout.is_relative_to(namespace) and checkout.is_dir() and git(checkout,"rev-parse","HEAD")==entry["commit"] and git(checkout,"remote","get-url","origin")==DEPENDENCY and git(checkout,"status","--porcelain")=="","unexpected installed source custody")
    installed_metadata=toolchain_sidecars(checkout)
    need(installed_metadata==[{"manifest":"wang.toml","sidecar":"wang-toolchain.toml","sha256":side_hash}],"locked dependency toolchain graph differs")
    capture("ordinary-get",[wang,"get","."],env=stock)
    need(digest(lock)==before, "ordinary get changed reviewed lock")
    receipt["dependency"]={"alias":"MediaDevices","commit":entry["commit"],"lock_sha256":before,"toolchain_declaration":installed_metadata}
    save()
    return before

def test_results(text, scope, test, expected_count, names, modules):
    doc=json.loads(text)
    expected={"files":1,"passed":expected_count,"failed":0,"skipped":0,"unsupported":0,"total":expected_count}
    need(doc["format"]=="wang-tests-result/1" and doc["scope"]==scope and doc["ok"] is True and doc["counts"]==expected and not doc["diagnostics"], "strict result aggregate")
    rows=doc["files"]
    need(len(rows)==1 and rows[0]["file"]==test.name and not rows[0]["excluded"] and not rows[0]["diagnostics"] and rows[0]["counts"]=={k:v for k,v in expected.items() if k!="files"}, "strict file receipt")
    cases=rows[0]["cases"]
    need(len(cases)==expected_count and all(c["status"]=="pass" and c["skip_reason"] is None and not c["diagnostics"] for c in cases), "strict terminal case statuses")
    need({(c["name"],c["module"]) for c in cases}==modules and {c["name"] for c in cases}==names, "case identities differ from checked inventory")

def qualify():
    need(E["GITHUB_ACTIONS"]=="true" and E["GITHUB_REPOSITORY"]=="neko233-com/BlackEngine-MediaDevices" and E["GITHUB_REF"]=="refs/heads/main", "only exact public hosted workflow")
    need(git(GATE,"rev-parse","HEAD")==E["GITHUB_SHA"] and git(GATE,"status","--porcelain")=="", "qualification source changed")
    need(exact(SOURCE_COMMIT,40) and exact(RELEASE_COMMIT,40) and exact(RELEASE_TREE,40) and exact(RELEASE_RECEIPT_SHA,64) and exact(SUMS_SHA,64) and 1<=EXPECTED<=999 and re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+",TAG), "invalid qualification pin")
    need(os.uname().sysname==("Darwin" if MAC else "Linux") and os.uname().machine==("arm64" if MAC else ARCH) and E["RUNNER_ARCH"]=={"aarch64":"ARM64","x86_64":"X64"}[ARCH], "runner architecture mismatch")
    source_repo="neko233-com/"+MODULE
    meta=api(source_repo,"source-repo")
    need(meta["full_name"]==source_repo and meta["visibility"]=="public" and meta["private"] is False and meta["default_branch"]=="main", "source repository scope")
    main=api(source_repo+"/git/ref/heads/main","source-main")
    need(main["ref"]=="refs/heads/main" and main["object"]["type"]=="commit" and main["object"]["sha"]==SOURCE_COMMIT, "source pin is not reviewed current main")
    clean_source()
    receipt["gate"]={"commit":E["GITHUB_SHA"],"tree":git(GATE,"rev-parse","HEAD^{tree}"),"run_id":E["GITHUB_RUN_ID"],"run_attempt":E["GITHUB_RUN_ATTEMPT"]}
    receipt["source_tree"]=git(ROOT,"rev-parse","HEAD^{tree}")
    receipt["toolchain_declarations"]=toolchain_sidecars(ROOT)
    save()
    receipt["host"]={"os":os.uname().sysname,"architecture":os.uname().machine,"kernel":os.uname().release,"runner_arch":E["RUNNER_ARCH"],"cwang":"0"}
    test_root=ROOT/"tests"
    need(test_root.is_dir() and not test_root.is_symlink(),"invalid test root")
    tracked=[p for p in git(ROOT,"ls-files","-z","--","tests").split("\0") if p]
    checked=[]
    for leaf in tracked:
        file=ROOT/leaf
        need(not file.is_symlink(),"symlink in tracked tests")
        if not leaf.endswith(".test.wang"):
            continue
        need(file.is_file() and file.resolve()==file and file.is_relative_to(test_root),"unsafe tracked test path")
        checked.append(file)
    observed=sorted(p for p in test_root.rglob("*.test.wang"))
    need(checked and len(set(checked))==len(checked) and sorted(checked)==observed and len(checked)<=32,"tracked test set differs from actual inventory")
    selections=[]
    for test in sorted(checked):
        declarations=rt["source_test_declarations"](test.read_text())
        names=set(declarations)
        need(len(names)==len(declarations)>0,"empty/duplicate source declarations")
        selections.append((test,names))
    need(sum(len(names) for _,names in selections)==EXPECTED,"reviewed total declaration count mismatch")
    wang=acquire()
    home=WORK/"home";home.mkdir()
    empty=WORK/"empty-path";empty.mkdir()
    stock_base={"PATH":str(empty),"HOME":str(home),"WANG_HOME":str(home/"wang"),"CWANG":"0","LANG":"C.UTF-8","TZ":"UTC","TMPDIR":str(WORK)}
    git_config={"GIT_TERMINAL_PROMPT":"0","GIT_CONFIG_GLOBAL":"/dev/null","GIT_CONFIG_NOSYSTEM":"1"}
    acquire_env={**stock_base,**git_config,"PATH":"/usr/bin:/bin"}
    stock=stock_base
    if MODULE != "BlackEngine-MediaDevices":
        # Installed-v3 source custody reads Git config and object identity on
        # every load. Allow that exact Git executable only, no compiler/SDK.
        # Deny Git transports after the explicit named-branch acquisition.
        git_only=WORK/"git-only";git_only.mkdir()
        need(P("/usr/bin/git").is_file() and os.access("/usr/bin/git",os.X_OK),"required trusted Git executable")
        (git_only/"git").symlink_to("/usr/bin/git")
        stock={**stock_base,**git_config,"PATH":str(git_only),"GIT_ALLOW_PROTOCOL":"","GIT_CONFIG_COUNT":"1","GIT_CONFIG_KEY_0":"protocol.allow","GIT_CONFIG_VALUE_0":"never"}
    receipt["source_custody_tools"]={"post_acquisition":"git-only, transports disabled" if stock is not stock_base else "empty PATH","native_abi_probe":"empty PATH"}
    need(capture("version",[wang,"version"],env=stock_base).strip()=="wang "+TAG[1:],"exact latest compiler version")
    target=json.loads(capture("targets",[wang,"targets","--json"],env=stock_base))
    rows=[r for r in target["native"] if r["name"]==NATIVE and r["triple"]==TARGET]
    need(target["format"]=="wang-targets/1" and target["host"]==ARCH+"-"+HOST_OS and len(rows)==1 and rows[0]["cwang"]=="0" and rows[0]["toolchain"] == receipt["release"]["provider"] and rows[0]["compiler_setting"] is None,"stock native target")
    receipt["provider"]=rows[0]["toolchain"];save()
    lock_hash=dependency(wang,stock,acquire_env)
    capture("ownership",[wang,"check",".","--ownership"],env=stock)
    receipt["inventory"]=[]
    for index,(test,names) in enumerate(selections):
        label=f"case-{index:02}"
        expected_count=len(names)
        d=json.loads(capture(label+"-inventory",[wang,"test",test,"--list","--json"],env=stock))
        need(d["format"]=="wang-tests/1" and d["ok"] is True and d["files"]==1 and d["total"]==d["runnable"]==expected_count and d["skipped"]==0 and not d["excluded"] and not d["diagnostics"],"checked runnable inventory")
        need(len(d["tests"])==expected_count and all(c["skip_reason"] is None and c["file"]==test.name for c in d["tests"]) and {c["function"] for c in d["tests"]}==names,"inventory case names")
        modules={(c["function"],c["module"]) for c in d["tests"]}
        need(len(modules)==expected_count,"duplicate inventory case")
        receipt["inventory"].append({"file":test.relative_to(ROOT).as_posix(),"source_sha256":digest(test),"cases":[{"function":name,"module":module} for name,module in sorted(modules)]})
        save()
        for scope,args in (("executed-vm-tests",[]),("executed-wbc-tests",["--wbc","--wbc-timeout-ms","10000"])):
            test_results(capture(label+"-"+scope,[wang,"test",test,"--strict","--result-json","-j1",*args],env=stock,timeout=120),scope,test,expected_count,names,modules)
        native=capture(label+"-native",[wang,"test",test,"--native","--strict","-v","-j1","--native-timeout-ms","60000"],env=stock,timeout=150)
        need(native.splitlines().count(f"native: {expected_count} passed, 0 failed, 0 unsupported, 1 file(s)")==1,"native exact strict aggregate")
        got=re.findall(r"(?m)^test (\w+) \.\.\. ok$",native)
        need(len(got)==expected_count and set(got)==names,"native checked receipt identities")
    need(sum(len(row["cases"]) for row in receipt["inventory"])==EXPECTED,"final exact tested union")
    probe=WORK/"NativeProbe.wang"
    probe.write_text('fn main(){const p=Runtime.Platform();AssertEq(Json.AsString(Json.Get(p,"os")),"'+HOST_OS+'");AssertEq(Json.AsString(Json.Get(p,"arch")),"'+ARCH+'");AssertEq(Json.AsString(Json.Get(p,"target")),"'+TARGET+'");AssertEq(Json.AsI64(Json.Get(p,"pointer_bits")),64);Io.Println("native-target-ok");}\n')
    dest=WORK/"native-probe"
    capture("native-abi-build",[wang,"build-bin",probe,"--backend","native","--target",NATIVE,"--no-plugins","-o",dest],env=stock_base)
    exe=dest/"NativeProbe"
    need(json.loads((dest/"wang.pack.json").read_text())["target"]=="bin-aot","native pack target")
    receipt["generated_native"]=native_image(exe,stock=True);save()
    need(capture("native-abi-run",[exe],env=stock_base,timeout=20).splitlines()==["native-target-ok"],"native target runtime")
    if MODULE=="BlackEngine-MediaDevices":
        fixture=WORK/"visibility";fixture.mkdir()
        shutil.copyfile(ROOT/"src/MediaDevices.wang",fixture/"MediaDevices.wang")
        for leaf in ("PositiveControl","PrivateMockRegistry","ReadonlyDescriptor"):
            shutil.copyfile(ROOT/"tests/fixtures"/(leaf+".wang.txt"),fixture/(leaf+".wang"))
        capture("visibility-positive",[wang,"check",fixture/"PositiveControl.wang","--ownership"],cwd=fixture,env=stock)
        capture("visibility-private-negative",[wang,"check",fixture/"PrivateMockRegistry.wang","--ownership"],cwd=fixture,env=stock,expect="negative")
        private=(RECEIPTS/"visibility-private-negative.err").read_text()+(RECEIPTS/"visibility-private-negative.out").read_text()
        need("private field `ActiveSerial`" in private,"exact private-field diagnostic")
        capture("visibility-readonly-negative",[wang,"check",fixture/"ReadonlyDescriptor.wang","--ownership"],cwd=fixture,env=stock,expect="negative")
        readonly=(RECEIPTS/"visibility-readonly-negative.err").read_text()+(RECEIPTS/"visibility-readonly-negative.out").read_text()
        need(re.search(r"(?i)(readonly|read-only).*Generation|Generation.*(readonly|read-only)",readonly),"exact readonly-field diagnostic")
    if lock_hash is None:
        need(not (ROOT/"wang.lock").exists(),"unexpected lock created")
    else:
        need(digest(ROOT/"wang.lock")==lock_hash,"checked lock changed")
    clean_source()
    need(toolchain_sidecars(ROOT)==receipt["toolchain_declarations"],"source toolchain declaration changed during gate")
    need(digest(wang)==receipt["compiler"]["sha256"],"compiler changed during gate")
    # The global Latest may intentionally remain previous or become this
    # same official tag. Recheck all four exact target asset identities and
    # stable tag/source; other platform append is not a changed target.
    current,latest,assets=release_assets("after")
    need(current["id"]==receipt["release"]["release_id"],"official release changed")
    after_ref=api(REPO+"/git/ref/tags/"+TAG,"release-ref-after")
    need(after_ref["ref"]=="refs/tags/"+TAG and after_ref["object"]==receipt["release"]["ref_object"],"release tag changed")
    for name,row in receipt["release"]["asset_identities"].items():
        need(rt["asset_identity"](assets,row,REPO,TAG)==row,"qualified target asset identity changed")
    receipt["release"]["global_latest_after"]=latest["tag_name"]
    current_main=api(source_repo+"/git/ref/heads/main","source-main-after")
    need(current_main["object"]["sha"]==SOURCE_COMMIT,"module main changed during gate; exact historical logs only")
    receipt["qualification"]="pure module exact source/WBC/native strict; no physical device or performance qualification"
    host_path=wang.parent/HOST_LEAF
    if receipt["host_payload_sha256"] is None:
        need(not MAC and not host_path.exists() and not host_path.is_symlink(),"unexpected Linux static host sidecar")
    else:
        need(host_path.is_file() and not host_path.is_symlink() and digest(host_path)==receipt["host_payload_sha256"],"host payload changed")
    receipt["passed"]=True;save()

need(TARGET_HELPER.is_file() and not TARGET_HELPER.is_symlink(),"missing owned scoped target verifier")
rt=runpy.run_path(str(TARGET_HELPER))
need(not WORK.exists() and not RECEIPTS.exists(),"qualification temporary paths must be fresh")
WORK.mkdir();RECEIPTS.mkdir()
receipt={"format":"blackengine-media-qualification/1","module":MODULE,"source_commit":SOURCE_COMMIT,"architecture":ARCH,"expected_tests":EXPECTED,"passed":False,"steps":{}}
save()
try:
    qualify()
except Exception as exc:
    receipt["error"]=str(exc)[:2048]
    save()
    raise
