# Tasks

## 1. Host setting

- [x] 1.1 Add `TZ: ${TZ:?}` to the backend `environment` in `compose.yaml`, and add `TZ=Etc/UTC`, the zone of this machine, to the `.env` of this checkout; verify that `docker compose --env-file <copy of .env without TZ> config` stops with an error that names `TZ`
- [x] 1.2 Add `TZ=Europe/Berlin` to the `.env` example in `README.md`, and say that `TZ` is the zone of the VMs, that `timedatectl show -p Timezone --value` prints it, and that the backend logs use it too; verify the example block still lists every `${VAR:?}` of `compose.yaml`

## 2. Backend

- [x] 2.1 Add `timezone: str` to `AnsibleConfig` in `vm_herd/context.py`, read `os.environ["TZ"]` in `vm_herd/__main__.py`, and pass `"timezone": ansible.timezone` in `vm_herd/provision.py`
- [x] 2.2 Add `"Europe/Berlin"` to `ANSIBLE` in `tests/conftest.py`, add `, timezone {{ timezone }}` to the end of the debug message in `tests/ansible/playbook.yml`, and add `, timezone Europe/Berlin` to the end of `DEBUG_LINE` in `tests/test_provision.py`; verify that `tests/test_provision.py` passes in the `check` profile

## 3. Playbook

- [x] 3.1 After "Enable and start the mount units" and before "Unpack codeg" in `ansible/playbook.yml`, add a `community.general.timezone` task with `name: "{{ timezone }}"` for a VM without `middlewared.service`; verify that `ansible-playbook --syntax-check ansible/playbook.yml` passes in the backend image
- [x] 3.2 Next to it, for a VM with `middlewared.service`, add a `midclt call system.general.config` task with `changed_when: false` and a `midclt call system.general.update` task that runs only when the stored `timezone` differs; verify the syntax check again
- [x] 3.3 Describe the timezone step in the provisioning paragraph of `README.md`: `timedatectl` on most VMs, the middleware setting on a TrueNAS VM, new zone for new chats only, and "Provision again" for existing VMs; verify that the order in the text matches the task order in the playbook

## 4. Integration

- [ ] 4.1 Rebuild the images, then run the `check` profile and the e2e stack; verify that both pass
- [ ] 4.2 Click "Provision again" on a VM without `middlewared.service`; verify that `timedatectl show -p Timezone --value` prints the `.env` zone, and that a second run reports the timezone task as `ok`
- [ ] 4.3 Boot a TrueNAS VM and click "Provision again" as soon as it has an IP; verify that the `midclt` tasks pass at the first attempt, that `midclt call system.general.config` shows the zone, and that `timedatectl` prints it after a reboot
- [ ] 4.4 Run `community.general.timezone` with `name=Europe/Nowhere` against the Ubuntu VM, and `midclt call system.general.update '{"timezone": "Europe/Nowhere"}'` on the TrueNAS VM; verify that both fail, that the Ansible output names `Europe/Nowhere`, and that the zones stay as they were
