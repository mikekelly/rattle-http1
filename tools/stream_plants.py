"""Check the stream lemmas against false conclusions in a disposable copy.

Run after bazel build //rfc9112/theorems:rfc9112theorems.dev. Only the trial
needs a scratch directory. The regular verdict build checks the good proofs.
"""

from pathlib import Path
import os
import re
import shutil
import subprocess
import tempfile


DEV = Path("bazel-bin/rfc9112/theorems/rfc9112theorems.dev").resolve()
FILE = Path("rfc9112/theorems/lemmas/Stream.antt")

# The original declarations stay available to every proof. Each plant
# alters one conclusion of a separate copy of the named declaration.
PLANTS = [
    ("server-stream", "(x ++ y) (p ++ y)", "(x ++ y) p"),
    ("client-stream", "(x ++ y) (p ++ y)", "(x ++ y) y"),
    ("server-stream-dispatch", "n ≡ length x + st.consumed", "n ≡ length x + st.consumed + 1"),
    ("client-stream-deliver", "h.out ≡ drop a b", "h.out ≡ []"),
    ("server-stream-request", "take a b ≡ serialize_request q", "drop a b ≡ serialize_request q"),
    ("client-stream-response", "RespComplete (head_view m r)", "RespComplete r"),
    ("server-stream-reading", "parse_request_eof auth x ≡ ReqTruncated", "parse_request_eof auth x ≡ ReqIncomplete"),
    ("client-stream-reading", "step 0 []", "step 1 []"),
    ("stream-exchange", "≡ [ head_view q.method r ]", "≡ [ r ]"),
]


def plant(text):
    spans = {}
    for name, old, bad in PLANTS:
        start = text.index(f"pub {name} :")
        decl = text[start:].split("\n\n", 1)[0]
        signature, proof = decl.split(f"\n{name} ", 1)
        if signature.count(old) != 1:
            raise ValueError(f"{name} plant needs updating")
        changed = signature.replace(old, bad).replace(f"pub {name} :", f"pub plant-{name} :")
        text += f"\n\n{changed}\n"
        first = text.count("\n") + 1
        text += f"plant-{name} {proof}\n"
        spans[name] = range(first, text.count("\n") + 1)
    return text, spans


def main():
    runfiles = DEV.with_suffix(".dev.runfiles")
    text, spans = plant(FILE.read_text())
    with tempfile.TemporaryDirectory() as temp:
        scratch = Path(temp)
        for path in runfiles.iterdir():
            if path.name != "_main":
                (scratch / path.name).symlink_to(path)
        root = scratch / "_main"
        shutil.copytree(runfiles / "_main", root, symlinks=True)
        env = {**os.environ, "RATTLE_DEV_STATE": str(scratch / "state")}
        subprocess.run([DEV], cwd=root, env=env, check=True)
        target = root / FILE
        target.unlink()
        target.write_text(text)
        result = subprocess.run([DEV], cwd=root, env=env,
                                text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    lines = {int(n) for n in re.findall(r"Stream\.antt:(\d+):", result.stdout)}
    if result.returncode == 0 or any(lines.isdisjoint(span) for span in spans.values()):
        print(result.stdout)
        raise SystemExit("Expected a proof failure in each planted declaration")
    for name in spans:
        print(f"refused: {name}")


if __name__ == "__main__":
    main()
