#!/usr/bin/env bash
# Builds Linpack, the supercomputer benchmark, ON THE HEAD and puts it in the shared folder.
# `./cluster linpack` sends it there when it is needed, with SHARED set.
set -euo pipefail
: "${SHARED:?run this with ./cluster linpack}"
SUM=32c5c17d22330e6f2337b681aded51637fb6008d3f0eb7c277b163fadd612830
# The one-thread OpenBLAS: with the usual kind every core starts four more threads and they fight.
[[ $(dpkg-query -W -f '${Status}' libopenblas-serial-dev 2> /dev/null) == *"ok installed"* ]] ||
    sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -q libopenblas-serial-dev < /dev/null
mkdir -p ~/src "$SHARED/linpack"; cd ~/src
[ -e hpl-2.3.tar.gz ] || curl -fsSL -O https://www.netlib.org/benchmark/hpl/hpl-2.3.tar.gz
echo "$SUM  hpl-2.3.tar.gz" | sha256sum -c
rm -rf hpl-2.3; tar xzf hpl-2.3.tar.gz; cd hpl-2.3
CFLAGS="-O3 -mcpu=native" LIBS="-lopenblas" ./configure > configure.log 2>&1
make -j3 > make.log 2>&1
cp testing/xhpl "$SHARED/linpack/"
echo "Ready: $SHARED/linpack/xhpl"
