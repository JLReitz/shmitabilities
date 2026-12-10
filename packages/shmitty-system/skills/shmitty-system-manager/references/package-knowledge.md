# Maintain package knowledge

1. Use the `shmitty-knowledge` skill to maintain packages, managers, and source builds in the tools catalog. Tag an installed package `installed`, a package manager `manager`, a toolchain `toolchain`, and a virtual environment manager `virtual-system`.
2. Tag a package installed after provisioning with its managing tool. Tag a package supplied by the host image `system`. Tag an installed package built locally from source `local-build`.
3. Record the installation method and the source repository path for a local build. Link nonempty sanctioned commands for existence, maintenance, installation, uninstallation, and version inspection. Derive the current version from the attested command when needed.
4. After attested removal, retain the package, sources, and lifecycle commands. Remove `installed` and obsolete installation-state tags. Mark only attested absent paths and settings `Not present` in `Host state`.
