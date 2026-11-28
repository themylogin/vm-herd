# Proposal

## Why

The user wants one codeg agent that controls the VMs: it starts VMs and sessions through the vm-herd MCP server and logs in to VMs over SSH. Today codeg runs only on the VMs, so no agent sits above them.

## What Changes

- A new Compose service `control-codeg` runs codeg 0.42.0 with claude-agent-acp from the `contrib/` archives.
- Compose publishes the codeg port of the container on `CONTROL_CODEG_PORT` of the workstation. The token is `CODEG_BEARER`, as on the VMs.
- Compose mounts `CLAUDE_DIR` at `/root/.claude` in the container, as the VMs mount it over NFS.
- Compose mounts `CONTROL_CODEG_DATA_DIR` at `/root`. The codeg database, `~/.claude.json` and other state of the container stay there after a rebuild.
- `root` in the container uses the SSH keys in `CONTROL_CODEG_DATA_DIR/.ssh`. The user puts them there.
- On each start, the container registers the vm-herd MCP server with Claude Code under the name `vm-herd`, with `MCP_BEARER` as its token.
- New chats in the control codeg start in "Bypass permissions". The `claude_code` agent gets the same environment as on the VMs. A one-shot service `control-codeg-setup` sets the agent through the codeg API.
- The provision playbook adds the key `CONTROL_CODEG_DATA_DIR/.ssh/id_rsa.pub` to `/root/.ssh/authorized_keys` on each VM. Compose mounts `CONTROL_CODEG_DATA_DIR/.ssh` read-only into the backend.
- `.env` requires `CONTROL_CODEG_PORT` and `CONTROL_CODEG_DATA_DIR`. No key path goes into `.env`.
- **BREAKING**: `docker compose up` stops when one of these two settings is missing. A provision run fails while `CONTROL_CODEG_DATA_DIR/.ssh/id_rsa.pub` is missing. VMs that were provisioned before this change get the key only after "Provision again".

## Capabilities

### New Capabilities
- `control-codeg`: the codeg container on the workstation: its image, port, token, mounts, SSH login, agent settings and the MCP server it offers to Claude Code.

### Modified Capabilities
- `vm-provisioning`: the backend gets the key directory of the control codeg, the playbook command passes the public key path, and the playbook authorizes the key for `root` on the VM.

## Impact

- `Dockerfile`: a new `control-codeg` target on a Node.js base image.
- A new start script for the container, which runs `claude mcp add` and then `codeg-server`.
- `compose.yaml`: the `control-codeg` and `control-codeg-setup` services and one more read-only mount on `backend`.
- `vm_herd/__main__.py`, `vm_herd/context.py` (`AnsibleConfig`), `vm_herd/provision.py`: one more playbook variable.
- `ansible/playbook.yml`: the new key task. Its codeg health and agent tasks move to a tasks file that the new `ansible/control-codeg.yml` shares.
- `tests/ansible/playbook.yml`, `tests/conftest.py`, `tests/test_provision.py`.
- `README.md`: the new settings and the control codeg.
- Out of scope: `CONTROL_CODEG_URL` in `.env`. Nothing in this change reads it.
