"""Seed/verify command (FR-17, AC-1): loads the versioned dataset files
and prints the counts the tests assert. The MVP 'seed' is the repo data
itself — catalogue, brands, interactions — so a clean checkout is a
seeded system."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from rxdecode.data import Dataset  # noqa: E402


def main() -> None:
    ds = Dataset()
    counts = ds.counts()
    print("RxDecode seed (versioned data files):")
    for key, value in counts.items():
        print(f"  {key}: {value}")
    resolved = sum(1 for g in ds.generics.values() if g.get("rxcui"))
    print(f"  rxcui_resolved: {resolved}")
    assert counts["generics"] == 30 and counts["brands"] >= 60
    assert counts["interactions"] >= 10000
    print("seed OK")


if __name__ == "__main__":
    main()
