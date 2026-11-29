# REDIL3 — `redil.local` + expanded machine fleet (login-event testing)

**REDIL3 is the full [REDIL](../REDIL/README.md) lab** (same domain `redil.local`,
same ~213 identities, the same 5 escalation paths to Domain Admins, gMSA, scoped
ADCS ESC4, AdminSDHolder terminals, nested OU tree and weak-password test set)
**plus a larger, tiered machine estate** so the lab can be used to generate and
test **login events** (interactive / network / Kerberos, Windows and Linux)
across the Tier 0 / Tier 1 / Tier 2 boundary.

See `../REDIL/README.md` for the full attack-path and identity description; this
file only documents what REDIL3 adds on top.

## Machines

| Host | Key | Role | Tier | Box | vCPU / RAM | IP |
|------|-----|------|------|-----|-----------|-----|
| `REDIL3DC01` | `dc01` | DC `redil.local` (+ Enterprise CA) | 0 | `mayfly/windows_server2019` | 4 / 6144 | `.10` |
| `REDIL3SRV01` | `srv01` | Member server (Server Admins = local admin, IT Support can RDP) | 1 | `mayfly/windows_server2019` | 2 / 2048 | `.21` |
| `REDIL3SRV02` | `srv02` | **Tier 0 member server (NOT a DC)**, only Tier 0 Admins log on | 0 | `mayfly/windows_server2019` | 2 / 2048 | `.22` |
| `REDIL3WS01` | `ws01` | Workstation, All Staff may log on | 2 | `mayfly/windows10` | 2 / 4096 | `.23` |
| `REDIL3WS02` | `ws02` | Workstation | 2 | `mayfly/windows10` | 2 / 4096 | `.24` |
| `REDIL3LX01` | `lx01` | Linux work machine, domain-enrolled (LDAP/SSSD) | 2 | `bento/ubuntu-24.04` | 2 / 2048 | `.25` |

A second DC is intentionally left out (it is useful but optional); it can be
added later as another `type: dc` host in `OU=Domain Controllers`.

### Why these machines

A single DC only shows authentication at the DC. A tiered fleet makes the lab
emit the full logon surface a login-event / SIEM exercise needs:

- **Tier 2 → Tier 1/0 logons.** Ordinary users (`All Staff`) log on to the
  workstations and to `lx01`; IT staff reach `srv01`; only Tier 0 admins reach
  `srv02`. This produces clean, attributable 4624/4625 (and Linux PAM/SSSD)
  events with a real tier boundary.
- **A Tier 0 asset that is not the DC.** `srv02`'s computer object lives in
  `OU=Tier0,OU=Admin,OU=REDIL`, so it is "tagged" Tier 0 without being a domain
  controller — the exact shape asked for.
- **`AdminTo` / `CanRDP` / `HasSession` edges** appear once people log on, the
  same way REDIL2's single member server did, but now across several hosts.
- **Cross-platform identity.** `lx01` authenticates the same directory users
  over LDAP, so logon telemetry is not Windows-only.

## Accounts

REDIL3 keeps REDIL's complete identity set, which already satisfies the
requested account shapes:

- **~50+ ordinary users** — REDIL has ~213 users across every department OU.
- **2 privileged users** — `carlos.f` (founder/CEO, Domain Admin) and
  `admin.t0` (Tier 0 / Domain Admin).
- **Service account with an SPN** — `svc_erp` (`HTTP/erp.redil.local`), plus
  `svc_sql` (`MSSQLSvc/...`) and `svc_web` (`HTTP/pedidos.redil.local`).
- **Kerberos pre-auth disabled (AS-REP roastable)** — set by
  `scripts/attributes.ps1` on `lucia.g`, `marta.b`, `noelia.s`, `emilio.c` and
  `marcos.v`.
- **Tier 0 computer that is not a DC** — `srv02` (see above).

## What is generated vs. hand-written

Everything in `data/config.json` comes from `scripts/generate_config.py`, a
self-contained copy of the REDIL generator whose tail adds the five extra hosts,
renames the DC to `REDIL3DC01` (and the gMSA host with it) and creates the
`OU=Workstations` OU. Re-generate with:

```bash
cd ad/REDIL3/scripts && python3 generate_config.py
```

The inventories add `srv02`, `ws01`, `ws02` (Windows, `[server]` / `[workstation]`)
and `lx01` (`[linux_domain]`); the providers add the matching boxes. REDIL3 has
its own `playbooks.yml` entry (the REDIL playbook set plus `ad-enroll_linux.yml`
for `lx01`).

## Deploy

> **Requirement for the Linux host.** `lx01` is reached over SSH with the vagrant
> password, so the machine that runs Ansible needs `sshpass` (the same GOAD
> requirement as the ELK extension). On the local provisioner install it first,
> otherwise `build.yml` fails on `lx01` with *"you must install the sshpass
> program"*:
>
> ```bash
> sudo apt install -y sshpass
> ```

```bash
./goad.sh -t install -l REDIL3 -p virtualbox   # or -p vmware
```

Then log on from the different hosts (console / RDP / SSH) to produce the login
events you want to test. If you later want on-box collection, the project's
`elk` or `wazuh` extension can be added (`-e elk`) to ship Security/login events
from every machine.

> REDIL, REDIL2 and REDIL3 share the same domain (`redil.local`) and DC IP, so
> run only one of them at a time. The VM names are distinct (`REDIL3*`) so they
> can all exist side by side in the hypervisor.
