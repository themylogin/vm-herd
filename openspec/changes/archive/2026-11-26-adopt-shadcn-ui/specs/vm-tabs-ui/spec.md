# Spec Delta

## MODIFIED Requirements

### Requirement: Rename by right-click
A right-click on a tab SHALL open a context menu with the item "Rename". Choosing "Rename" SHALL replace the label with a text field that holds the title. Enter or a focus loss SHALL save the text through `rename_vm`.

#### Scenario: Rename
- **WHEN** the user right-clicks a tab, chooses "Rename", types `build box` and presses Enter
- **THEN** the tab label is `build box`
- **AND** after a page reload the label is still `build box`

#### Scenario: Rename in another browser
- **GIVEN** the page is open in two browsers
- **WHEN** the user renames a tab in one browser
- **THEN** the other browser shows the new label without a reload
