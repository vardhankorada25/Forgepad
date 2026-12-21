"""Explicit workspace-only WASI setup. No package scripts or host installers."""
import hashlib
import io
from pathlib import Path
import tarfile
import urllib.request
from forgepad.wasi import ARCHIVES, SCRIPTS, TSC_HASH

FILES = {
    'rt.whl': ('https://files.pythonhosted.org/packages/8c/77/4ab35eab43a4c333c19b41c6150335444b95cb45069959e3ea73b3b6ad7b/wasmtime-51.0.0-py3-none-win_amd64.whl', None, ARCHIVES['rt.whl']),
    'py.zip': ('https://github.com/brettcannon/cpython-wasi-build/releases/download/v3.15.3/python-3.15.3-wasi_sdk-33.zip', None, ARCHIVES['py.zip']),
    'qjs.wasm': ('https://github.com/quickjs-ng/quickjs/releases/download/v0.18.0/qjs-wasi.wasm', None, SCRIPTS['js'][1]),
    'lua.wasm': ('https://registry.npmjs.org/@antonz/lua-wasi/-/lua-wasi-5.4.6.tgz','package/dist/lua.wasm', SCRIPTS['lua'][1]),
    'ts.js': ('https://registry.npmjs.org/typescript/-/typescript-5.8.3.tgz','package/lib/typescript.js', TSC_HASH),
    'ruby.wasm': ('https://github.com/ruby/ruby.wasm/releases/download/2.10.1/ruby-3.3-wasm32-unknown-wasip1-minimal.tar.gz','ruby-3.3-wasm32-unknown-wasip1-minimal/usr/local/bin/ruby', SCRIPTS['rb'][1]),
}


def setup(root):
    root.mkdir(exist_ok=True)
    for name, (url, member, expected) in FILES.items():
        path = root/name
        if path.exists():
            data = path.read_bytes()
        else:
            print("Downloading",name,flush=True)
            with urllib.request.urlopen(url,timeout=180) as response:
                data = response.read(40000001)
            if len(data)>40000000:
                raise ValueError("Download too large")
            if member:
                with tarfile.open(fileobj=io.BytesIO(data),mode="r|gz") as tar:
                    for item in tar:
                        if item.name==member and item.isfile() and item.size<=25000000:
                            data = tar.extractfile(item).read()
                            break
                    else:
                        raise ValueError("Missing archive member "+member)
        if hashlib.sha256(data).hexdigest()!=expected:
            raise ValueError("Unexpected SHA-256 for "+name)
        if not path.exists():
            with path.open("xb") as f:
                f.write(data)
        print("Verified",name)


if __name__=="__main__":
    setup(Path(__file__).resolve().parent/"runtime-wasi")
