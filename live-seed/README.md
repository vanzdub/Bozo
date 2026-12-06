# Where the shared Bozo starts

`robot.bzv` is Bozo's memory from the owner's Mac (his first days, from 2026-12-02),
locked with the `BOZO_VAULT_KEY` secret (robot/vault.py). The first GitHub wake-up
(tools/wake.py) opens it, catches him up, and from then on saves him on the
`bozo-live` branch; this file is not used again. Without the key it is unreadable.
