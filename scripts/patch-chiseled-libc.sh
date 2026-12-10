#!/usr/bin/env bash
set -euo pipefail

runtime=$1
overlay=$2
package_version=2.39-0ubuntu8.13
temp_dir="$(mktemp -d)"
trap 'rm -rf "$temp_dir"' EXIT

# Install the Noble security update (USN-9730-1) in the existing Chisel slice.
# Keep the package installation tooling and the rest of libc6's files out of
# the final image. Drop this overlay when the pinned base includes the fix.
cd "$temp_dir"
apt-get update
apt-get download "libc6=$package_version"
deb=(libc6_*.deb)
test "${#deb[@]}" -eq 1
test "$(dpkg-deb -f "${deb[0]}" Version)" = "$package_version"
dpkg-deb -f "${deb[0]}" > "$temp_dir/control"
dpkg-deb -x "${deb[0]}" extracted

cd extracted
while IFS= read -r -d '' path; do
    if [[ -f "$runtime/$path" || -L "$runtime/$path" ]]; then
        cp -a --parents "$path" "$overlay"
    fi
done < <(find . \( -type f -o -type l \) -print0)

# Fail the build if the image layout changes or no longer needs this patch.
compgen -G "$overlay/usr/lib/*/libc.so.6" > /dev/null
compgen -G "$overlay/usr/lib/*/ld-linux*.so.*" > /dev/null
mkdir -p "$overlay/var/lib/dpkg"
awk -v control="$temp_dir/control" '
    BEGIN { RS = ""; ORS = "\n\n" }
    /(^|\n)Package: libc6(\n|$)/ {
        if ($0 !~ /(^|\n)Version: 2[.]39-0ubuntu8[.]12(\n|$)/) exit 1
        while ((getline stanza < control) > 0) print stanza
        close(control)
        replaced++
        next
    }
    { print }
    END { if (replaced != 1) exit 1 }
' "$runtime/var/lib/dpkg/status" > "$overlay/var/lib/dpkg/status"
