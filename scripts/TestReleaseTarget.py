#!/usr/bin/env python3
# Synthetic receipt/API metadata controls only. Never call GitHub or Wang.
import ast, copy, gzip, hashlib, io, json, pathlib, runpy, tarfile, tempfile, unittest
rt=runpy.run_path(str(pathlib.Path(__file__).with_name("ReleaseTarget.py")))
REPO="neko233-com/wang-mig"; TAG="v1.0.11"; COMMIT="a"*40; TREE="b"*40
MAC="aarch64-apple-darwin"; LINUX="x86_64-unknown-linux-musl"
H=lambda c:c*64
def fixture(target=MAC,hosted=False):
    ext,scope,os,arch,provider=rt["TARGETS"][target]
    def row(name,b,c):return {"name":name,"bytes":b,"sha256":H(c)}
    r={"format":"wang.release-target/1","tag":TAG,"source_commit":COMMIT,"source_tree":TREE,"target":target,
       "global_complete":False,"compiler_sha256":H("1"),"host_sha256":H("2"),
       "package":row(f"wang-1.0.11-{target}.{ext}",100,"3"),"checksums":row(f"SHA256SUMS-{target}",90,"4"),
       "wasm":{"manifest_sha256":H("5"),"runtime_sha256":H("6"),"runtime_bytes":24,
               "origin":{"kind":"hosted-standard-native","workflow":"final-primary.yml","run_id":10,"run_attempt":1,"artifact_id":20,"custody_sha256":H("7")}},
       "qualification":{"kind":"hosted-standard-native" if hosted else "local-native","scope":scope,"provider":provider,"cwang":"0","host_os":os,"host_arch":arch,"rustc_version":"1.100.1","rustc_commit":"20ddd01716a87c0fcf06ae4752d85a4abc15bcdf","source_clean":True,"build_receipt_sha256":H("8"),"raw_evidence_sha256":H("9"),"completion_receipt_sha256":H("a"),"provider_receipt_sha256":H("b"),"install_receipt_sha256":H("c"),"evidence":row(f"wang-release-evidence-{target}.tar.gz",80,"9")}}
    if hosted:r["qualification"].update(run_id=30,run_attempt=1,workflow="final-primary.yml" if target==MAC else "linux-final.yml")
    return r
def verify(r,target=None,commit=COMMIT,tree=TREE,sha=None,raw=None):
    target=target or r["target"];b=json.dumps(r).encode() if raw is None else raw
    return rt["receipt_metadata"](b,f"wang-release-target-{target}.json",sha or hashlib.sha256(b).hexdigest(),TAG,target,commit,tree)
def api_release(tag=TAG,assets=None,**kwargs):
    return {"tag_name":tag,"draft":False,"prerelease":False,"published_at":"2026-12-30T00:00:00Z","id":11,"assets":[] if assets is None else assets,**kwargs}
def api_assets(rows):
    return [dict(name=name,id=i+1,state="uploaded",size=row["bytes"],digest="sha256:"+row["sha256"],browser_download_url=f"https://github.com/{REPO}/releases/download/{TAG}/{name}") for i,(name,row,_) in enumerate(rows)]

