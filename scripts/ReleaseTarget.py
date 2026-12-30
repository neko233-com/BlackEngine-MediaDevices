#!/usr/bin/env python3
"""Strict read-only consumer of Wang exact scoped release target receipts.
Metadata validation does not itself replay the independently reviewed
qualification evidence. Caller pins actual approved receipt SHA and official
asset API identity, verifies downloaded payload/sums and compiler/host bytes.
"""
import gzip, hashlib, json, os, pathlib, re, shutil, tempfile
from typing import Any

class Refusal(ValueError): pass
def require(ok:Any,message:str):
    if not ok: raise Refusal(message)
def sha_bytes(b:bytes)->str:return hashlib.sha256(b).hexdigest()
TARGETS={
 "aarch64-apple-darwin":("tar.gz", "mac-primary-stock0", "Darwin", "arm64", "in-tree-macho-experimental"),
 "x86_64-unknown-linux-musl":("tar.gz", "linux-x64-stock0", "Linux", "x86_64", "in-tree-elf-experimental"),
 "aarch64-unknown-linux-musl":("tar.gz", "linux-arm64-stock0", "Linux", "aarch64", "in-tree-elf-experimental"),
 "x86_64-pc-windows-msvc":("msi", "windows-x64-stock0", "Windows", "x86_64", "in-tree-pe"),
 "aarch64-pc-windows-msvc":("msi", "windows-arm64-stock0", "Windows", "aarch64", "in-tree-pe-experimental"),
}
HEX64=re.compile(r"^[0-9a-f]{64}$")
HEX40=re.compile(r"^[0-9a-f]{40}$")
SAFE=re.compile(r"^[A-Za-z0-9._-]+$")
def integer(v,lo,hi): return type(v) is int and lo<=v<=hi
def plain(v,pattern): return isinstance(v,str) and pattern.fullmatch(v) is not None
def exact(d,keys,where):
    require(isinstance(d,dict) and set(d)==set(keys.split()),f"{where}: exact schema mismatch")
def json_load(data:bytes):
    def unique(pairs):
        d={}
        for k,v in pairs:
            require(k not in d,"duplicate JSON member")
            d[k]=v
        return d
    def bad(_):raise Refusal("nonfinite JSON value")
    return json.loads(data,object_pairs_hook=unique,parse_constant=bad)
