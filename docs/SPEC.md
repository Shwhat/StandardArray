# StandardArray Integration Specification

| Field | Value |
| --- | --- |
| Version | 0.1 |
| Status | Draft for review |
| Date | 2026-11-30 |
| Related | [DesignHub specification](https://github.com/Shwhat/DesignHub/blob/main/docs/SPEC.md), [DesignHub data model](https://github.com/Shwhat/DesignHub/blob/main/docs/DATA-MODEL.md) |

## 1. Purpose

An engineer can create or edit a model in FreeCAD, associate it with a DesignHub part or assembly revision, and retrieve the exact files that were released. DesignHubPLM supplies template-driven CAD generation during the transition. StandardArray combines independently maintained DesignHub, DesignHubPLM and FreeCAD releases. Each project owns its application code, standalone installation and release process.

## 2. System responsibilities

| System | Responsibility |
| --- | --- |
| DesignHub | Owns part and assembly IDs, revisions, bills of design, attachments, permissions and change control. |
| DesignHubPLM | Generates CAD from a supported template and product parameters while the legacy application is in service. |
| FreeCAD | Opens and edits native models, recomputes geometry and produces exports. Use official FreeCAD builds. |
| StandardArray | Owns the shared Docker Compose deployment, version pins, integration adapters, cross-project tests and install and upgrade instructions. |

The engineering workflow must work on the local network. The development pipeline may use the internet to check upstream releases. If CAD generation is unavailable, engineers can still browse records, download existing files and use change control.

## 3. First milestone

1. Open or create a draft part or assembly revision in DesignHub.
2. Model the design in FreeCAD or use the PLM wizard with its supplied saw-blade template.
3. Upload the editable `.FCStd` as **Native design files** and any `.step` or `.stl` exports as **3D model**. Save the files on the draft. Use a common base filename to help identify the set.
4. Release the revision through the existing DesignHub process. Use the DesignHub item ID and revision to retrieve the files that were released.
5. For a design change, prepare a new draft revision, edit the native model in FreeCAD, regenerate the needed exports, and upload the updated set.

The first milestone uses downloads and uploads. Treat the CAD files as normal engineering attachments for access, backup and revision control. Models with external file dependencies need a defined packaging workflow before they enter the acceptance scope.

## 4. Proposed automated generation

The second milestone starts generation from a draft revision in DesignHub. The initial implementation supports the existing PLM template and output formats.

- The request identifies the target revision, the template and its version, and the parameter values with units where applicable.
- The CAD process returns the files, the FreeCAD version and any error details. DesignHub records the requester and inputs so the result can be traced.
- Verify edit permission when generation starts and before saving. If the draft changed or was released during generation, require review before attaching the result.
- Save the requested files together after successful generation. Failure, timeout or cancellation preserves the previous attachment set. Retrying the same request avoids duplicates.
- Show generation status and actionable errors. Keep existing revision downloads available during a run.

The interface to the CAD process should support a workstation or dedicated worker. Choose the first deployment after reviewing runtime requirements and how engineers will use it.

## 5. Shared deployment and updates

The proposed baseline uses Docker Compose on a Linux VM with the existing DesignHub services, a standalone PLM container with a headless FreeCAD subprocess and a separate browser desktop. Both containers use the same official FreeCAD build. The first release targets private browser sessions for interactive editing with the official FreeCAD desktop build on the server. A desktop client on the workstation can be added later. StandardArray versions the Compose bundle, pins the exact component images and tests the combined workflow before publishing updates. Component repositories continue releasing independently.

### Browser CAD editors

FreeCAD is the first editor. A DesignHub draft opens a working copy in a private browser session. Saving to DesignHub requires permission to edit the target draft and a check that the draft has not changed or been released since it was opened. A disconnected browser must be able to resume the session or recover its last saved work. Background PLM exports run in the PLM container. The meeting pilot uses a single access-protected desktop. An engineer signs in to DesignHub, enters the draft item number in the CAD workspace, and can open and save the native attachment without transferring files by hand. Private per-user workspaces are a team rollout requirement.

SolidCraft is a candidate second editor. Its WebAssembly build can be served with StandardArray, and its same-origin editor embed exposes document import, export and save acknowledgement. Evaluate a pinned build with a representative single-part design before adding it to the supported stack. A linked assembly needs a separate dependency test. See the [SolidCraft browser API](https://github.com/tangency-labs/solidcraft/blob/main/docs/browser-api.md).

DesignHub owns the revision and attachment workflow for both editors. Keep the native editable file in the format of the originating editor and use STEP for geometry exchange when supported. A STEP transfer must be tested as a geometry import. Keep the originating native file to preserve its editable feature history.

### Upstream compatibility

Test against official stable FreeCAD releases. The PLM compatibility branch includes a weekly check that resolves the latest stable release, runs the wizard and verifies the three downloads. Enable it on the default branch after review. DesignHub should verify its file and revision workflow independently of the FreeCAD runtime.

When a release fails the check, reproduce the issue with the sample template, compare with the last passing release, and fix the affected component or adapter in its owning repository. Keep the last passing release available until the new release passes. Review nanoPLM upstream independently for fixes that affect the fork.

## 6. Future consolidation and migration

1. Verify the manual workflow on the deployed DesignHub VM with an official FreeCAD release.
2. Bring generation into the DesignHub revision workflow, reusing the attachment store, permissions and change control.
3. Inventory legacy PLM data. Review SQLite components, instances, clients and file records alongside the wizard's in-memory products and generated CAD files. Map records to DesignHub IDs and resolve gaps before import.
4. Rehearse migration on a restored copy. Compare record counts and file checksums, verify access to sample records, and retain the legacy backup for recovery.

## 7. First milestone acceptance

| Check | Expected result |
| --- | --- |
| Generate and open | The wizard produces FCStd, STEP and STL files. The native model reopens and recomputes in FreeCAD. |
| Store and retrieve | An engineer saves the files on a draft DesignHub revision and downloads byte-identical copies. |
| Release and revise | Releasing a second revision leaves the original released files intact and retrievable. |
| Permissions | Only authorized users can change draft attachments or download files according to the revision's access rules. |
| Upstream compatibility | The scheduled check identifies the FreeCAD version and fails if a required output is missing. |

PLM generation and download tests passed locally on FreeCAD 1.0.2 and 1.1.4. Reopening and recomputing the saved model and verifying the deployed DesignHub workflow are pending.

## 8. Open decisions

- Which real part and assembly should be added to the acceptance tests?
- Where should automated generation run, and who maintains that runtime?
- Which PLM records and files need to migrate?
- When should linked assemblies, technical drawings and additional export formats enter scope?
