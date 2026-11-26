# Tasks

## 1. Playbook

- [x] 1.1 In `ansible/playbook.yml`, add "Create the Claude managed settings directory" and "Set bypass permissions as the default Claude mode" after "Unpack claude-agent-acp", as in the design; verify `ansible-playbook --syntax-check` passes in the check image
- [x] 1.2 README: in the provisioning paragraph, add that the playbook writes `/etc/claude-code/managed-settings.json`, so a new chat starts in "Bypass permissions". In "New codeg version", add a step to open a new `claude_code` chat and check the mode picker. Verify both paragraphs name the file and the mode

## 2. Integration

- [x] 2.1 `docker compose up -d --build`, then click "Provision again" on a provisioned VM; verify the dialog ends with `Provisioned` and both new tasks report changed
- [x] 2.2 On that VM, open a new `claude_code` chat in a browser with no saved mode for that VM origin, such as a private window; verify the mode picker shows "Bypass permissions" and `ps` shows the `claude` process with `--permission-mode=bypassPermissions`
- [x] 2.3 Click "Provision again" once more; verify both new tasks report no change and `/root/.claude/settings.json` on the workstation has no `permissions` key
