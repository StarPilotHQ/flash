"""Build inputs for AGNOS mkbootimg and verify the signed native output."""

import argparse
import tempfile
from pathlib import Path

from ground_control.release import require
from . import boot_image, build, runtime

PAGE = 4096
KERNEL_ADDRESS = 0x80008000
RAMDISK_ADDRESS = 0x86000000


def recovery_kernel(kernel):
    require(0 < len(kernel) <= RAMDISK_ADDRESS - KERNEL_ADDRESS, "Invalid native kernel size")
    require(kernel.count(boot_image.SKIP_INITRAMFS) == 1, "Expected one skip_initramfs kernel parameter")
    return kernel.replace(boot_image.SKIP_INITRAMFS, boot_image.KEEP_INITRAMFS)


def prepare(kernel, output, key, base, epoch, abctl):
    patched = recovery_kernel(kernel.read_bytes())
    budget = boot_image.BOOT_PARTITION_BYTES - PAGE - boot_image.align(len(patched), PAGE) - boot_image.SIGNATURE_BYTES
    budget = min(boot_image.MAX_RAMDISK_BYTES, budget // PAGE * PAGE)
    require(budget > 0, "No boot partition space for recovery")
    with tempfile.TemporaryDirectory() as scratch:
        tree = Path(scratch) / "runtime"
        runtime.assemble(tree, key, base, epoch, abctl=abctl)
        build.build(Path("/usr/bin/busybox"), tree / "payload", output / "ramdisk.cpio.gz", budget, tree / "root")
    (output / "Image-dtb").write_bytes(patched)


def verify(image, kernel, key, base):
    boot_image.verify_boot_signature(image)
    with image.open("rb") as source:
        fields = boot_image.HEADER.unpack(source.read(boot_image.HEADER.size))
        require(fields[2] == KERNEL_ADDRESS and fields[4] == RAMDISK_ADDRESS, "Unexpected boot load address")
        require(0 < fields[3] <= boot_image.MAX_RAMDISK_BYTES, "Unexpected ramdisk size")
        source.seek(PAGE)
        require(source.read(fields[1]) == recovery_kernel(kernel.read_bytes()), "Unexpected native kernel")
    boot_image.verify_recovery_tools(image, key.read_bytes(), (base.rstrip("/") + "\n").encode())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kernel", required=True, type=Path)
    parser.add_argument("--public-key", required=True, type=Path)
    parser.add_argument("--release-base", required=True)
    actions = parser.add_subparsers(dest="action", required=True)
    prep = actions.add_parser("prepare")
    prep.add_argument("--abctl", required=True, type=Path)
    prep.add_argument("--build-epoch", required=True, type=int)
    prep.add_argument("output", type=Path)
    actions.add_parser("verify").add_argument("image", type=Path)
    args = parser.parse_args()
    if args.action == "prepare":
        prepare(args.kernel, args.output, args.public_key, args.release_base, args.build_epoch, args.abctl)
    else:
        verify(args.image, args.kernel, args.public_key, args.release_base)


if __name__ == "__main__":
    main()
