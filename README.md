# TreePulse — Disk Space & Directory Contribution Analyzer

A modular GUI utility that scans file and directory sizes into an interactive tree, calculates and maps each folder/file's percentage contribution to its parent folder, displays root folder usage against total disk capacity in a pie chart, and supports safe file/folder deletion with a two-step "make sure" confirmation prompt.

## Features
- **Hierarchical Tree & Parent Contribution Mapping**: Calculates exact byte sizes and percentage contributions (`pct_of_parent` and `pct_of_disk`) for every folder and file.
- **Root vs. Total Disk Usage Pie Chart**: When inspecting a root folder, plots top-level folders alongside *Other Disk Used* and *Free Disk Space*. When inspecting a subfolder, plots child contributions to that folder.
- **Two-Step Safe Deletion ("Make Sure" Prompt)**: Requires explicit confirmation before removing any file or directory, then automatically recalculates all parent and root percentages.
- **PEP8 Modular Python Architecture + Unit Tests**:
  - `src/scanner.py`: Core directory scanner, percentage calculator, and safe deletion engine.
  - `src/gui_app.py`: Native `tkinter` split-pane desktop GUI with treeview and pie chart canvas.
  - `src/logger.py`: Structured console audit logger.
  - `tests/test_scanner.py`: Automated `unittest` regression suite.
  - `.github/workflows/ci.yml`: GitHub Actions CI workflow.

## Running Locally
```bash
# Launch Desktop GUI
python3 -m src.gui_app

# Run Unit Tests
python3 -m unittest discover -s tests -p "test_*.py" -v
```
