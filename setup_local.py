"""Fetch only the pinned source files and Solidity libraries used by DeployLocal."""
from pathlib import Path
import io
import json
import tarfile
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
REV = "834b12def092c0008672f57defca35391e0a1e04"
LIBS = {
    "lib/forge-std": ("foundry-rs/forge-std", "src/", "8e40513d678f392f398620b3ef2b418648b33e89"),
    "lib/openzeppelin-contracts": ("OpenZeppelin/openzeppelin-contracts", "contracts/", "e4f70216d759d8e6a64144a9e1f7bbeed78e7079"),
}

def get(url):
    request = Request(url, headers={"User-Agent": "sic-agentscope-example"})
    with urlopen(request, timeout=120) as stream:
        return stream.read()

def save(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_bytes() != content:
        raise FileExistsError(f"Will not overwrite {path.name}")
    if not path.exists():
        path.write_bytes(content)

def fetch_sources():
    for file in ("foundry.toml", "foundry.lock", "src/MockUSDC.sol", "src/SICEscrow.sol",
                 "src/SicSupportedChain.sol", "script/DeployLocal.s.sol"):
        save(ROOT/file, get(f"https://raw.githubusercontent.com/siccfo/sic-escrow/{REV}/{file}"))
    lock = json.loads((ROOT/"foundry.lock").read_bytes())
    for path, (repo, folder, revision) in LIBS.items():
        if lock[path]["tag"]["rev"] != revision:
            raise ValueError("Upstream dependency changed")
        target = (ROOT/path).resolve()
        archive = get(f"https://codeload.github.com/{repo}/tar.gz/{revision}")
        with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as bundle:
            for item in bundle:
                relative = "/".join(item.name.split("/")[1:])
                if not (item.isfile() and relative.startswith(folder) and relative.endswith(".sol")):
                    continue
                dest = (target/relative).resolve()
                if target not in dest.parents:
                    raise ValueError("Unexpected archive path")
                save(dest, bundle.extractfile(item).read())

if __name__ == "__main__":
    fetch_sources()
    print("Local Solidity sources ready at SIC revision", REV)
