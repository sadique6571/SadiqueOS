#!/bin/bash
# Embed packages for the development image only. No host devices or mounted filesystems.
set -eu
img=images/system.img
for app in Browser Video; do
  file="apps/$app.hap"
  test -s "$file"
  unzip -tq "$file"
  dest="/system/etc/Sadique$app.hap"
  debugfs -w -R "write $file $dest" "$img"
  debugfs -R "cat $dest" "$img" | cmp - "$file"
done
