# Layer — Competitor Analysis

## Direct competitors

### Splice
- **What it does:** cloud backup + sample marketplace for DAW projects
- **Version control approach:** file-level snapshots, no semantic understanding of changes
- **Gap:** diffs show "file changed", not "tempo changed from 128 to 134" or "added 3 MIDI clips to track Bass"
- **Business model:** subscription ($7.99/mo) bundled with sample pack access — version control is a secondary feature
- **Why Layer wins here:** Splice's VC is a backup tool, not a collaboration tool. No diff view, no contribution ledger, no concept of "who changed what"

### Audiomovers / Audiocom
- **What it does:** real-time audio streaming and DAW session sharing
- **Gap:** synchronous collaboration (like a Zoom call), not async version control. No history, no rollback
- **Why Layer wins here:** entirely different use case. Audiomovers is for live sessions; Layer is for async production workflows

### Git + Git LFS (DIY)
- **What it does:** what some technical producers already do
- **Gap:** `.als` files are binary from Git's perspective even though they're XML under gzip. No semantic diff. Git LFS costs money and doesn't solve the diff problem. Requires CLI proficiency most producers don't have
- **Why Layer wins here:** Layer is Git's model applied correctly to `.als` files — with a UI, semantic diffs, and no CLI required

## Adjacent tools

### Notion / Linear (project management)
- Producers use these for release planning, not session version control
- Layer is not a replacement; could integrate (e.g., link a version to a Notion brief)

### Dropbox / Google Drive
- File backup, not version control
- No diff, no rollback to a specific creative state, no contribution tracking

## Market positioning

Layer is not trying to be Splice. Splice is a sample marketplace that happens to do backups. Layer is version control for serious production workflows — the tool that serious producers and their engineers reach for when a project gets complex, collaborative, or commercial.

Target user: professional or semi-professional producer who collaborates regularly, charges for their work, and has been burned by losing a session or having a "which version is real" argument with a collaborator.
