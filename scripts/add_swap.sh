#!/usr/bin/env bash
# Prefer 16 GiB additional swap only if at least 10 GiB remains on /mnt.
set -eu
size_gb="${1:-16}"
free -m
if [ ! -f /mnt/studio.swap ]; then
  avail=$(df -BG --output=avail /mnt | tail -1 | tr -dc '0-9')
  if [ "$avail" -lt "$((size_gb + 10))" ]; then
    size_gb=12
  fi
  if [ "$avail" -lt "$((size_gb + 10))" ]; then
    size_gb=$((avail - 10))
  fi
  if [ "$size_gb" -lt 1 ]; then
    echo "::warning::Insufficient disk for additional swap; retain existing swap"
    exit 0
  fi
  echo "Additional swap GiB: $size_gb (disk available GiB: $avail)"
  sudo fallocate -l "${size_gb}G" /mnt/studio.swap
  sudo chmod 600 /mnt/studio.swap
  sudo mkswap /mnt/studio.swap >/dev/null
  sudo swapon /mnt/studio.swap
fi
free -m
