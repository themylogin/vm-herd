# Tasks

## 1. Caddy binary

- [x] 1.1 Add `/contrib/caddy/caddy` to `.gitignore`, then extract `caddy` from `https://github.com/caddyserver/caddy/releases/download/v2.11.9/caddy_2.11.9_linux_amd64.tar.gz` into `contrib/caddy/`; verify that `contrib/caddy/caddy version` prints `v2.11.9` and that `git status` does not list the file
- [x] 1.2 Add `caddy/caddy` and the download command to the `contrib/` paragraph of `README.md`; verify that the command, run as written in an empty directory, gives the same file as 1.1

## 2. Caddy on the VM

- [x] 2.1 Add `"CODEG_BRIDGE_PORTS=3082-3091"` to the `Environment=` line of `ansible/codeg-server.service.j2`; verify that `ansible-playbook --syntax-check ansible/playbook.yml` passes in the backend image
- [x] 2.2 Add `ansible/Caddyfile` as in design.md, and `ansible/codeg-caddy.service.j2` with `ExecStart=/usr/local/bin/caddy run --config /etc/caddy/Caddyfile`, the token line of `codeg-server.service.j2` with `CODEG_TOKEN`, `Environment=HOME=/var/lib/caddy`, `StateDirectory=caddy`, `Restart=always`, `RestartSec=5`, `StartLimitIntervalSec=0` and `WantedBy=multi-user.target`; verify that `contrib/caddy/caddy validate --config ansible/Caddyfile` passes
- [x] 2.3 In a throwaway container with its own network, run an echo server on `127.0.0.1:3080` that prints the `Authorization` header, and Caddy with `ansible/Caddyfile`; verify with `curl` on `:3081` each scenario of "codeg Caddy requests" that does not need a browser: no header and `Bearer other` reach the echo server as `Bearer <token>`, a token with `"`, `\` and `%` arrives unchanged, `Host: evil.example.test:3081`, `Origin: http://evil.example.test` and `Origin: null` get 403, and a request with `Origin: http://<Host>` or without `Origin` passes
- [x] 2.4 After "Enable and start the codeg server" in `ansible/playbook.yml`, add tasks that copy `contrib/caddy/caddy` to `/usr/local/bin/caddy` with mode `0755`, copy `ansible/Caddyfile` to `/etc/caddy/Caddyfile`, write the unit from `codeg-caddy.service.j2`, and enable and start `codeg-caddy`; the first three notify a new handler "Restart codeg-caddy"; verify the syntax check again
- [x] 2.5 Describe Caddy in the provisioning paragraph of `README.md`: Caddy on port 3081, the token it adds, the `Host` and `Origin` rules, the bridge ports 3082-3091, and that any device that reaches port 3081 uses codeg without the token; verify that the order in the text matches the task order in the playbook

## 3. VM iframe

- [ ] 3.1 Change the VM iframe in `frontend/src/main.tsx` to `http://${vm.ip}:3081/workspace`; verify that `npm run build` passes in the frontend image
- [x] 3.2 Make `tests/e2e/fake_codeg.py` serve the same app on ports 3080 and 3081, and change every VM `:3080/workspace` and `:3080` request filter in `tests/e2e/test_ui.py` to `:3081`, leaving `http://control-codeg:3080/workspace`; verify that no other `:3080` remains in `test_ui.py` except the `/control/` calls

## 4. Control codeg nginx

- [x] 4.1 In `control-codeg/nginx.conf`, add the two `map` blocks and a second `server` on port 3081 with the proxy settings of the 3080 server plus `proxy_set_header Authorization "Bearer ${CODEG_BEARER}";` and a 403 for each rule; verify that the 3080 server is unchanged in `git diff`
- [x] 4.2 In the `control-codeg` target of `Dockerfile`, add `ARG CODEG_BEARER` and a `RUN` step that bind-mounts `nginx.conf` and writes `envsubst '${CODEG_BEARER}'` output to `/etc/nginx/conf.d/default.conf`, and in `compose.yaml` give `control-codeg` the build argument `CODEG_BEARER: ${CODEG_BEARER:?}` and the port `"${CONTROL_CODEG_PORT:?}:3081"`; verify that `nginx -t` passes in the built image and that `/etc/nginx/conf.d/default.conf` holds the token and the unchanged `$http_upgrade`
- [x] 4.3 Describe the published port in the "Control codeg" section of `README.md`: the published port adds the token, port 3080 in the Compose network keeps the token check, `CONTROL_CODEG_URL` must use an IP address or `localhost`, and `CODEG_BEARER` must not contain `"`, `\` or `$`; verify that the section still names both ports correctly

## 5. Integration

- [ ] 5.1 Rebuild the images, then run the `check` profile and the e2e stack; verify that both pass
- [ ] 5.2 Click "Provision again" on one VM; verify that `systemctl is-active codeg-caddy` prints `active`, that `ss -ltn` shows `0.0.0.0:3081`, that a second run reports the Caddy tasks as `ok`, and that a run with `contrib/caddy/caddy` moved away fails and names `contrib/caddy/caddy`
- [ ] 5.3 From the workstation, send `curl` requests to the VM; verify that `POST :3081/api/health` without a token answers 200, that `Host: evil.example.test:3081` and `Origin: http://evil.example.test` get 403, and that `POST :3080/api/health` with `Bearer other` gets 401
- [ ] 5.4 The user opens the VM tab in a fresh browser profile; verify that the workspace opens with no token prompt, that a chat streams its answer, that a chat that runs `sleep 600` shows the answer after it, and that a dev server on port 3000 opens in the codeg browser on a port from 3082 to 3091
- [ ] 5.5 Run `docker compose up -d --build` for the control codeg; verify that `POST http://localhost:<CONTROL_CODEG_PORT>/api/health` without a token answers 200, that `Origin: http://evil.example.test` gets 403, that `POST http://control-codeg:3080/api/health` with `Bearer other` from the backend container gets 401, and that the Control tab opens with no token prompt
