# Proposal

## Why

Each VM tab and the Control tab show codeg from its own address, so the browser asks for the codeg token once per VM and again for each new VM. codeg 0.42.0 has no setting that turns the token off. It opens the workspace without a prompt when a server in front of it adds the token to each request.

## What Changes

- The playbook installs Caddy on each VM from the single binary `contrib/caddy/caddy`, with the service `codeg-caddy.service`.
- Caddy listens on port 3081 of the VM. It forwards each request to codeg on `127.0.0.1:3080` and replaces the `Authorization` header with `Bearer <CODEG_BEARER>`.
- Caddy refuses with 403 a request whose `Host` is not `localhost` or an IPv4 address. This stops DNS rebinding. It also refuses with 403 a request whose `Origin` is not `http://<Host>`. This stops pages on other sites. A request without `Origin` passes.
- `codeg-server.service` gets `CODEG_BRIDGE_PORTS=3082-3091`. By default codeg 0.42.0 binds its dev-server bridge on ports 3081-3090, and that range includes the Caddy port.
- **BREAKING** The VM iframe moves from `http://<ip>:3080/workspace` to `http://<ip>:3081/workspace`. A VM shows its workspace again only after "Provision again".
- The nginx of the control codeg gets a second listener on port 3081 with the same rules. Compose publishes `CONTROL_CODEG_PORT` on it and builds its image with `CODEG_BEARER`. Port 3080 in the Compose network keeps its plain forward, so polling and `control-codeg-setup` keep sending the token.
- **BREAKING** A client on `CONTROL_CODEG_PORT` gets into codeg without the token.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `vm-provisioning`: the contrib directory holds the Caddy binary, the codeg unit sets the bridge ports, and the playbook installs Caddy in front of codeg.
- `control-codeg`: the published port adds the token, and the wrong-token check moves to the Compose network.
- `vm-tabs-ui`: the VM iframe uses port 3081.

## Impact

- `ansible/playbook.yml`, `ansible/codeg-server.service.j2`, new `ansible/codeg-caddy.service.j2` and `ansible/Caddyfile`.
- `contrib/caddy/caddy` (not in git) and `.gitignore`.
- `control-codeg/nginx.conf`, `Dockerfile` (target `control-codeg`), `compose.yaml`.
- `frontend/src/main.tsx`.
- Tests: `tests/e2e/fake_codeg.py`, `tests/e2e/test_ui.py`.
- `README.md`.
- Any device that reaches port 3081 of a VM or `CONTROL_CODEG_PORT` uses codeg without the token. Agents on the VMs already can read `CODEG_BEARER` in `/etc/systemd/system/codeg-server.service`.
