# Customer deployment and handover

This guide describes a fresh, dedicated customer environment. It does not assume an existing hypervisor, network, domain, credentials, storage or other applications. The current stack is a pilot; team production rollout requires additional validation and isolation.

## VM baseline

The following are planning recommendations, not benchmarked minimum requirements.

| Resource | Pilot | Recommended starting point |
| --- | --- | --- |
| OS | Ubuntu Server 24.04 LTS (x86-64) | Ubuntu Server 24.04 LTS (x86-64) |
| vCPU | 4 | 8 |
| RAM | 8 GB | 16 GB |
| SSD | 80 GB | 250 GB |
| Network | 1 Gbps | 1 Gbps |
| IP | Static or DHCP reservation | Static or DHCP reservation |
| Management | SSH, no host GUI | SSH, no host GUI |

Allow at least 15 GB of free disk space for images and build cache as specified in the README, plus capacity for engineering files, working copies, databases and retention. Measure CAD performance and storage growth before expanding use. The browser CAD desktop is inside its container; the host needs no desktop GUI.

Record the customer-approved hypervisor, VM hostname, IP/subnet, DNS, access method (LAN/VPN), authorized administrators, user count and concurrency, storage capacity, backup destination and maintenance window in a private customer record. Do not commit customer secrets or infrastructure details to this public repository.

## Deployment checklist

- [ ] Provision a dedicated VM, apply OS updates, configure time synchronization, networking and restricted SSH access.
- [ ] Install Docker Engine, Compose v2 with BuildKit support, and verify `docker version`, `docker compose version` and `docker buildx version`.
- [ ] Install Dockhand separately using its [official documentation](https://dockhand.pro/manual/); restrict access and configure administrator authentication before use. Docker socket access is privileged.
- [ ] Import StandardArray as a Git stack using the [Dockhand guide](DOCKHAND.md); use stack name `standardarray`, repository root and `compose.yaml`.
- [ ] Keep auto-sync disabled for the customer pilot. Select an approved revision and enable builds and caching.
- [ ] Set the approved bind address, ports and CAD credentials using private configuration. Generate the bcrypt password hash and preserve its dollar signs.
- [ ] Deploy and inspect container status, health checks and logs; the init container should exit successfully.
- [ ] Create the first DesignHub administrator with `designhub setup-admin` in the DesignHub container console. Create named accounts and assign least-privilege roles.
- [ ] Configure trusted HTTPS certificates for the actual hostname and verify all three browser endpoints use that hostname.
- [ ] Verify permitted network access and ensure databases and management interfaces are not publicly exposed.
- [ ] Perform acceptance tests on disposable test data; do not seed customer production data.
- [ ] Configure external backups and perform a recovery rehearsal.
- [ ] Complete customer handover and obtain acceptance.

## Access and security

For an initial remote pilot, keep loopback binding and use SSH tunnels as described in the README. For trusted customer LAN access, bind to the designated LAN address and use a trusted certificate for the chosen hostname. Prefer VPN access for remote users; do not expose Dockhand or the shared CAD desktop to the public internet. Apply restrictions at the network/host firewall layer with Docker-published ports in mind; test allowed and denied access from a separate workstation.

| Interface | Port (default) | Access |
| --- | --- | --- |
| DesignHub HTTPS | 443 | Authorized customer users |
| HTTP redirect | 8080 (80 in Dockhand guide) | Optional, restricted to intended network |
| FreeCAD HTTPS | 8443 | Authorized pilot CAD operator |
| PLM HTTPS | 8444 | Authorized pilot CAD operator |
| SolidCraft HTTPS | 8445 | Optional pilot only |
| Dockhand / SSH | Site-specific | Administrators only |
| PostgreSQL / PDF / CAD / PLM backend ports | Internal | No direct host publication |

DesignHub has its own authentication and permission checks. FreeCAD and PLM currently share a CAD basic-auth login and FreeCAD has a single desktop session and workspace. These are not isolated per-user CAD environments. DesignHub's revision permissions do not make the shared desktop private. Restrict it to one authorized pilot engineer at a time. Private per-user sessions and DesignHub-backed authorization are team rollout requirements. The generated TLS certificate is self-signed by default; arrange trusted certificates before regular customer use. Never store plaintext passwords, hashes, private keys or tokens in Git. Review component and dependency license obligations for the intended commercial deployment.

## Release and change management

Use a validated StandardArray release/tag or a dedicated customer-approved stable branch, where supported by the deployment tooling. Keep automatic sync disabled initially; the development guide's auto-sync option is useful for test environments, but following main can deploy unreviewed commits. Do not assume a stable branch already exists.

Before applying an update: record the current revision and image pins, review changes, back up and verify restore capability, deploy the candidate in a separate test environment, run the acceptance checks, and obtain customer approval for a maintenance window. Preserve the stack name and volumes. After updating, verify the service and revision workflows again. If rollback is needed, redeploy the last approved version only if data/schema compatibility is confirmed; otherwise recover a consistent pre-upgrade backup under the recovery procedure. Never delete volumes as a routine upgrade step.

## Backup and recovery

Protect the following named volumes (Compose project prefix may vary):

| Volumes | Contents |
| --- | --- |
| `pgdata`, `repo` | PostgreSQL and controlled DesignHub engineering data |
| `backups` | DesignHub backup output |
| `secrets` | Generated database credentials, TLS material and signing key |
| `cad_workspace` | FreeCAD working copies (not the controlled release store) |
| `plm_database`, `plm_projects` | Legacy PLM SQLite data and generated files |
| `caddy_data`, `caddy_config` | Proxy state and configuration |

Also protect private stack variables, the exact approved Git revision, Dockhand configuration/data, and any site-specific TLS material. Use database-consistent PostgreSQL backups and coordinate file and database snapshots with writes paused or use a verified application-consistent backup procedure. Do not simply copy a live database directory. Store encrypted, access-controlled copies outside the VM and test restoration in an isolated environment. A VM snapshot alone is not an external backup. As a starting proposal, schedule nightly backups and pre-upgrade backups; agree on retention, recovery point and recovery time objectives with the customer. The legacy wizard's in-memory product list is not persistent and cannot be recovered from volume backups.

## Acceptance and handover

- [ ] DesignHub login, role permissions, item/draft creation, review and release work.
- [ ] PLM generates FCStd, STEP and STL files using a representative test part; the native file reopens and recomputes in FreeCAD.
- [ ] An authorized engineer can load an editable native attachment into browser FreeCAD, edit, save, and return it to the draft; stale or released draft writes are rejected.
- [ ] Derived exports are regenerated as needed, attached, and retrievable byte-for-byte after release; the original released revision remains intact after a subsequent revision.
- [ ] PDF rendering, HTTPS trust, firewall restrictions and restart persistence are verified.
- [ ] Unauthorized users cannot modify or retrieve controlled data beyond their permissions.
- [ ] Backup recovery is demonstrated, including a restored database, engineering attachments, credentials and working files.
- [ ] Pilot limitations, agreed support scope, license review and any outstanding defects are recorded.

Hand over the approved release/commit, VM inventory, endpoint list, role and account ownership, operating and update procedures, backup schedule and tested recovery procedure, acceptance results, known limitations and support contacts through a private customer channel. Transfer credentials securely, separately from documentation.

References: [Integration specification](SPEC.md), [Dockhand guide](DOCKHAND.md), [Docker Engine on Ubuntu](https://docs.docker.com/engine/install/ubuntu/).

These are proposed deployment and operational controls, not evidence that a customer VM has been provisioned, secured, tested or accepted.