def receipt_metadata(data:bytes, filename:str, approved_sha:str, tag:str, target_expected:str, commit:str, tree:str):
    require(tag=="v1.0.11","unreviewed release schema version")
    require(plain(approved_sha,HEX64),"independently approved receipt SHA required")
    require(isinstance(data,bytes) and 0<len(data)<=65536,"receipt extent")
    require(sha_bytes(data)==approved_sha,"receipt SHA not independently approved")
    r=json_load(data)
    exact(r,"format tag source_commit source_tree target global_complete compiler_sha256 host_sha256 package checksums wasm qualification","receipt")
    require(r["format"]=="wang.release-target/1" and r["tag"]==tag and r["global_complete"] is False and r["target"] in TARGETS,"receipt scope/version")
    for k in ("source_commit","source_tree"):require(plain(r[k],HEX40),k)
    require(plain(r["compiler_sha256"],HEX64),"compiler_sha256")
    require(plain(r["host_sha256"],HEX64) or (r["host_sha256"] is None and r["target"] in ("x86_64-unknown-linux-musl","aarch64-unknown-linux-musl")),"host_sha256")
    require(r["source_commit"]==commit and r["source_tree"]==tree and r["target"]==target_expected,"receipt requested source/tree/target mismatch")
    target=r["target"]; ext,scope,host_os,host_arch,provider=TARGETS[target]
    asset=f"wang-{tag[1:]}-{target}.{ext}"; sums=f"SHA256SUMS-{target}"; evidence=f"wang-release-evidence-{target}.tar.gz"; receipt=f"wang-release-target-{target}.json"
    require(filename==receipt,"wrong receipt filename")
    w=r["wasm"];exact(w,"manifest_sha256 runtime_sha256 runtime_bytes origin","wasm")
    for k in ("manifest_sha256","runtime_sha256"):require(plain(w[k],HEX64),k)
    require(integer(w["runtime_bytes"],1,64*1024*1024),"wasm byte extent")
    o=w["origin"];exact(o,"kind workflow run_id run_attempt artifact_id custody_sha256","wasm.origin")
    require(o["kind"]=="hosted-standard-native" and o["workflow"]=="final-primary.yml","wrong Wasm origin")
    for k in ("run_id","run_attempt","artifact_id"):require(integer(o[k],1,2**63-1),"wasm "+k)
    require(plain(o["custody_sha256"],HEX64),"wasm custody")
    q=r["qualification"];require(isinstance(q,dict),"qualification shape")
    kind=q.get("kind")
    base="kind scope provider cwang host_os host_arch rustc_version rustc_commit source_clean build_receipt_sha256 raw_evidence_sha256 completion_receipt_sha256 provider_receipt_sha256 install_receipt_sha256 evidence"
    if kind=="hosted-standard-native":base+=" run_id run_attempt workflow"
    else:require(kind=="local-native" and target=="aarch64-apple-darwin","unapproved local qualification target")
    if "redacted_from_sha256" in q:base+=" redacted_from_sha256"
    exact(q,base,"qualification")
    require(q["scope"]==scope and q["cwang"]=="0" and q["host_os"]==host_os and q["host_arch"]==host_arch and q["source_clean"] is True,"wrong qualification scope")
    require(q["provider"]==provider,"qualification provider")
    require(q["rustc_version"]=="1.100.1" and q["rustc_commit"]=="20ddd01716a87c0fcf06ae4752d85a4abc15bcdf","wrong Rust provenance")
    for k in ("build_receipt_sha256","raw_evidence_sha256","completion_receipt_sha256","provider_receipt_sha256","install_receipt_sha256"):require(plain(q[k],HEX64),k)
    if kind=="hosted-standard-native":
        for k in ("run_id","run_attempt"):require(integer(q[k],1,2**63-1),k)
        workflow={"aarch64-apple-darwin":"final-primary.yml","x86_64-unknown-linux-musl":"linux-final.yml","aarch64-unknown-linux-musl":"linux-final.yml","x86_64-pc-windows-msvc":"windows-x64-final.yml","aarch64-pc-windows-msvc":"windows-arm64-final.yml"}[target]
        require(q["workflow"]==workflow,"wrong target qualification workflow")
    file_rows=[(sums,r["checksums"],1048576),(evidence,q["evidence"],134217728),(asset,r["package"],512*1024*1024)]
    for name,row,limit in file_rows:
        exact(row,"name bytes sha256",name)
        require(row["name"]==name and integer(row["bytes"],1,limit) and plain(row["sha256"],HEX64),"invalid file row "+name)
    if "redacted_from_sha256" in q:
        require(q["redacted_from_sha256"]==q["raw_evidence_sha256"] and q["evidence"]["sha256"]!=q["raw_evidence_sha256"],"redaction provenance mismatch")
    else:require(q["evidence"]["sha256"]==q["raw_evidence_sha256"],"raw/public evidence differs without redaction provenance")
    file_rows.append((receipt,{"name":receipt,"bytes":len(data),"sha256":approved_sha},65536))
    return r,file_rows

def stable_version(tag):
    require(isinstance(tag,str) and re.fullmatch(r"v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)",tag),"invalid stable tag")
    return tuple(map(int,tag[1:].split(".")))

def bounded_release_inventory(fetch_page):
    recent=[];seen=set()
    for page in range(1,36):
        batch=fetch_page(page)
        require(isinstance(batch,list) and len(batch)<=30,"invalid release inventory page")
        for row in batch:
            require(isinstance(row,dict) and type(row.get("id")) is int and row["id"]>0 and row["id"] not in seen,"duplicate/moving release inventory")
            seen.add(row["id"]);recent.append(row)
        require(len(recent)<=1024,"release inventory exceeds bound")
        if len(batch)<30:return recent
    raise Refusal("unterminated release inventory")

def release_scope(release,latest,recent,tag,repo):
    require(tag=="v1.0.11","current audited scoped release schema is v1.0.11; update for newer verified release, no downgrade")
    require(release.get("tag_name")==tag and release.get("draft") is False and release.get("prerelease") is False and bool(release.get("published_at")),"not official published stable tag")
    require(latest.get("draft") is False and latest.get("prerelease") is False and bool(latest.get("published_at")) and (1,0,10)<=stable_version(latest.get("tag_name"))<=stable_version(tag),"newer or invalid global Latest")
    require(isinstance(recent,list) and len(recent)<=1024,"unexpected recent release metadata scope")
    for row in recent:
        if row.get("draft") is False and row.get("prerelease") is False and row.get("published_at") and isinstance(row.get("tag_name"),str) and re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+",row["tag_name"]):
            require(stable_version(row["tag_name"])<=stable_version(tag),"newer canonical stable scoped release exists")
    require(type(release.get("id")) is int and release["id"]>0,"invalid release id")
    names=[a["name"] for a in release["assets"]]
    require(len(names)==len(set(names)),"duplicate release assets")
    return {a["name"]:a for a in release["assets"]}

