# Ground Control release integration

Ground Control installs signed StarPilot releases wirelessly from working AGNOS or from a recovery-enabled boot image. Installation erases userdata and may erase recordings. Keep independent USB recovery available. A device with no bootable environment still needs USB.

See the [on-device menu and recovery choices](wireless-options.md) for the signed and GitHub flows.

## Build order

1. Pin a reviewed Flash revision in the AGNOS build. The builder uses `ground_control.recovery.native` to prepare an ARM64 recovery ramdisk for the compiled kernel, then signs the boot image and verifies it against the AGNOS boot public key. Configure the same HTTPS release directory and Ed25519 public key for recovery and the installer. Keep the private release key outside both.
2. Build the Wi-Fi archive from the verified AGNOS system root with `ground_control/integration/build_wifi_stack.py`. Build the ARM64 installer with `python3 -m ground_control.build_installer <output> --public-key <public.pem> --release-base <url> --wifi-stack <archive>` in the recovery Docker image. Include it as an executable at `openpilot/starpilot/ground-control-installer` in the StarPilot release tree.
3. Set the StarPilot AGNOS manifests to the matching signed boot and system artifacts for both hardware families. Use the existing updater for normal OTA delivery. Changing the version string alone does not install recovery. A subsequent OTA that replaces boot with a non-recovery image removes this capability.
4. Use a fresh shallow clone of the official channel with the trial and Settings integrations. Run the publisher with a new output directory.

```sh
python3 -m ground_control.publish "$CHECKOUT" "$OUTPUT" --channel testing \
  --native-recovery --artifact-base "$BASE" --public-key "$PUBLIC_KEY" --signing-key "$RELEASE_KEY"
python3 -m ground_control.deploy "$OUTPUT" --channel testing --base "$BASE" \
  --public-key "$PUBLIC_KEY" --qualification-template
```

The native publisher checks the manifest hashes, boot signature, slot tool, release endpoint, public key and resume capsule. It preserves the compressed boot bytes for content-addressed delivery. It rejects boot signing and ramdisk replacement options in this mode. The separate ramdisk packaging path is available for testing legacy images.

## Qualification

Use `python3 -m ground_control.bench_export --help` for isolated HTTPS staging. Test each channel and hardware family on dedicated devices before activation. Verify first boot, display, networking, recovery with unavailable system slots, slot selection and power interruptions. Retain the original signed candidate and the hardware reports. The template contains no passing results. Publication and activation are separate operations.

Run the Python tests with `python3 -m unittest discover -s ground_control -t .`. The ARM64 and QEMU jobs in the check workflow exercise the recovery runtime and simulated slots. These checks cannot establish physical bootloader acceptance or recovery on hardware.
