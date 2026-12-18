# VoltSense dataset storage

Keep original downloads under `raw/` and never edit them in place. Store dataset manifests, source URLs, versions, checksums, units, chemistry, attribution and license-review notes under `manifests/`. Store normalized one-row-per-cell-cycle CSV files under `processed/`.

The Batch 3 trainer reads normalized cycle summaries; it does **not** claim to parse every vendor/research dataset format. Source-specific adapters will be added only after the actual downloaded file structure and units have been inspected.

Do not commit raw downloads or processed training files to Git. Use Git LFS or an external data store only if a future project requirement justifies it. Keep small manifests and reproducible preprocessing code in Git.
