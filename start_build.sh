#!/bin/bash
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
cd /home/sailo/buildroot
rm -rf output/build/.linux-* dl/linux/.lock
echo "=== BUILD STARTED AT $(date) ===" >> /home/sailo/build_log.txt
make -j12 >> /home/sailo/build_log.txt 2>&1
res=$?
echo "=== BUILD FINISHED WITH CODE $res AT $(date) ===" >> /home/sailo/build_log.txt
