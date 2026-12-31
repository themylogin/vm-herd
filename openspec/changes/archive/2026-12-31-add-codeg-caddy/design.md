# Design

## Context

- codeg 0.42.0 runs on each VM on `0.0.0.0:3080` with `CODEG_TOKEN`. The backend (`vm_herd/codeg.py`) and the playbook (`codeg_api`) call it there with `CODEG_BEARER`.
- The codeg 0.42.0 page opens the workspace without a token when it holds none and `POST /api/health` answers 200 (`src/app/page.tsx`, `probeProxyAuthentication`). Without a token it sends no `Authorization` header and only the `codeg-events` WebSocket subprotocol.
- codeg allows CORS from any origin (`CorsLayer::new().allow_origin(Any)` in `src-tauri/src/web/router.rs`).
- codeg 0.42.0 binds its dev-server bridge on demand on the ten ports after its own, on its own bind address. It skips a port that is busy (`browser_bridge.rs`).
- The control codeg front is `nginx:alpine` with `control-codeg/nginx.conf`. The image holds `envsubst`.
- The workstation port 3081 belongs to the vm-herd frontend. Caddy on the VMs and nginx inside the `control-codeg` container use 3081, so the ports do not collide.

## Goals / Non-Goals

**Goals:**
- The same request rules for Caddy on the VMs and nginx of the control codeg, as the specs state.

**Non-Goals:**
- Caddy in front of the dev-server bridge ports. codeg guards them with its own capability.
- IPv6 addresses or host names in `Host`.
- A change to how the backend or the playbook calls codeg.

## Decisions

**Caddy runs as a single binary from `contrib/caddy/caddy`.** This matches the codeg archives: a pinned build, no internet on the VM, and `ansible.builtin.copy` sends it only when its checksum differs. Alternative: `get_url` from the GitHub release on the VM. Rejected, because the VM then needs GitHub. Alternative: nginx from apt. Rejected, because the template and TrueNAS VMs have different package sources.

**Caddy has its own port; codeg stays on `0.0.0.0:3080`.** The bridge binds on codeg's address, so codeg on `127.0.0.1` would hide the bridge from the browser. The backend and the playbook keep their URL. Alternative: Caddy on 3080 and codeg on `127.0.0.1:3079`. Rejected for the bridge.

**`CODEG_BRIDGE_PORTS=3082-3091`.** Without it, the bridge tries 3081 first. When Caddy restarts, the bridge can take 3081, and Caddy then cannot start. The range keeps ten bridge ports.

**The token comes from the unit environment.** `codeg-caddy.service` gets `Environment="CODEG_TOKEN=..."` with the same escaping filter as `codeg-server.service.j2`. The static `ansible/Caddyfile` uses the runtime placeholder `{env.CODEG_TOKEN}`, so the file holds no secret and any token works. Alternative: `{$CODEG_TOKEN}`. Rejected, because Caddy reads it as Caddyfile text, and a token with a space or a quote breaks the file.

**The Caddyfile:**

```
{
	admin off
}

:3081 {
	@foreign expression `!{hostport}.matches("^(localhost|[0-9.]+)(:[0-9]+)?$") || ({header.Origin} != "" && {header.Origin} != "http://" + {hostport})`
	respond @foreign 403
	reverse_proxy 127.0.0.1:3080 {
		header_up Authorization "Bearer {env.CODEG_TOKEN}"
	}
}
```

`admin off` closes the Caddy admin API on `localhost:2019`, so a local process cannot rewrite the Caddy config. `reverse_proxy` passes WebSocket upgrades and has no read timeout on them.

**The unit sets `StateDirectory=caddy` and `Environment=HOME=/var/lib/caddy`.** Caddy keeps its instance id and its saved config under `$HOME`. The unit runs as root without `User=`, so these lines put the files in one known place.

**The rules check `Host` and `Origin`, not `Sec-Fetch-Site`.** The vm-herd page loads each iframe cross-site, so a `Sec-Fetch-Site` rule would block the frame. Browsers send `Origin` on each cross-origin fetch, form POST and WebSocket handshake. A rebound DNS name makes `Origin` match the name, but `Host` then holds the name too, and the IPv4 rule refuses it. Alternative: compare `Host` with the VM IP from provisioning. Rejected, because a VM can get a new DHCP address after a restart, and vm-herd follows it without a new run. Alternative: `CODEG_AUTH=proxy-jwt` with a self-made key set. Rejected, because it needs a key server and a long-lived signed JWT.

**The nginx rules are a second `server` on 3081 in the same file.** Compose passes `CODEG_BEARER` as a build argument. A `RUN` step mounts `nginx.conf` for that step only and writes `envsubst '${CODEG_BEARER}'` output to `/etc/nginx/conf.d/default.conf`, so `proxy_set_header Authorization "Bearer ${CODEG_BEARER}";` gets the token. The format argument limits `envsubst` to this one variable, so nginx variables such as `$host` stay. The token is not a secret for this setup, so it may sit in the image. Two `map` blocks give the rules. One matches `$http_host` against the `localhost`/IPv4 pattern. The other matches `"$http_origin $http_host"` against an empty origin or `^http://(\S+) \1$`. Alternative: the template directory of the image, filled from the container environment at each start. Rejected by the user in favor of a build argument. Alternative: the rules on 3080 too. Rejected, because the backend sends `Host: control-codeg:3080`, which the rule refuses, and the Compose network keeps the token check.

**The e2e fake codeg serves the same app on 3080 and 3081.** It stands for codeg and Caddy on a VM, so the iframe tests load `:3081/workspace`.

## Risks / Trade-offs

- [Any device that reaches port 3081 of a VM or `CONTROL_CODEG_PORT` uses codeg without the token] → The VLAN 30 router decides who reaches the VMs. The README states the exposure.
- [A browser address with a host name gets 403, for example `CONTROL_CODEG_URL=http://desktop.lan:3082`] → The README tells the user to use an IP address or `localhost`.
- [After a change of `CODEG_BEARER`, `docker compose up -d` without `--build` keeps the old token in nginx, and the Control tab asks for a token] → The README tells the user to rebuild.
- [A `CODEG_BEARER` with `"`, `\` or `$` breaks the nginx line: `"` and `$` stop nginx at start, and `\` can change the token] → The README states the limit.
- [The Caddy `expression` syntax is not tried yet] → A task checks each rule with `curl` on one VM before the README is final.
- [A VM without Caddy shows a frame that does not load] → The VM gets Caddy at "Provision again".

## Migration Plan

- Download the Caddy release into `contrib/caddy/caddy`. Then run `docker compose up -d --build`.
- Click "Provision again" on each VM.
- Rollback: revert the change and rebuild. The iframes go back to 3080. On each VM, `systemctl disable --now codeg-caddy` stops Caddy.
