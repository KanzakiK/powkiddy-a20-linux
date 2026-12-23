# APT repositories

The four `.sources` files mirror the current board instead of synthesizing one
combined list. Keeping the package-managed file names avoids duplicate
`Signed-By` values when `armbian-config` and `lordos` configure their own
repositories:

- `debian.sources`: Debian Trixie main/contrib/non-free/non-free-firmware, updates, security and backports
- `armbian.sources`: Armbian Trixie main/utils/desktop
- `armbian-config.sources`: Armbian config generator
- `lordos.sources`: LordOS signed package repository

The binary keyrings are public archive keys copied from the verified board:

- `armbian-archive-keyring.gpg` SHA-256
  `9d0ab1676008004f1ee0bfc0f99a6043544d8bb6df3d949f9bd30066246f9095`
- `armbian.gpg` is the same public Armbian repository key under the filename
  expected by `armbian-config`; its SHA-256 is identical.
- `lordos-archive-keyring.gpg` SHA-256
  `8e8dd45ecc10f75f3b96b870612281bc18b0ea89af7a1914d88ad069b0957d38`

They contain public repository signing keys only.
