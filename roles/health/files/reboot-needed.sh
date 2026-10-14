#!/bin/sh
# Prints "yes <reason>" or "no". Raspberry Pi OS does not always write /var/run/reboot-required
# after a kernel update, so also compare the running kernel with the newest one installed.
if [ -e /var/run/reboot-required ]; then
    echo "yes reboot-required flag"; exit 0
fi
running=$(uname -r)
flavour=${running#*+rpt-}            # e.g. rpi-2712
newest=$(ls /lib/modules | grep -- "-${flavour}\$" | sort -V | tail -n 1)
if [ -n "$newest" ] && [ "$newest" != "$running" ]; then
    echo "yes kernel $newest installed, $running running"; exit 0
fi
echo "no"
