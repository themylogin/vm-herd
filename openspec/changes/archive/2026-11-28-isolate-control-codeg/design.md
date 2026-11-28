# Design

## Context

Before this change, the service `control-codeg` ran codeg on the default Compose network and published `CONTROL_CODEG_PORT:3080`. Three clients use it:

- the browser, at `http://localhost:CONTROL_CODEG_PORT/`;
- the backend, which polls `http://control-codeg:3080` (`vm_herd/activity.py`, spec `vm-activity`);
- `control-codeg-setup`, which calls `http://control-codeg:3080/api` (`ansible/control-codeg.yml`).

The agents in the container need the backend MCP server at `http://backend:8000/mcp`, the internet and the VMs over SSH.

The workstation of the user has the VLAN interface `enp3s0.30`. The agents must leave through it. Other deployments have no such interface, so `compose.yaml` must work without it.

Facts that shape the approach:

- An ipvlan or macvlan container cannot reach its host through the parent interface. The Docker bridge networks are on the host, so the VLAN network alone cuts codeg off from the backend and from the published port.
- Docker gives an ipvlan or macvlan container no DHCP lease. The network needs a subnet, a gateway and an address.
- A probe with a dummy parent interface showed that a container on an internal network and a macvlan network gets its default route through the gateway of the VLAN network. The internal network adds only its own subnet.

## Goals / Non-Goals

**Goals:**
- Keep `http://control-codeg:3080` as the address of the control codeg for the backend and the setup. No Python or Ansible change.
- Keep all state in `CONTROL_CODEG_DATA_DIR`. The move to a new service loses nothing.
- Let a deployment choose the way out of codeg in `compose.override.yaml` alone.

**Non-Goals:**
- No filter in vm-herd. The network that the deployment picks decides what the agents reach.
- No VLAN setting in `compose.yaml`.

## Decisions

### Two services and one internal network

Compose gets the network `control-codeg` with `internal: true`:

- `control-codeg-backend` runs codeg on `control-codeg` and `control-codeg-outside`. It publishes no port.
- `control-codeg` runs nginx on `default` and `control-codeg`. It publishes `${CONTROL_CODEG_PORT:?}:3080`.
- `backend` joins `control-codeg` in addition to `default`.

The internal network is the part that every deployment shares. It carries the workspace, the polling and the MCP calls. `control-codeg-outside` gives codeg its way out. In `compose.yaml` it is a plain bridge network that only codeg uses, so an override can redefine it without an effect on other services. Both control codeg services get `restart: unless-stopped`.

Alternative: put the internal network and the backend on it only in the override. Then `compose.yaml` and the override differ in three services, and a mistake in the override breaks the MCP server.

### The name `control-codeg` stays with the front service

The nginx listens on port 3080 and keeps the service name `control-codeg`. The backend, `control-codeg-setup`, the spec `vm-activity` and the e2e fake keep their address. codeg moves to `control-codeg-backend`.

### nginx forwards everything, WebSockets included

`control-codeg/nginx.conf` has one server on port 3080 with one `location /`. It uses `proxy_http_version 1.1` and passes `Upgrade` and `Connection` through a `map` on `$http_upgrade`. It sets `proxy_buffering off` so that streamed answers arrive at once. It sets `proxy_read_timeout 1d` because a WebSocket of a chat is quiet while a long tool call runs, and the default of 60 seconds closes it. It sets `client_max_body_size 0` so that a file that the user attaches to a chat is not cut at 1 MB.

`proxy_pass` uses a variable with `resolver 127.0.0.11`. nginx then looks up `control-codeg-backend` again after a restart of that container, and it starts while codeg is still down.

The image is a new `control-codeg` stage in the root `Dockerfile`: `FROM nginx:alpine` and a `COPY` of the config. This follows `frontend/Dockerfile`. The e2e overlay already replaces the `control-codeg` target with its fake codeg.

### The VLAN in `compose.override.yaml`

The override of the user redefines the network `control-codeg-outside`: `driver: ipvlan`, `ipvlan_mode: l2`, `parent: enp3s0.30`, the subnet `192.168.3.0/24` and the gateway `192.168.3.1`. It gives codeg the address `192.168.3.254` in that network. Compose merges these keys into the network and the service of `compose.yaml`, so the network list of codeg stays `control-codeg` and `control-codeg-outside`. The override is ignored by git and holds the deployment detail.

Alternative: `driver: macvlan`. The VMs are VirtualBox guests bridged onto `enp3s0.30`. VirtualBox passes a frame to the host only when it is addressed to the MAC address of `enp3s0.30`. A macvlan container has its own MAC address, so it reached the VLAN, but no frame from a VM came back to it. An ipvlan container uses the MAC address of the parent, and ipvlan hands the frames to the container by IP address.

Alternative: add the VLAN network to codeg and remove `default` with `networks: !override`. On the workstation of the user, the container still got `default`, and its default route went through the bridge.

Docker does not change the driver of an existing network. The first start with the override needs `docker compose down`, so that Compose creates `control-codeg-outside` again as ipvlan.

The override no longer gives codeg `host.docker.internal`. An ipvlan container cannot reach the host through its parent anyway.

The README shows the same override with example values.

### e2e overlay

The fake `control-codeg` of `compose.e2e.yaml` gets `depends_on: !reset []`. Then the e2e run does not start `control-codeg-backend` and needs no `contrib` archive.

## Risks / Trade-offs

- [codeg reaches the backend on port 8000 directly] → The MCP server already gives the agents these tools, and the HTTP API needs no more rights.
- [The address of codeg in the VLAN collides with a DHCP lease] → The user picks an address outside the DHCP range. The README says so.
- [The VMs are not reachable from the VLAN] → `ssh` to the VMs fails. The router of the VLAN must allow it.
- [Without the override, the agents reach every network of the workstation] → This is the old behavior. A deployment that needs a limit adds an override.

## Migration Plan

1. Run `docker compose down`.
2. Run `docker compose up -d --build`. Compose replaces the old `control-codeg` with the nginx and starts `control-codeg-backend`. codeg keeps its data, because `CONTROL_CODEG_DATA_DIR` does not change.

Rollback: restore the old `compose.yaml`, `compose.override.yaml` and `Dockerfile`, and run `docker compose up -d --build --remove-orphans`.
