"""Tkinter Desktop GUI for the TreePulse Disk Space & Directory Analyzer.

Provides a native desktop split-pane interface:
- Left pane: Hierarchical `ttk.Treeview` showing file/folder names, sizes,
  % of Parent Folder, and % of Total Disk.
- Right pane: Interactive Canvas Pie Chart showing either Root Folder vs.
  Total Disk Usage (when root is selected) or child percentage contributions
  to the selected folder.
- Safe Delete button with a two-step 'Make Sure' confirmation dialog.
"""

import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Dict, Optional

from src.logger import get_logger
from src.scanner import (
    TreeNode,
    compute_root_disk_slices,
    delete_node_with_confirmation,
    format_size,
    get_disk_usage_for_path,
    scan_directory_tree,
)

logger = get_logger(__name__)

PALETTE = [
    "#6366f1",
    "#10b981",
    "#f59e0b",
    "#ec4899",
    "#06b6d4",
    "#8b5cf6",
    "#f97316",
    "#14b8a6",
]


class DiskAnalyzerGUI:
    """Main Tkinter desktop application window."""

    def __init__(self, master: tk.Tk, initial_path: Optional[str] = None) -> None:
        self.master = master
        self.master.title("TreePulse — Disk Space & Directory Contribution Analyzer")
        self.master.geometry("1180x720")
        self.master.configure(bg="#0f172a")

        self.root_node: Optional[TreeNode] = None
        self.node_lookup: Dict[str, TreeNode] = {}
        self.total_disk_bytes: int = 0
        self.used_disk_bytes: int = 0
        self.free_disk_bytes: int = 0

        self._build_layout()
        target = initial_path or os.getcwd()
        self.load_directory(target)

    def _build_layout(self) -> None:
        """Create top toolbar, split paned window, treeview, and pie chart canvas."""
        toolbar = tk.Frame(self.master, bg="#1e293b", padx=12, pady=8)
        toolbar.pack(fill=tk.X)

        btn_open = tk.Button(
            toolbar,
            text="Select Root Folder...",
            command=self._choose_directory,
            bg="#4f46e5",
            fg="white",
            relief=tk.FLAT,
            padx=10,
            pady=4,
        )
        btn_open.pack(side=tk.LEFT, padx=(0, 8))

        self.btn_delete = tk.Button(
            toolbar,
            text="Delete Selected (Prompt to Make Sure)",
            command=self._prompt_delete_selected,
            bg="#e11d48",
            fg="white",
            relief=tk.FLAT,
            padx=10,
            pady=4,
        )
        self.btn_delete.pack(side=tk.LEFT, padx=(0, 12))

        self.lbl_disk_summary = tk.Label(
            toolbar,
            text="Disk Usage: --",
            bg="#1e293b",
            fg="#e2e8f0",
            font=("Segoe UI", 10, "bold"),
        )
        self.lbl_disk_summary.pack(side=tk.RIGHT)

        paned = tk.PanedWindow(self.master, orient=tk.HORIZONTAL, bg="#0f172a", sashwidth=6)
        paned.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Left Panel: Treeview
        left_frame = tk.Frame(paned, bg="#0f172a")
        paned.add(left_frame, width=650)

        columns = ("size", "pct_parent", "pct_disk")
        self.tree = ttk.Treeview(left_frame, columns=columns, selectmode="browse")
        self.tree.heading("#0", text="Directory / File Hierarchy", anchor=tk.W)
        self.tree.heading("size", text="Size", anchor=tk.E)
        self.tree.heading("pct_parent", text="% of Parent Folder", anchor=tk.E)
        self.tree.heading("pct_disk", text="% of Total Disk", anchor=tk.E)

        self.tree.column("#0", width=320)
        self.tree.column("size", width=100, anchor=tk.E)
        self.tree.column("pct_parent", width=120, anchor=tk.E)
        self.tree.column("pct_disk", width=110, anchor=tk.E)

        scrollbar = ttk.Scrollbar(left_frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.tree.bind("<<TreeviewSelect>>", self._on_tree_select)

        # Right Panel: Pie Chart Canvas & Legend
        right_frame = tk.Frame(paned, bg="#1e293b", padx=12, pady=12)
        paned.add(right_frame, width=480)

        self.lbl_chart_title = tk.Label(
            right_frame,
            text="Root Folder vs. Total Disk Usage",
            bg="#1e293b",
            fg="#f8fafc",
            font=("Segoe UI", 11, "bold"),
        )
        self.lbl_chart_title.pack(anchor=tk.W)

        self.lbl_chart_subtitle = tk.Label(
            right_frame,
            text="",
            bg="#1e293b",
            fg="#94a3b8",
            font=("Segoe UI", 9),
        )
        self.lbl_chart_subtitle.pack(anchor=tk.W, pady=(2, 8))

        self.canvas = tk.Canvas(
            right_frame, width=380, height=300, bg="#0f172a", highlightthickness=0
        )
        self.canvas.pack(fill=tk.BOTH, expand=False, pady=6)

        self.legend_box = tk.Listbox(
            right_frame,
            bg="#0f172a",
            fg="#e2e8f0",
            font=("Consolas", 9),
            relief=tk.FLAT,
            height=12,
        )
        self.legend_box.pack(fill=tk.BOTH, expand=True, pady=(6, 0))

    def _choose_directory(self) -> None:
        chosen = filedialog.askdirectory(title="Select Root Folder to Analyze")
        if chosen:
            self.load_directory(chosen)

    def load_directory(self, target_path: str) -> None:
        """Scan `target_path` and populate the tree and root pie chart."""
        self.total_disk_bytes, self.used_disk_bytes, self.free_disk_bytes = (
            get_disk_usage_for_path(target_path)
        )
        self.root_node = scan_directory_tree(target_path, self.total_disk_bytes)
        self._refresh_ui()

    def _refresh_ui(self) -> None:
        if not self.root_node:
            return
        used_pct = (
            (self.used_disk_bytes / self.total_disk_bytes) * 100.0
            if self.total_disk_bytes > 0
            else 0.0
        )
        self.lbl_disk_summary.config(
            text=(
                f"Disk Used: {format_size(self.used_disk_bytes)} / "
                f"{format_size(self.total_disk_bytes)} ({used_pct:.1f}%)"
            )
        )

        self.tree.delete(*self.tree.get_children())
        self.node_lookup.clear()

        root_iid = self._insert_tree_node("", self.root_node, is_root=True)
        self.tree.item(root_iid, open=True)
        self.tree.selection_set(root_iid)
        self._render_pie_for_node(self.root_node)

    def _insert_tree_node(
        self, parent_iid: str, node: TreeNode, is_root: bool = False
    ) -> str:
        pct_parent_str = (
            f"{node.pct_of_parent:.1f}% (of Disk)"
            if is_root
            else f"{node.pct_of_parent:.1f}%"
        )
        iid = self.tree.insert(
            parent_iid,
            tk.END,
            text=node.name,
            values=(
                format_size(node.size_bytes),
                pct_parent_str,
                f"{node.pct_of_disk:.1f}%",
            ),
        )
        self.node_lookup[iid] = node
        for child in node.children:
            self._insert_tree_node(iid, child, is_root=False)
        return iid

    def _on_tree_select(self, _event: object) -> None:
        selection = self.tree.selection()
        if not selection:
            return
        node = self.node_lookup.get(selection[0])
        if node:
            self._render_pie_for_node(node)

    def _render_pie_for_node(self, node: TreeNode) -> None:
        """Draw the pie chart for either Root (vs Total Disk) or a subfolder."""
        self.canvas.delete("all")
        self.legend_box.delete(0, tk.END)

        if node.parent is None:
            self.lbl_chart_title.config(
                text=f"Root '{node.name}' vs. Total Disk Usage (Pie Chart)"
            )
            self.lbl_chart_subtitle.config(
                text=f"Root Size: {format_size(node.size_bytes)} of {format_size(self.total_disk_bytes)} Total Disk"
            )
            slices = compute_root_disk_slices(
                node, self.total_disk_bytes, self.used_disk_bytes
            )
            denom = self.total_disk_bytes
        else:
            target = node if node.is_dir else node.parent
            self.lbl_chart_title.config(
                text=f"Subfolder Contributions: '{target.name}'"
            )
            self.lbl_chart_subtitle.config(
                text=f"Total Folder Size: {format_size(target.size_bytes)} ({target.pct_of_parent:.1f}% of parent)"
            )
            slices = [
                (ch.name, ch.size_bytes, ch.pct_of_parent) for ch in target.children
            ]
            denom = target.size_bytes

        start_angle = 0.0
        bbox = (60, 20, 320, 280)
        for idx, (label, size_b, pct) in enumerate(slices):
            color = PALETTE[idx % len(PALETTE)]
            if "Free Disk" in label:
                color = "#334155"
            elif "Other Disk" in label:
                color = "#475569"

            extent = (size_b / denom) * 360.0 if denom > 0 else 0.0
            if extent > 0.2:
                self.canvas.create_arc(
                    bbox,
                    start=start_angle,
                    extent=extent,
                    fill=color,
                    outline="#0f172a",
                    width=2,
                )
                start_angle += extent

            self.legend_box.insert(
                tk.END, f"[{pct:5.1f}%] {format_size(size_b):>9}  {label}"
            )

    def _prompt_delete_selected(self) -> None:
        selection = self.tree.selection()
        if not selection or not self.root_node:
            return
        node = self.node_lookup.get(selection[0])
        if not node:
            return
        if node.parent is None:
            messagebox.showwarning(
                "Root Protected", "Cannot delete the root folder directly."
            )
            return

        def ask_user_to_make_sure(target: TreeNode) -> bool:
            kind = "Folder" if target.is_dir else "File"
            first_confirm = messagebox.askyesno(
                f"Delete {kind}?",
                f"Do you want to delete {kind.lower()} '{target.name}'?\n\n"
                f"Path: {target.path}\n"
                f"Size: {format_size(target.size_bytes)} "
                f"({target.pct_of_parent:.1f}% of {target.parent.name})",
            )
            if not first_confirm:
                return False
            # Second explicit 'make sure' prompt as requested
            return messagebox.askyesno(
                "Make Sure — Permanent Deletion",
                f"Are you 100% sure you want to permanently delete '{target.name}'?\n\n"
                "This action cannot be undone on disk.",
                icon="warning",
            )

        deleted = delete_node_with_confirmation(
            node,
            self.root_node,
            self.total_disk_bytes,
            confirm_callback=ask_user_to_make_sure,
        )
        if deleted:
            self.used_disk_bytes = max(0, self.used_disk_bytes - node.size_bytes)
            self.free_disk_bytes += node.size_bytes
            self._refresh_ui()


def main() -> None:
    """Launch the TreePulse Tkinter desktop GUI."""
    root = tk.Tk()
    DiskAnalyzerGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
