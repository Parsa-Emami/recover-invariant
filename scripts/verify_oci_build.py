"""Verify that two local OCI exports have the same manifest and image ID."""

import hashlib
import json
import re
import sys
from pathlib import Path

DIGEST = re.compile(r"sha256:([0-9a-f]{64})")
MANIFEST_TYPE = "application/vnd.oci.image.manifest.v1+json"


def verified_blob(layout, descriptor):
    match = DIGEST.fullmatch(descriptor["digest"])
    if not match:
        raise ValueError("invalid OCI descriptor digest")
    blob = layout / "blobs" / "sha256" / match[1]
    with blob.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if digest != match[1] or stream.tell() != descriptor["size"]:
            raise ValueError(f"OCI blob fails integrity check: {descriptor['digest']}")
    return blob


def inspect(layout, image_id):
    index = json.loads((layout / "index.json").read_bytes())
    (descriptor,) = index["manifests"]
    if descriptor["mediaType"] != MANIFEST_TYPE:
        raise ValueError("expected one OCI image manifest")
    manifest = json.loads(verified_blob(layout, descriptor).read_bytes())
    config = json.loads(verified_blob(layout, manifest["config"]).read_bytes())
    if manifest["config"]["digest"] != f"sha256:{image_id}":
        raise ValueError("OCI config digest differs from the local image ID")
    if (config["os"], config["architecture"]) != ("linux", "amd64"):
        raise ValueError("unexpected OCI image platform")
    if not manifest["layers"]:
        raise ValueError("OCI image contains no layers")
    for layer in manifest["layers"]:
        verified_blob(layout, layer)
    return {
        "manifest": descriptor["digest"],
        "image_id": image_id,
        "created": config["created"],
        "layers": [layer["digest"] for layer in manifest["layers"]],
    }


def verify(first, second):
    a, b = (inspect(build / "oci", (build / "image-id").read_text().strip())
            for build in (first, second))
    print(f"Build A: {json.dumps(a, sort_keys=True)}")
    print(f"Build B: {json.dumps(b, sort_keys=True)}")
    if a != b:
        raise ValueError("cold builds produced different OCI content")
    print(f"Reproduced OCI manifest {a['manifest']}")


if __name__ == "__main__":
    verify(Path(sys.argv[1]), Path(sys.argv[2]))
