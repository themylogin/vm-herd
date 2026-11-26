# Tasks

## 1. Live API check

- [x] 1.1 On a provisioned VM, run `curl -s -X POST -H "Authorization: Bearer $CODEG_BEARER" -H "Content-Type: application/json" -d '{}' http://127.0.0.1:3080/api/list_open_folder_details` and the same for `acp_list_agents`; record both responses in `openspec/changes/add-codeg-workspace-setup/design.md` under Context as the observed shape (path and agent fields only). Verify the folder objects carry `path` and the agent objects carry `agent_type`, `env`, `installed_version`; adapt the filters in design.md if a field is named differently

## 2. Playbook

- [x] 2.1 Add `codeg_api`, `codeg_headers` and `claude_env` to the play `vars` of `ansible/playbook.yml` as in the design; verify `ansible-playbook --syntax-check` passes in the check image
- [x] 2.2 Add the task "Wait for the codeg server" (`uri` on `{{ codeg_api }}/health`, `until: health.status == 200`, `retries: 30`, `delay: 2`, headers `codeg_headers`) after "Enable and start the codeg server"; verify the syntax check passes and a run against a VM with a stopped codeg fails after 60 seconds with the health URL in its output
- [x] 2.3 Add "Read the codeg folders" (`list_open_folder_details`, `changed_when: false`) and "Open the work directory in codeg" (`open_folder` with `{{ workdir }}`, `when` the path is not in the list); verify a run against a fresh VM reports the open task changed and `list_open_folder_details` afterwards holds `{{ workdir }}`
- [ ] 2.4 Add "Read the codeg agents" (`acp_list_agents`, `changed_when: false`), "Pick the claude_code agent" (`set_fact` with `selectattr` and `first`), "Set the claude_code environment in codeg" (`acp_update_agent_env`, `when: claude_agent.env != claude_env`) and "Detect the claude_code version in codeg" (`acp_detect_agent_local_version`, `when: claude_agent.installed_version is none`); verify a run against a fresh VM reports both writes changed and `acp_list_agents` afterwards shows the four variables and `installed_version` `0.100.0`
- [x] 2.5 README: add the three codeg steps to the provisioning paragraph and name the playbook as the second caller of the codeg API in "New codeg version"; verify the paragraph lists wait, folder and agent settings in the playbook order

## 3. Integration

- [ ] 3.1 `docker compose up -d --build`, click "Provision again" on a provisioned VM; verify the dialog ends with `Provisioned`, the VM tab shows the `work` folder in the codeg workspace, the codeg agent settings show the four variables and the installed version, and a second "Provision again" reports `changed=0` for the seven new tasks
