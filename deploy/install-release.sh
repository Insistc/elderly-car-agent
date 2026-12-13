#!/bin/sh
set -eu

release=${1:?release ID required}
target=${2:-all}
case "$release" in ''|*[!a-zA-Z0-9-]*) echo 'Invalid release ID' >&2; exit 2;; esac
case "$target" in all|frontend|backend) ;; *) echo 'Invalid service target' >&2; exit 2;; esac

root="$HOME/elderly-care-agent"
directory="$root/releases/$release"
archive="$root/incoming/$release.zip"
test -f "$archive"
test -s "$root/shared/compose.env"
test -s "$root/shared/backend.env"
test -s "$root/shared/auth/htpasswd"
if [ "$target" != all ] && [ ! -L "$root/current" ]; then
    echo 'First release must build both services' >&2
    exit 2
fi

mkdir -p "$root/releases"
exec 9>"$root/release.lock"
flock -n 9 || { echo 'Another release is in progress' >&2; exit 1; }
mkdir "$directory"
python3 -m zipfile -t "$archive"
python3 -m zipfile -e "$archive" "$directory"
ln -s "$root/shared/compose.env" "$directory/.env"
ln -s "$root/shared/backend.env" "$directory/backend/.env"
ln -s "$root/shared/auth" "$directory/deploy/auth"

# Keep the same Compose project name and data volume across releases.
sudo sh "$directory/deploy/update.sh" "$target"
ln -s "releases/$release" "$root/.current-$release"
mv -Tf "$root/.current-$release" "$root/current"
echo "Active release: $release"
