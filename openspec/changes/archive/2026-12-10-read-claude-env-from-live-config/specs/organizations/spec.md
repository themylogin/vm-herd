## REMOVED Requirements

### Requirement: Stored claude environment
**Reason**: Only the provision run read the stored copy. The run now reads `claude_env` from `config.yaml` at its start, so the copy only forced a restart and kept the values in one more place.
**Migration**: A migration drops the `claude_env` column. `config.yaml` keeps the values, so no data is lost.
