# Proposal

## Why

Today a VM in vm-herd is only a row with a work directory. No virtual machine exists behind it. The user wants the `+` button to create a real VirtualBox machine from a template through [vm-herd-vm](../../../../vm-herd-vm), and wants to start and stop it from the page.

## What Changes

- **vm-herd-vm:** new required `VM_HERD_VM_URL` in `.env`, the address of the vm-herd-vm daemon (`http://host.docker.internal:8743`). The backend speaks its JSON-RPC API (`list_templates`, `list_vms`, `create_vm`, `start_vm`, `stop_vm`). Tests use a mocked daemon.
- **Templates:** the organization `template` field from `config.yaml` is a glob, for example `TrueNAS-*`. The backend stores it in the database. The "New VM" dialog offers the daemon templates whose name matches the glob.
- **Dialog:** under "Name" the dialog gets a "Template" choice and the fields "CPUs", "Memory (MB)", "Disks" and "Disk size (GB)". The template fills the four fields with its defaults. "Create" adds the row and the work directory, then creates the machine at the daemon. When the daemon fails, the backend removes the row and the directory and the dialog shows the daemon's error.
- **Machine name:** the daemon machine of a VM is named `<organization>-<name>`. Names are global at the daemon, but unique only per organization in vm-herd.
- **Running state:** the backend keeps the running state of each VM in memory. On start it reads `list_vms` from the daemon. A VM that the daemon does not list is stopped. Start and Stop change the state at once. A "Refresh" button at the right end of the organization bar reads the states from the daemon again.
- **Stopped VM:** a stopped VM shows a grey "Stopped" icon instead of the spinner or checkmark. The backend does not poll codeg on it. Its right-click menu has "Start". A running VM has "Stop".
- **API:** new methods `list_templates`, `start_vm`, `stop_vm` and `refresh_vms`. `create_vm` takes `template`, `cpus`, `memory`, `disks` and `disk_size`. VM items get `running`. Organization items get `template`. `vm_updated` fires on a running change.
- **Shared JSON-RPC client:** vm-herd-fs and vm-herd-vm use one JSON-RPC client class and one error class, because two daemons now share the same transport.

Out of scope: the VM IP (`vm_ip`), so a created VM keeps `ip` `null` and shows no iframe; destroy of a machine; the `workdir` field of a template; a periodic refresh of the states.

## Capabilities

### New Capabilities

- `vm-machines`: the vm-herd-vm connection (`VM_HERD_VM_URL`), the machine name of a VM, template matching by the organization glob, machine creation with cleanup on failure, start and stop, and the in-memory running state with its load on start and on refresh.

### Modified Capabilities

- `organizations`: the organization table also stores `template`; `template` is a glob over daemon template names.
- `vm-api`: `list_templates`, `start_vm`, `stop_vm`, `refresh_vms`, the new `create_vm` params and failure behavior, `running` in VM items, `template` in organization items, `vm_updated` on a running change.
- `vm-activity`: only a running VM with an `ip` is polled; a stopped VM is not busy.
- `vm-tabs-ui`: the template and size fields of the dialog, the "Stopped" icon, the "Start" and "Stop" menu items, and the "Refresh" button.

## Impact

- Backend: new `vm_herd/jsonrpc.py` (shared client), `vm_herd/vm_herd_vm.py` (daemon client) and `vm_herd/machines.py` (templates, machine name, running state); changes to `models.py`, `api.py`, `app.py`, `activity.py`, `organizations.py`, `vm_herd_fs.py`, `mounts.py` and `__main__.py`; a new Alembic revision for `organization.template`.
- Compose and env: `VM_HERD_VM_URL` reaches the `backend` service; `.env` gets `VM_HERD_VM_URL=http://host.docker.internal:8743`.
- Frontend: `src/main.tsx` and a new `src/components/ui/select.tsx`.
- Tests: `tests/conftest.py` gets a fake vm-herd-vm; new `tests/test_vm_herd_vm.py` and `tests/test_machines.py`; `tests/test_api.py` and `tests/test_activity.py` change with the item shape; new `tests/e2e/fake_vm_herd_vm.py`, a `vm-herd-vm` service in `compose.e2e.yaml`, and new e2e tests.
- Data: the two seeded dev VMs have no daemon machine, so they show as stopped and are not polled until a machine named `truenas-192.168.0.254` or `personal-192.168.0.198` exists.
