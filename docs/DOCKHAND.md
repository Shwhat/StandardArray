# Deploy StandardArray in Dockhand

## Create the Git stack

In Dockhand, select your server and create a stack **From Git**. StandardArray provisions its own DesignHub instance, database, and persistent volumes on the first deploy.

| Setting | Value |
| --- | --- |
| Stack name | standardarray |
| Repository | https://github.com/Shwhat/StandardArray.git |
| Branch | main |
| Compose file path | compose.yaml |
| Context directory | repository root |
| Build images on deploy | On |
| Auto-sync | Off for customer pilot; optional for development |
| Schedule | Only if auto-sync is approved, for example `*/15 * * * *` |

Keep the build cache enabled. The stack builds FreeCAD, PLM, and the proxy on your server and pulls the pinned DesignHub image. Git sync deploys changes to the Compose file, application builds, and component pins together. For customer use, select an approved release or stable revision where supported and keep auto-sync disabled until a controlled release policy is agreed. See the [customer deployment guide](CUSTOMER-DEPLOYMENT.md). Use the same stack name to preserve the existing named volumes.

## Set the stack variables

| Name | Value |
| --- | --- |
| `BIND_ADDRESS` | The server's trusted LAN IP address, such as `192.168.1.50` |
| `DESIGNHUB_PORT` | `443` |
| `DESIGNHUB_HTTP_PORT` | `80` |
| `FREECAD_PORT` | `8443` |
| `PLM_PORT` | `8444` |
| `CAD_USER` | `engineer` or your preferred CAD username |
| `CAD_PASSWORD_HASH` | A bcrypt hash of the CAD login password |

Generate the hash with `docker run --rm -it caddy:2-alpine caddy hash-password`. If editing raw dotenv text, enter the hash between single quotes to preserve the dollar signs. Use the CAD username and original password to sign in to the CAD and PLM sites.

If another service on the server already uses port 80 or 443, set an available host port for that variable and use the selected HTTPS port in your DesignHub URL.

## Deploy and test

1. Select **Deploy**. The first deployment downloads the official Linux FreeCAD build and builds the application images. Future Git syncs can use the build cache.
2. In the DesignHub container console, run `designhub setup-admin`. To use demo accounts, run `designhub seed` only on a disposable test stack, not on customer production data.
3. Open `https://SERVER-IP` for DesignHub, `https://SERVER-IP:8443` for FreeCAD, and `https://SERVER-IP:8444` for PLM. Use the same hostname or IP for all three services. The stack initially uses a self-signed certificate. Keep it on your trusted network.
4. Use the [draft workflow](../README.md#edit-a-designhub-draft-in-browser-freecad) to load and save a model. The stack supplies one CAD desktop for testing.

When enabled, Dockhand auto-sync deploys new commits to the tracked branch. This Compose stack uses builds for the StandardArray-specific services, so Git sync with **Build images on deploy** is the update mechanism for those services.

[Dockhand Git integration manual](https://dockhand.pro/manual/#git-integration)
