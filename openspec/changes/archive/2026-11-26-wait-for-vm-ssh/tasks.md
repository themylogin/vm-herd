# Tasks

## 1. Playbook

- [x] 1.1 Add the task "Wait for SSH" (`ansible.builtin.wait_for_connection`, `sleep: 2`, `timeout: 300`) as the first task in `ansible/playbook.yml`, before "Mount the work directory"; verify `ansible-playbook --syntax-check ansible/playbook.yml` passes in the `check` image
- [x] 1.2 README: add the wait for SSH as the first step of the provisioning paragraph; verify the paragraph names the 300-second limit and that the wait comes before the NFS mounts
- [x] 1.3 `docker compose up -d --build`, then run `docker compose exec backend ansible-playbook -i 192.0.2.1, -u root --private-key /ssh/id_rsa /app/ansible/playbook.yml`; verify it fails after about 300 seconds with `timed out waiting for ping module test` and runs no later task

## 2. Integration

- [x] 2.1 Create a new VM in the UI and let the backend start the first run on its own; verify the run ends with `Provisioned`, the output shows `TASK [Wait for SSH]` and holds no `UNREACHABLE` line
- [x] 2.2 Click "Provision again" on the same VM; verify the run ends with `Provisioned` and `PLAY RECAP` shows `changed=0`
