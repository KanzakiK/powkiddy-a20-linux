# Powkiddy A20 Linux

Work in progress: a reproducible Linux integration repository for the Powkiddy A20
(Amlogic S905D3/SM1, 2 GB RAM).

The repository is being built component by component from verified upstream
snapshots and A20 changes. It is not yet a finished installation release.

Do not flash generated images or write the eMMC from this repository until the
release documentation and recovery gates are complete. The original Android
installation and vendor boot chain are device-specific and are not distributed
here.

Repository working notes are in [docs/repository](docs/repository/).

Modified upstream components are stored in dedicated private A20 repositories
(for example `KanzakiK/a20-linux-kernel`, `KanzakiK/a20-u-boot`, `KanzakiK/a20-lordos`)
and referenced by pinned submodule commits. Each A20 repository keeps an
`upstream` snapshot branch and an `a20` integration branch; no patch queue is
required to build the image.
