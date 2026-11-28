# Tasks

## 1. codeg behind nginx

- [x] 1.1 In `Dockerfile`, rename the stage `control-codeg` to `control-codeg-backend`. Verify with `docker compose build control-codeg-backend` and `ls /opt/codeg/codeg-server` in the image.
- [x] 1.2 Add `control-codeg/nginx.conf`: `resolver 127.0.0.11`, a `map` from `$http_upgrade` to the `Connection` value, and one server on port 3080. Its `location /` sets a variable to `http://control-codeg-backend:3080` and uses it in `proxy_pass`. It also sets `proxy_http_version 1.1`, the `Upgrade` and `Connection` headers, `proxy_buffering off`, `proxy_read_timeout 1d` and `client_max_body_size 0`. Add the stage `control-codeg` to `Dockerfile`: `FROM nginx:alpine` and a `COPY` of the file to `/etc/nginx/conf.d/default.conf`. Verify with `docker compose build control-codeg` and `nginx -t` in the image.
- [x] 1.3 In `compose.yaml`, add the network `control-codeg` with `internal: true` and the network `control-codeg-outside`. Rename the codeg service to `control-codeg-backend` with `target: control-codeg-backend`, `networks: [control-codeg, control-codeg-outside]` and no `ports`. Keep its environment, volumes and `restart`. Add the service `control-codeg` with `target: control-codeg`, `networks: [default, control-codeg]`, `ports: ["${CONTROL_CODEG_PORT:?}:3080"]`, `restart: unless-stopped` and `depends_on: [control-codeg-backend]`. Add `networks: [default, control-codeg]` to `backend`. Verify that `docker compose -f compose.yaml config` shows no port on `control-codeg-backend` and `internal: true` on the network.
- [x] 1.4 In `compose.e2e.yaml`, add `depends_on: !reset []` to the fake `control-codeg`. Verify that `docker compose -f compose.yaml -f compose.e2e.yaml run --rm --build e2e` passes and that `docker compose -f compose.yaml -f compose.e2e.yaml ps -a` does not list `control-codeg-backend`. Then run `docker compose -f compose.yaml -f compose.e2e.yaml down -v`.
- [x] 1.5 Run `docker compose -f compose.yaml up -d --build backend control-codeg control-codeg-backend control-codeg-setup` with test directories. Verify these points:
  - `POST http://localhost:$CONTROL_CODEG_PORT/api/health` with the `CODEG_BEARER` token answers 200 with version `0.42.0`.
  - `docker compose logs control-codeg-setup` ends with `failed=0`.
  - `docker compose logs control-codeg-backend` shows "Added HTTP MCP server vm-herd".
  - In `control-codeg-backend`, `git ls-remote https://github.com/git/git HEAD` prints a commit, and `ssh -T git@github.com` reaches the GitHub server.
  - In `control-codeg-backend`, an MCP `initialize` to `http://backend:8000/mcp` answers 200.
  - After `docker compose up -d --force-recreate control-codeg-backend`, the health call through the port answers 200 again without a restart of `control-codeg`.
- [x] 1.6 In `README.md`, describe the two services, the internal network and the network `control-codeg-outside` of codeg in the "Control codeg" section. Change `docker compose logs control-codeg` to `docker compose logs control-codeg-backend` in "New codeg version". Verify that every `CONTROL_CODEG_*` variable of `compose.yaml` appears in the README.
- [x] 1.7 Run `docker compose --profile check run --rm --build check`. Verify that ruff, mypy and pytest pass.

## 2. VLAN override

- [x] 2.1 In `compose.override.yaml`, give `control-codeg-backend` the address `192.168.3.254` in `control-codeg-outside`. Redefine the network `control-codeg-outside` with `driver: ipvlan`, `ipvlan_mode: l2`, `parent: enp3s0.30`, the subnet `192.168.3.0/24` and the gateway `192.168.3.1`. Remove `host.docker.internal` from the control codeg. Verify that `docker compose config` lists only `control-codeg` and `control-codeg-outside` for `control-codeg-backend`, with the ipvlan driver. Verify with a dummy parent interface that a container on an internal network and a macvlan network gets its default route through the macvlan gateway.
- [x] 2.2 In `README.md`, add an example override with an ipvlan network on `enp3s0.30`. State that Docker gives no DHCP lease, that macvlan does not reach VMs bridged onto the same parent, that the container cannot reach the workstation through the parent, and that the VMs must be reachable from the VLAN. Verify that the example renders with `docker compose config`.

## 3. Integration on the workstation

- [ ] 3.1 Ask the user to run `docker compose down` and `docker compose up -d --build`. Verify that `docker inspect` lists only `control-codeg` and `control-codeg-outside` for `control-codeg-backend`, that `docker compose exec control-codeg-backend cat /proc/net/route` shows the default route on the ipvlan interface, that `git ls-remote https://github.com/git/git HEAD` works there, that `192.168.0.1` logs `curl 192.168.0.1` from `192.168.3.254`, and that `curl 192.168.3.2:3080` from codeg reaches the VM.
- [ ] 3.2 Ask the user to run `docker compose exec control-codeg-backend ssh -o StrictHostKeyChecking=accept-new root@<VM IP> true` with the IP of a provisioned VM. Verify that it exits with status 0.
- [ ] 3.3 Ask the user to open the "Control" tab in vm-herd and start a `claude_code` chat. Verify these points:
  - The answer of the agent appears while the agent writes it.
  - The agent calls `list_organizations` and gets the organizations of `config.yaml`.
  - The tab shows the spinner while the agent works and the green checkmark after the turn.
