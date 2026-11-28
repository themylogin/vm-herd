# Proposal

## Why

The control codeg runs agents as `root` in "Bypass permissions". Today they share the default Compose network, so their traffic leaves through the workstation and reaches every network that the workstation reaches. A deployment needs to send this traffic through a network of its own choice, such as an isolated VLAN, while the workspace, the polling and the MCP server keep working.

## What Changes

- **BREAKING**: codeg moves from the service `control-codeg` to the new service `control-codeg-backend`. It publishes no port.
- The service `control-codeg` becomes an nginx. It publishes `CONTROL_CODEG_PORT` and forwards every request, WebSockets included, to `control-codeg-backend:3080`. It listens on port 3080, so `http://control-codeg:3080` stays the address for the backend and `control-codeg-setup`.
- The new internal network `control-codeg` connects codeg, the nginx and the backend.
- codeg reaches everything else through its own network `control-codeg-outside`. In `compose.yaml` this is a plain bridge network. A deployment redefines it in `compose.override.yaml`, for example as an ipvlan network on a VLAN interface.
- The workstation of the user gets such an override: an ipvlan network on `enp3s0.30`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `control-codeg`: codeg runs in its own service behind an nginx, on an internal network with the backend, and leaves through one network that a deployment can redefine.

## Impact

- `compose.yaml`, `compose.e2e.yaml`: two services, a new internal network, and the backend on that network.
- `compose.override.yaml` (ignored by git): the ipvlan network of the user.
- `Dockerfile`: the `control-codeg` stage gets the name `control-codeg-backend`. A new `control-codeg` stage holds nginx.
- New file: `control-codeg/nginx.conf`.
- `README.md`: the "Control codeg" section and the "New codeg version" steps.
- No change to Python code, to the polling address or to the VM playbook.
