#!/bin/bash
# Shared by the host-side build scripts. Keep paths independent of HOME and cwd.
nas_temp=$(realpath -m "$(dirname "${BASH_SOURCE[0]}")/../temp")
mkdir -p "$nas_temp"
export TMPDIR="$nas_temp"
SDK=$(realpath -m "${SDK:-$nas_temp/tspi-1m-linux-sdk}")
export SDK

# Recreate the absolute paths after copying an APT cache into a fresh workspace.
nas_write_apt_config() {
    mkdir -p apt/empty
    cat >apt/isolated.conf <<EOF
Dir::Etc::parts "$PWD/apt/empty";
Dir::Etc::main "-";
Dir::Etc::SourceList "$PWD/apt/sources.list";
Dir::Etc::SourceParts "-";
Dir::State::lists "$PWD/apt/lists";
Dir::State::status "$PWD/apt/status";
Dir::Cache "$PWD/apt";
Dir::Cache::archives "$PWD/apt/archives";
APT::Architecture "arm64";
APT::Architectures { "arm64"; };
Acquire::Languages "none";
Acquire::Retries "3";
Acquire::https::Timeout "25";
EOF
}
