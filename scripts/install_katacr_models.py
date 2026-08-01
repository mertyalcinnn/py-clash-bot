"""Verify and install user-supplied KataCR ONNX models without networking."""

import argparse
import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path

from pyclashbot.utils.platform import get_app_data_dir

MANIFEST_PATH = Path(__file__).parents[1] / "docs" / "katacr-model-manifest.json"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as model_file:
        for chunk in iter(lambda: model_file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load_expected_models() -> tuple[dict[str, object], ...]:
    with MANIFEST_PATH.open(encoding="utf-8") as manifest_file:
        manifest = json.load(manifest_file)
    models = manifest.get("models")
    if not isinstance(models, list) or len(models) != 2:
        raise ValueError("KataCR manifest must describe exactly two models")
    return tuple(models)


def install_models(sources: tuple[Path, Path], target_dir: Path) -> tuple[Path, Path]:
    expected_models = _load_expected_models()
    target_dir.mkdir(parents=True, exist_ok=True)
    installed: list[Path] = []
    for source, model in zip(sources, expected_models, strict=True):
        if not source.is_file():
            raise FileNotFoundError(f"Model does not exist: {source}")
        expected_hash = model.get("sha256")
        filename = model.get("installed_filename")
        if not isinstance(expected_hash, str) or not isinstance(filename, str):
            raise ValueError("KataCR manifest model entry is invalid")
        actual_hash = _sha256(source)
        if actual_hash != expected_hash:
            raise ValueError(f"SHA-256 mismatch for {source.name}: expected {expected_hash}, got {actual_hash}")

        destination = target_dir / filename
        file_descriptor, temporary_name = tempfile.mkstemp(prefix=f".{filename}.", dir=target_dir)
        os.close(file_descriptor)
        temporary_path = Path(temporary_name)
        try:
            shutil.copy2(source, temporary_path)
            if _sha256(temporary_path) != expected_hash:
                raise OSError(f"Copied model failed verification: {source.name}")
            temporary_path.replace(destination)
        finally:
            temporary_path.unlink(missing_ok=True)
        installed.append(destination)
    return installed[0], installed[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("detector1", type=Path)
    parser.add_argument("detector2", type=Path)
    parser.add_argument(
        "--target-dir",
        type=Path,
        default=Path(get_app_data_dir("py-clash-bot")) / "models" / "katacr",
    )
    args = parser.parse_args()

    installed = install_models((args.detector1, args.detector2), args.target_dir.expanduser())
    for path in installed:
        print(f"Installed verified model: {path}")


if __name__ == "__main__":
    main()
