# Tasks

## 1. Playbook

- [x] 1.1 In `ansible/playbook.yml`, add `'env': claude_extra_env` to the content of the managed settings task; verify with a localhost probe that renders the expression for `{}` and `{"ANTHROPIC_MODEL": "x"}` and prints both keys
- [x] 1.2 In `ansible/codeg-vars.yml`, rename `claude_base_env` back to `claude_env` and remove the `combine` line; remove `claude_extra_env: {}` from `ansible/control-codeg.yml`; verify with `ansible-playbook --syntax-check` on both playbooks and a probe that `claude_env` holds the four fixed variables when the run passes `claude_extra_env`

## 2. Documentation

- [x] 2.1 Update `README.md`: the provisioning paragraph names the managed settings `env` as the place of `claude_env`, and the `claude_env` paragraph states that it beats the shared `~/.claude/settings.json` and the model picker, and that codeg features do not see it; verify that no README text says that `claude_env` goes into the codeg agent env

## 3. Integration

- [x] 3.1 Rebuild the `check` image and run the `check` profile; verify ruff, format, mypy and pytest pass
- [x] 3.2 On a live VM, set one key in the `env` of the shared `~/.claude/settings.json` and another value for it in `claude_env`, click "Provision again", and verify that a new chat sees the `claude_env` value, the codeg agent settings show the four fixed variables only, and `/etc/claude-code/managed-settings.json` holds the key