class Tests(unittest.TestCase):
    def rejects(self,r,**kw):
        with self.assertRaises((ValueError,KeyError,TypeError)):verify(r,**kw)
    def test_local_mac_old_global(self):
        r,rows=verify(fixture());a=api_assets(rows);release=api_release(assets=a)
        got=rt["release_scope"](release,api_release("v1.0.10"),[release],TAG,REPO)
        self.assertEqual(len(rt["verify_asset_rows"](got,rows,REPO,TAG)),4)
        self.assertEqual(r["qualification"]["provider"],"in-tree-macho-experimental")
    def test_hosted_mac(self):self.assertEqual(verify(fixture(hosted=True))[0]["qualification"]["kind"],"hosted-standard-native")
    def test_hosted_linux(self):self.assertEqual(verify(fixture(LINUX,True))[0]["target"],LINUX)
    def test_other_target_refused(self):self.rejects(fixture(),target=LINUX)
    def test_source_tree_refused(self):self.rejects(fixture(),tree="c"*40)
    def test_source_commit_refused(self):self.rejects(fixture(),commit="c"*40)
    def test_wrong_approved_sha(self):self.rejects(fixture(),sha=H("f"))
    def test_unknown_provider(self):
        r=fixture();r["qualification"]["provider"]="stock-unsupported";self.rejects(r)
    def test_unapproved_local_linux(self):self.rejects(fixture(LINUX))
    def test_wrong_hosted_workflow(self):
        r=fixture(hosted=True);r["qualification"]["workflow"]="other.yml";self.rejects(r)
    def test_claim_global_complete(self):
        r=fixture();r["global_complete"]=True;self.rejects(r)
    def test_unknown_key(self):
        r=fixture();r["unexpected"]=True;self.rejects(r)
    def test_duplicate_key(self):
        r=fixture();b=json.dumps(r).encode();b=b[:-1]+b',"tag":"v1.0.11"}';self.rejects(r,raw=b)
    def test_evidence_mismatch(self):
        r=fixture();r["qualification"]["evidence"]["sha256"]=H("f");self.rejects(r)
    def test_redacted_proof(self):
        r=fixture();r["qualification"]["redacted_from_sha256"]=r["qualification"]["raw_evidence_sha256"];r["qualification"]["evidence"]["sha256"]=H("f");verify(r)
        r["qualification"]["redacted_from_sha256"]=H("e");self.rejects(r)
    def test_missing_release_asset(self):
        _,rows=verify(fixture());a=api_assets(rows);a.pop()
        got=rt["release_scope"](api_release(assets=a),api_release("v1.0.10"),[],TAG,REPO)
        with self.assertRaises(ValueError):rt["verify_asset_rows"](got,rows,REPO,TAG)
    def test_modified_evidence_asset(self):
        _,rows=verify(fixture());a=api_assets(rows);a[1]["digest"]="sha256:"+H("f")
        got=rt["release_scope"](api_release(assets=a),api_release("v1.0.10"),[],TAG,REPO)
        with self.assertRaises(ValueError):rt["verify_asset_rows"](got,rows,REPO,TAG)
    def test_newer_global_refusal(self):
        with self.assertRaises(ValueError):rt["release_scope"](api_release(),api_release("v1.0.12"),[],TAG,REPO)
    def test_newer_scoped_refusal(self):
        with self.assertRaises(ValueError):rt["release_scope"](api_release(),api_release("v1.0.10"),[api_release("v1.0.12")],TAG,REPO)
    def test_draft_refusal(self):
        r=api_release();r["draft"]=True
        with self.assertRaises(ValueError):rt["release_scope"](r,api_release("v1.0.10"),[],TAG,REPO)
    def test_exact_published_global(self):
        _,rows=verify(fixture());a=api_assets(rows);r=api_release(assets=a)
        self.assertEqual(len(rt["release_scope"](r,r,[r],TAG,REPO)),4)
    def test_paginated_hidden_newer_and_duplicate(self):
        first=[dict(api_release("v1.0.10"),id=i+1) for i in range(30)]
        hidden=dict(api_release("v1.0.12"),id=31)
        seen=[]
        def page(i):
            seen.append(i);return first if i==1 else [hidden]
        inventory=rt["bounded_release_inventory"](page);self.assertEqual(seen,[1,2]);self.assertEqual(len(inventory),31)
        with self.assertRaises(ValueError):rt["release_scope"](api_release(),api_release("v1.0.10"),inventory,TAG,REPO)
        with self.assertRaises(ValueError):rt["bounded_release_inventory"](lambda i:first if i==1 else [first[0]])
    def test_canonical_declaration_spellings(self):
        f=rt["source_test_declarations"]
        self.assertEqual(f("@Test fn SameLine(){}\n@Test\nfn NextLine(){}\n  @Test\tfn Tabs(){}\n@Test\r\n  fn CRLF(){}"),["SameLine","NextLine","Tabs","CRLF"])
        self.assertEqual(f("@test fn Legacy(){}\n@TestAlias fn Alias(){}\n@Test() fn Malformed(){}\n// @Test fn Comment(){}\n@Testfn Fused(){}"),[])
    def test_metadata_token_only_stdin_no_redirect(self):
        # Pure capture of the actual driver fetch function; no network, token
        # is synthetic and never enters command argv or public CDN request.
        driver=pathlib.Path(__file__).with_name("qualify-scoped.py")
        if not driver.exists():driver=pathlib.Path(__file__).with_name("qualify-latest.py")
        node=next(x for x in ast.parse(driver.read_text()).body if isinstance(x,ast.FunctionDef) and x.name=="fetch")
        calls=[]
        class Result:
            def run(self,argv,**kwargs):
                calls.append((argv,kwargs));pathlib.Path(argv[argv.index("-o")+1]).write_bytes(b"x")
        scope={"need":rt["require"],"subprocess":Result(),"API_TOKEN":"synthetic-read-token"}
        exec(compile(ast.Module(body=[node],type_ignores=[]),str(driver),"exec"),scope)
        with tempfile.TemporaryDirectory(prefix="scoped-api-synth-") as root:
            path=pathlib.Path(root)/"r"
            scope["fetch"]("https://api.github.com/repos/neko233-com/wang-mig/releases/latest",path,1024)
            argv,kw=calls[-1];self.assertIn("@-",argv);self.assertIn("--max-redirs",argv);self.assertNotIn("--location",argv);self.assertNotIn("synthetic-read-token"," ".join(argv));self.assertEqual(kw["input"],b"Authorization: Bearer synthetic-read-token\n")
            scope["fetch"]("https://github.com/neko233-com/wang-mig/releases/download/v1.0.11/target",path,1024)
            argv,kw=calls[-1];self.assertIn("--location",argv);self.assertNotIn("--header",argv);self.assertIsNone(kw["input"])
            scope["API_TOKEN"]=""
            with self.assertRaises(ValueError):scope["fetch"]("https://api.github.com/repos/neko233-com/wang-mig/releases/latest",path,1024)
    def test_linux_host_null_scope_and_archive(self):
        r=fixture(LINUX,True);r["host_sha256"]=None;self.assertIsNone(verify(r)[0]["host_sha256"])
        mac=fixture();mac["host_sha256"]=None;self.rejects(mac)
        with tempfile.TemporaryDirectory(prefix="scoped-static-linux-synth-") as root:
            root=pathlib.Path(root).resolve();arc=root/"static.tar.gz";payload=b"synthetic-static-wang"
            def build(with_host):
                with tarfile.open(arc,"w:gz",format=tarfile.USTAR_FORMAT) as t:
                    m=tarfile.TarInfo("wang");m.mode=0o755;m.size=len(payload);t.addfile(m,io.BytesIO(payload))
                    if with_host:
                        m=tarfile.TarInfo("libwang_host.so");m.size=1;t.addfile(m,io.BytesIO(b"x"))
                r["compiler_sha256"]=hashlib.sha256(payload).hexdigest()
                r["package"]["bytes"]=arc.stat().st_size;r["package"]["sha256"]=hashlib.sha256(arc.read_bytes()).hexdigest()
            build(False);got=rt["unpack_verified_unix"](arc,r,root/"good")
            self.assertEqual(got["compiler"].read_bytes(),payload);self.assertIsNone(got["host"])
            build(True)
            with self.assertRaises(ValueError):rt["unpack_verified_unix"](arc,r,root/"extra")
            self.assertFalse((root/"extra").exists())
    def test_unix_payload_controls(self):
        with tempfile.TemporaryDirectory(prefix="scoped-payload-synth-") as root:
            root=pathlib.Path(root).resolve()
            compiler=b"synthetic-not-executable-compiler";host=b"synthetic-not-executable-dylib"
            def build(name,entries,wrong=False):
                archive=root/(name+".tar.gz")
                with tarfile.open(archive,"w:gz",format=tarfile.USTAR_FORMAT) as t:
                    for leaf,data,kind in entries:
                        m=tarfile.TarInfo(leaf);m.mode=0o755;m.type=kind
                        if kind==tarfile.SYMTYPE:m.linkname="wang"
                        else:m.size=len(data)
                        t.addfile(m,io.BytesIO(data) if kind!=tarfile.SYMTYPE else None)
                r=fixture();r["compiler_sha256"]=hashlib.sha256(compiler).hexdigest();r["host_sha256"]=hashlib.sha256(host).hexdigest()
                r["package"]["bytes"]=archive.stat().st_size;r["package"]["sha256"]=hashlib.sha256(archive.read_bytes()).hexdigest()
                if wrong:r["host_sha256"]=H("f")
                return archive,r
            entries=[("wang",compiler,tarfile.REGTYPE),("libwang_host.dylib",host,tarfile.REGTYPE)]
            arc,r=build("good",entries)
            out=root/"good"
            got=rt["unpack_verified_unix"](arc,r,out)
            self.assertEqual(got["compiler"].read_bytes(),compiler);self.assertEqual(got["host"].read_bytes(),host)
            for name,variant,wrong in [("extra",entries+[("third",b"x",tarfile.REGTYPE)],False),("duplicate",entries+[entries[0]],False),("link",[entries[0],("libwang_host.dylib",b"",tarfile.SYMTYPE)],False),("member-hash",entries,True)]:
                arc,r=build(name,variant,wrong)
                dest=root/name
                with self.assertRaises(ValueError):rt["unpack_verified_unix"](arc,r,dest)
                self.assertFalse(dest.exists())
            arc,r=build("wrong-package",entries);r["package"]["sha256"]=H("f")
            with self.assertRaises(ValueError):rt["unpack_verified_unix"](arc,r,root/"wrong-package")
            self.assertFalse((root/"wrong-package").exists())
            self.assertFalse(list(root.glob(".wang-scoped-*")))
if __name__=="__main__":unittest.main()
