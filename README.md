# StandardArray

StandardArray installs [DesignHub](https://github.com/Shwhat/DesignHub), [DesignHubPLM](https://github.com/Shwhat/DesginHubPLM) and [FreeCAD](https://github.com/FreeCAD/FreeCAD) together. Each application keeps its own source repository. See the [integration specification](docs/SPEC.md).

## System architecture

The dedicated Linux VM hosts Docker Engine and Dockhand (installed separately). StandardArray owns the Compose stack and version pins; each application retains its own source repository. DesignHub is the system of record for controlled engineering revisions. FreeCAD and the legacy PLM wizard supply CAD editing and generation, not independent release authority.

```mermaid
flowchart TB
    User["Engineer browser"]
    Admin["Deployment administrator"]
    Git["StandardArray Git repository"]
    subgraph VM["Dedicated Linux VM"]
        Dock["Dockhand"]
        subgraph Stack["Docker Compose: standardarray"]
            Init["One-time initialization"]
            Proxy["Caddy HTTPS reverse proxy"]
            DH["DesignHub - controlled revisions and permissions"]
            FC["FreeCAD - browser desktop and workspace"]
            PLM["DesignHubPLM - template generation and headless FreeCAD"]
            PDF["Gotenberg - PDF rendering"]
            DB[("PostgreSQL")]
            Files[("DesignHub attachments and backups")]
            Work[("CAD working copies")]
            Legacy[("PLM SQLite and generated files")]
            Secrets[("Generated secrets and TLS material")]
            Init --> Secrets
            Secrets --> Proxy
            Secrets --> DH
            Secrets --> DB
            Proxy -->|"443 / DesignHub API"| DH
            Proxy -->|"8443 / shared CAD login"| FC
            Proxy -->|"8444 / shared CAD login"| PLM
            DH <--> DB
            DH <--> Files
            DH -->|"Internal PDF network"| PDF
            FC <--> Work
            PLM <--> Legacy
        end
        Dock -.->|"Deploy and manage stack"| Stack
    end
    Admin --> Dock
    Git -.->|"Approved revision and build context"| Dock
    User -->|"HTTPS - same hostname"| Proxy
    Backup[("External encrypted backup storage")]
    Stack -.->|"Consistent backups - operator configured"| Backup
```

The browser mediates draft load/save through the Caddy DesignHub API route; there is no direct FreeCAD-to-DesignHub database connection. The CAD, PLM and PDF backends use isolated internal networks as defined in [compose.yaml](compose.yaml). SolidCraft is optional and not part of the default stack. External backups are an operational requirement, not a service provisioned by Compose.

## Engineering workflow

```mermaid
flowchart TD
    A["Create or open DesignHub draft"]
    B{"CAD starting point?"}
    C["Generate native FCStd and STEP/STL via PLM wizard"]
    D["Upload native file and derivatives to draft"]
    E["Load editable draft in browser FreeCAD"]
    F["Edit and save working copy"]
    G{"Draft still editable and unchanged?"}
    H["Save native file back to draft"]
    I["Resolve conflict or open new editable revision"]
    J["Regenerate and attach required derivatives"]
    K["DesignHub review and release"]
    L["Retrieve exact released revision files"]
    M["Create new draft for design change"]
    A --> B
    B -->|"Template generation"| C --> D
    B -->|"Existing native attachment"| E
    B -->|"New manual model"| F
    D --> E --> F --> G
    G -->|"Yes - authorized draft save"| H
    G -->|"No - reject save"| I --> A
    H --> J --> K --> L
    L --> M --> A
```

The new-manual-model path assumes the working file is associated with an editable draft before saving it back; otherwise use manual upload. PLM-to-DesignHub attachment transfer is manual in the baseline workflow (the smoke script automates test preparation). Fully automated production generation and private per-user CAD sessions are future work; see the [integration specification](docs/SPEC.md).

For a fresh customer VM, follow the [customer deployment and handover guide](docs/CUSTOMER-DEPLOYMENT.md) for sizing, security, approved updates, backup/recovery and acceptance tests.

## Deploy with Dockhand

Import this repository in Dockhand as a Git stack. Follow the [Dockhand install and auto-sync guide](docs/DOCKHAND.md).

## Start the pilot

Use an x86-64 Linux Docker host or Docker Desktop in Linux container mode with Docker Compose and BuildKit. Allow at least 15 GB of free disk space for the images and build cache. Download the versioned StandardArray bundle from GitHub on the Docker host:

```sh
curl -fL https://github.com/Shwhat/StandardArray/archive/refs/tags/v0.1.3.tar.gz -o standardarray-v0.1.3.tar.gz
tar -xzf standardarray-v0.1.3.tar.gz
cd StandardArray-0.1.3
```

The first build fetches the pinned PLM commit directly from GitHub. The Docker host needs internet access for installation. Steady-state use is local.

1. Copy `.env.example` to `.env`. Run `docker run --rm -it caddy:2-alpine caddy hash-password` and set `CAD_PASSWORD_HASH` to the output in single quotes. Use the password you entered to sign into FreeCAD, PLM and the optional SolidCraft pilot. The default CAD username is `engineer`.
2. Run `docker compose up -d --build --wait`. First build downloads and verifies the official FreeCAD 1.1.4 Linux AppImage. DesignHub uses its published 2.1.0 image pinned by digest.
3. Run `docker compose exec -it designhub designhub setup-admin` to create the first DesignHub administrator.
4. Open the services below. The pilot binds to loopback and uses the self-signed TLS certificate generated by DesignHub. Ports and bind address can be set in `.env`. To run beside an existing DesignHub instance, set `DESIGNHUB_PORT=9443` and leave the existing deployment running on its own Compose project. StandardArray creates separate data volumes for the pilot.

| Service | Default URL |
| --- | --- |
| DesignHub | https://localhost |
| FreeCAD workspace | https://localhost:8443 |
| PLM wizard | https://localhost:8444 |

For a pilot on a remote VM, keep the loopback binding and forward the HTTPS ports using SSH, or configure a trusted LAN interface and certificate before inviting users. The FreeCAD workspace has one desktop session and one shared working folder for the pilot. Use it for one engineer at a time. Team rollout requires per-user sessions and workspaces with DesignHub-backed authorization.

## Run the browser workflow on a VM

Use a fresh StandardArray Compose project for the demo data. On the VM, set `DESIGNHUB_PORT=9443` and keep `BIND_ADDRESS=127.0.0.1` in `.env`. After starting the stack, seed the example accounts and prepare a real CAD draft:

```sh
docker compose exec -it designhub designhub seed
DESIGNHUB_SMOKE_URL=https://localhost:9443 python3 scripts/smoke.py --prepare-draft
```

Enter the CAD password from setup and the demo password chosen during seeding. The script generates the saw-blade model and exports through PLM, attaches them to a new DesignHub draft, and prints the item number. It leaves the draft editable. Repeat it for a fresh test item.

From your workstation, forward the VM ports:

```sh
ssh -N -L 9443:127.0.0.1:9443 -L 8443:127.0.0.1:8443 -L 8444:127.0.0.1:8444 user@your-vm
```

Open https://localhost:9443 and sign in as `editor1` with the seed password. Open https://localhost:8443 with the CAD login. Use the printed item number in the steps below. If you change ports on the VM, forward the same port numbers on your workstation and update the script URL settings.

## Edit a DesignHub draft in browser FreeCAD

Open DesignHub and the FreeCAD workspace on the same hostname, using their separate HTTPS ports. For the meeting example, use an editable part or assembly draft with one native FCStd attachment.

1. Sign in to DesignHub. In the FreeCAD workspace, enter the item number and choose **Load draft in FreeCAD**. The workspace copies the attachment and opens it in FreeCAD.
2. Select **Switch to FreeCAD desktop**. If FreeCAD shows the first-run setup, select **Done** and switch to the model tab. Edit the model and save it in FreeCAD. If the template body is hidden, select it in the tree and press Space.
3. Return to the workspace tab and choose **Save to draft**. Refresh the item in DesignHub to see the updated native attachment. The application rejects the save if the draft changed or was released while the working copy was open.

Use the existing review and release workflow after updating any STEP or STL derivatives. PLM remains available to generate the initial native model and exports. The standalone workspace also supports manual transfers.
Files in the CAD workspace are working copies. DesignHub holds the controlled revisions. The PLM SQLite database and generated files persist in volumes. The legacy wizard keeps its product list in memory, so custom wizard records reset on restart.

## Upgrade an existing StandardArray pilot

Copy your existing `.env` into the extracted release directory. Keep the same Compose project name to reuse the volumes. Run `docker compose up -d --build --wait`. The proxy image includes the routing configuration and rebuilds when it changes. Include the SolidCraft override in each command if it is enabled.

## Try SolidCraft

Run `docker compose -f compose.yaml -f compose.solidcraft.yaml up -d --build` and open https://localhost:8445. This serves the official SolidCraft 0.52.0 WebAssembly release. Save the editable SolidCraft file and attach it to a DesignHub draft for this pilot. Keep its native file when using STEP to exchange geometry.

Use both Compose files for later commands while the optional service is enabled. To shut down the stack and preserve data, use `docker compose down` with the same file selection you started with.

## Verify the pilot

On a disposable Compose project, load the DesignHub demo records with `docker compose exec -it designhub designhub seed`. Run `python scripts/smoke.py` to generate CAD files through PLM, verify a byte-identical upload and download through the FreeCAD workspace, and release and retrieve the same files on a new DesignHub revision. The test uses the CAD pilot and demo passwords and creates test records. It can use alternate loopback ports via `PLM_SMOKE_URL`, `CAD_SMOKE_URL` and `DESIGNHUB_SMOKE_URL`.

For the interactive check, open the uploaded model in the streamed FreeCAD session and save a copy to the workspace. For SolidCraft, create a sample part, save the native file, and open the file again in a new browser tab.

## Release status

The pilot pulls DesignHub and its supporting images by digest, then builds the CAD and PLM images on the server from the versioned bundle and pinned upstream inputs. An independent local PLM checkout can be used for development by setting `PLM_SOURCE`. The scheduled CAD workflow reports upstream stable releases that differ from the pins. Repeat the generation, browser and attachment checks on the full candidate stack before publishing an update.
