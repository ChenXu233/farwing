#!/bin/sh
set -eu

# Build both static Linux server binaries with cargo-zigbuild.
# Runs in the official Rust Debian image; zig is installed by pip.
apt-get update
apt-get install -y --no-install-recommends python3 python3-pip ca-certificates
python3 -m pip install --break-system-packages cargo-zigbuild

rustup target add x86_64-unknown-linux-musl aarch64-unknown-linux-musl

cd server
cargo zigbuild --release --locked --target x86_64-unknown-linux-musl --target-dir target-linux
cargo zigbuild --release --locked --target aarch64-unknown-linux-musl --target-dir target-linux
