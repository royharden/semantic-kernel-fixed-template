# Semantic Kernel fixed-template preflight

This local Python CLI renders one application-owned template through Microsoft
Semantic Kernel, then prints the rendered text and its UTF-8 byte length as JSON.
It accepts an object with exactly one key, "input", whose value must be a
nonblank string of at most 4096 UTF-8 bytes. The renderer HTML-escapes markup in
the argument and preserves template-like text as a literal. The CLI uses no
models, provider services, plugins, or user documents.

## Set up the pinned dependency

Use Linux or Ubuntu under WSL, with Bash, Git, Python 3.10 or newer, Python venv
and pip support, and libseccomp.so.2. In a separate directory, obtain a checkout of
[Microsoft Semantic Kernel](https://github.com/microsoft/semantic-kernel)
and check out commit 4bb64ee3abcab6d007e1ea04e8fe5c2eb7c41267. The
provisioner verifies the checkout and copies the committed Python package into a
local build directory. It uses PyPI for dependencies.

    /usr/bin/env -i PATH=/usr/bin:/bin /bin/bash provision.sh /path/to/semantic-kernel

## Run the CLI and checks offline

    .venv/bin/python -I -S isolated.py --probe
    printf '%s\n' '{"input":"hello"}' | .venv/bin/python -I -S isolated.py preflight.py
    .venv/bin/python -I -S isolated.py

The middle command prints {"rendered":"Review item: hello","utf8_bytes":18}.
Isolation probe messages go to stderr. Invalid input returns status 2 and leaves
stdout empty.

The launcher clears inherited provider and exporter settings, uses temporary
home and cache directories, and requires a Linux seccomp filter. The filter
denies child connection and listener binding operations before the application
or its dependencies import. Run the study through the launcher.

See [third-party notices](THIRD_PARTY_NOTICES.md) for upstream attribution.
