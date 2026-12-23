#!/bin/sh
set -eu
cd "$(dirname "$0")"
mkdir -p deps
for pair in vk:virtual-keyboard-unstable-v1 focus:wlr-foreign-toplevel-management-unstable-v1; do
    file="deps/${pair%%:*}.xml"
    if [ ! -f "$file" ]; then
        curl -fsSL "https://raw.githubusercontent.com/swaywm/wlroots/master/protocol/${pair#*:}.xml" -o "$file.part"
        mv "$file.part" "$file"
    fi
done
scanner=deps/usr/bin/wayland-scanner
if [ ! -x "$scanner" ]; then scanner=wayland-scanner; fi
echo '7ad7870003ecd592cae47dc19d277a609b7f18fd7b7be012623cf3225a7294f5  deps/vk.xml' | sha256sum -c -
"$scanner" client-header deps/vk.xml deps/vk.h
"$scanner" private-code deps/vk.xml deps/vk.c
echo 'ea1008781ec4af7a5ceb131914081405c71336fdd7e600103bcc940c15fc741f  deps/focus.xml' | sha256sum -c -
"$scanner" client-header deps/focus.xml deps/focus.h
"$scanner" private-code deps/focus.xml deps/focus.c
cc -std=c11 -O2 -Wall -Wextra -Werror -fPIC -shared -Ideps/usr/include -Ideps \
   input.c deps/vk.c deps/focus.c -l:libwayland-client.so.0 -l:libxkbcommon.so.0 -Wl,-z,defs \
   -o deps/input.new.so
mv deps/input.new.so deps/input.so