def asset_identity(assets,row,repo,tag):
    name=row["name"];require(name in assets,"required scoped release asset unavailable")
    a=assets[name]
    require(a.get("state")=="uploaded" and a.get("browser_download_url")==f"https://github.com/{repo}/releases/download/{tag}/{name}" and type(a.get("id")) is int and a["id"]>0 and type(a.get("size")) is int and a["size"]==row["bytes"] and a.get("digest")=="sha256:"+row["sha256"],"official scoped asset metadata mismatch: "+name)
    return {"id":a["id"],"name":name,"bytes":row["bytes"],"sha256":row["sha256"]}

def verify_asset_rows(assets,rows,repo,tag):
    return {name:asset_identity(assets,row,repo,tag) for name,row,_ in rows}

def digest_file(path):
    with path.open("rb") as stream:return hashlib.file_digest(stream,"sha256").hexdigest()

def unpack_verified_unix(archive,receipt,output):
    # A single bounded streaming USTAR pass. No tarfile extraction, PAX/GNU
    # extensions, links, directories, traversal or arbitrary output paths.
    archive=pathlib.Path(archive);output=pathlib.Path(output)
    require(receipt["target"] in ("aarch64-apple-darwin","x86_64-unknown-linux-musl","aarch64-unknown-linux-musl"),"not a Unix archive target")
    package=receipt["package"]
    require(archive.is_file() and not archive.is_symlink() and archive.stat().st_size==package["bytes"] and digest_file(archive)==package["sha256"],"archive exact approved bytes")
    require(not output.exists() and not output.is_symlink() and output.parent.is_dir() and not output.parent.is_symlink() and output.parent.resolve()==output.parent.absolute(),"fresh owned output directory required")
    host="libwang_host.dylib" if receipt["target"]=="aarch64-apple-darwin" else "libwang_host.so"
    expected={"wang":receipt["compiler_sha256"]}
    if receipt["host_sha256"] is not None:expected[host]=receipt["host_sha256"]
    else:require(receipt["target"] in ("x86_64-unknown-linux-musl","aarch64-unknown-linux-musl"),"host may be absent only for Linux static package")
    got={}
    def octal(raw):
        q=raw.rstrip(b"\0 ").lstrip(b" ")
        require(bool(q) and all(48<=x<=55 for x in q),"non-octal USTAR field")
        return int(q,8)
    staging=pathlib.Path(tempfile.mkdtemp(prefix=".wang-scoped-",dir=output.parent))
    try:
        with gzip.open(archive,"rb") as f:
            total=0
            while True:
                header=f.read(512);require(len(header)==512,"truncated USTAR")
                if header==bytes(512):
                    require(f.read(512)==bytes(512),"missing second USTAR terminator")
                    tail=0
                    for chunk in iter(lambda:f.read(65536),b""):
                        tail+=len(chunk);require(tail<=1048576 and not any(chunk),"nonzero/excess USTAR tail")
                    break
                require(header[257:263]==b"ustar\0" and header[263:265]==b"00","not canonical USTAR")
                require(header[156:157] in (b"0",b"\0") and not any(header[157:257]) and not any(header[345:500]),"nonregular/linked/prefixed member")
                require(octal(header[148:156])==sum(header[:148])+8*32+sum(header[156:]),"USTAR checksum")
                name=header[:100].split(b"\0",1)[0].decode("ascii")
                require(name in expected and name not in got and header[:100]==name.encode()+bytes(100-len(name)),"unsafe/extra/duplicate package member")
                size=octal(header[124:136]);mode=octal(header[100:108]);total+=size
                require(integer(size,1,128*1024*1024) and total<=256*1024*1024,"package member extent")
                if name=="wang":require(mode&0o111,"compiler not executable")
                h=hashlib.sha256();left=size
                with (staging/name).open("xb") as stream:
                    while left:
                        block=f.read(min(left,1024*1024));require(bool(block),"short USTAR member")
                        h.update(block);stream.write(block);left-=len(block)
                pad=(-size)%512;require(f.read(pad)==bytes(pad),"invalid USTAR member padding")
                got[name]=h.hexdigest();require(got[name]==expected[name],"package member hash mismatch")
                (staging/name).chmod(0o755)
        require(got==expected,"missing exact compiler/host members")
        require(not output.exists() and not output.is_symlink(),"output appeared")
        staging.rename(output)
        return {"compiler":output/"wang","host":output/host if host in expected else None}
    finally:
        if staging.is_dir() and not staging.is_symlink():shutil.rmtree(staging)

def source_test_declarations(source):
    # Preflight spelling/count only. Exact compiler checked --list inventory
    # remains authoritative and must agree with the reviewed source names.
    return re.findall(r"(?m)^[ \t]*@Test(?:[ \t]+|[ \t]*\r?\n[ \t]*)fn[ \t]+(\w+)[ \t]*\(",source)
