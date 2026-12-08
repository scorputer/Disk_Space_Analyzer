"""Directory tree scanner, contribution calculator, and safe deletion engine.

This module scans a target directory into a hierarchical tree of `TreeNode`
objects, calculates each node's percentage contribution to its immediate
parent folder (and to total disk usage when inspecting a root folder), and
supports safe deletion with explicit confirmation callbacks.
"""

from dataclasses import dataclass, field
import os
import shutil
from typing import Callable, List, Optional, Tuple

from src.logger import get_logger

logger = get_logger(__name__)


@dataclass
class TreeNode:
    """Represents a single file or directory inside the scanned filesystem tree."""

    name: str
    path: str
    is_dir: bool
    size_bytes: int = 0
    pct_of_parent: float = 0.0
    pct_of_disk: float = 0.0
    children: List["TreeNode"] = field(default_factory=list)
    parent: Optional["TreeNode"] = field(default=None, repr=False)

    @property
    def file_count(self) -> int:
        """Return total number of files contained within this node."""
        if not self.is_dir:
            return 1
        return sum(child.file_count for child in self.children)

    @property
    def dir_count(self) -> int:
        """Return total number of subdirectories contained within this node."""
        if not self.is_dir:
            return 0
        return sum(1 + child.dir_count for child in self.children if child.is_dir)


def format_size(size_bytes: int) -> str:
    """Convert raw byte count into a human-readable unit string (B, KB, MB, GB, TB)."""
    if size_bytes <= 0:
        return "0 B"
    units = ["B", "KB", "MB", "GB", "TB"]
    value = float(size_bytes)
    unit_index = 0
    while value >= 1024.0 and unit_index < len(units) - 1:
        value /= 1024.0
        unit_index += 1
    if unit_index == 0:
        return f"{int(value)} B"
    return f"{value:.1f} {units[unit_index]}"


def get_disk_usage_for_path(target_path: str) -> Tuple[int, int, int]:
    """Return (total_bytes, used_bytes, free_bytes) for the volume hosting target_path."""
    usage = shutil.disk_usage(os.path.abspath(target_path))
    return usage.total, usage.used, usage.free


def scan_directory_tree(target_path: str, total_disk_bytes: Optional[int] = None) -> TreeNode:
    """Recursively scan `target_path` and compute parent/disk percentage contributions."""
    abs_path = os.path.abspath(target_path)
    if not os.path.exists(abs_path):
        raise FileNotFoundError(f"Target path does not exist: {abs_path}")

    if total_disk_bytes is None:
        total_disk_bytes, _, _ = get_disk_usage_for_path(abs_path)

    root_node = _build_node_recursive(abs_path, parent=None)
    recalculate_contributions(root_node, total_disk_bytes=total_disk_bytes)
    logger.info(
        "Scanned '%s': %s across %d files and %d directories.",
        abs_path,
        format_size(root_node.size_bytes),
        root_node.file_count,
        root_node.dir_count,
    )
    return root_node


def _build_node_recursive(current_path: str, parent: Optional[TreeNode]) -> TreeNode:
    """Internal helper that builds the TreeNode hierarchy bottom-up."""
    base_name = os.path.basename(current_path) or current_path
    is_directory = os.path.isdir(current_path) and not os.path.islink(current_path)

    if not is_directory:
        try:
            file_size = os.path.getsize(current_path)
        except OSError:
            file_size = 0
        return TreeNode(
            name=base_name,
            path=current_path,
            is_dir=False,
            size_bytes=file_size,
            parent=parent,
        )

    node = TreeNode(name=base_name, path=current_path, is_dir=True, parent=parent)
    total_size = 0
    try:
        with os.scandir(current_path) as entries:
            for entry in entries:
                if entry.is_symlink():
                    continue
                child_node = _build_node_recursive(entry.path, parent=node)
                node.children.append(child_node)
                total_size += child_node.size_bytes
    except PermissionError:
        logger.warning("Permission denied while scanning: %s", current_path)

    # Sort children largest-first for immediate visual clarity
    node.children.sort(key=lambda item: item.size_bytes, reverse=True)
    node.size_bytes = total_size
    return node


def recalculate_contributions(root_node: TreeNode, total_disk_bytes: int) -> None:
    """Recalculate size_bytes, pct_of_parent, and pct_of_disk across the entire tree."""

    def _refresh_sizes(node: TreeNode) -> int:
        if not node.is_dir:
            return node.size_bytes
        node.size_bytes = sum(_refresh_sizes(child) for child in node.children)
        node.children.sort(key=lambda item: item.size_bytes, reverse=True)
        return node.size_bytes

    _refresh_sizes(root_node)

    def _assign_percentages(node: TreeNode) -> None:
        node.pct_of_disk = (
            (node.size_bytes / total_disk_bytes) * 100.0 if total_disk_bytes > 0 else 0.0
        )
        if node.parent is None:
            # Root folder maps its contribution against total disk capacity
            node.pct_of_parent = node.pct_of_disk
        else:
            parent_size = node.parent.size_bytes
            node.pct_of_parent = (
                (node.size_bytes / parent_size) * 100.0 if parent_size > 0 else 0.0
            )
        for child in node.children:
            _assign_percentages(child)

    _assign_percentages(root_node)


def compute_root_disk_slices(
    root_node: TreeNode, total_disk_bytes: int, used_disk_bytes: int
) -> List[Tuple[str, int, float]]:
    """Return pie chart slices comparing root folder children against total disk usage.

    Each tuple is (label, size_bytes, pct_of_total_disk).
    """
    slices: List[Tuple[str, int, float]] = []
    for child in root_node.children:
        pct = (child.size_bytes / total_disk_bytes) * 100.0 if total_disk_bytes > 0 else 0.0
        slices.append((child.name, child.size_bytes, pct))

    other_used = max(0, used_disk_bytes - root_node.size_bytes)
    free_bytes = max(0, total_disk_bytes - max(used_disk_bytes, root_node.size_bytes))

    if other_used > 0:
        slices.append(
            (
                "Other Disk Used (Outside Root)",
                other_used,
                (other_used / total_disk_bytes) * 100.0 if total_disk_bytes > 0 else 0.0,
            )
        )
    if free_bytes > 0:
        slices.append(
            (
                "Free Disk Space",
                free_bytes,
                (free_bytes / total_disk_bytes) * 100.0 if total_disk_bytes > 0 else 0.0,
            )
        )
    return slices


def delete_node_with_confirmation(
    target_node: TreeNode,
    root_node: TreeNode,
    total_disk_bytes: int,
    confirm_callback: Callable[[TreeNode], bool],
) -> bool:
    """Delete a file or directory from disk and tree ONLY if `confirm_callback` returns True.

    Raises ValueError if attempting to delete the root node directly.
    """
    if target_node.parent is None or target_node is root_node:
        raise ValueError("Cannot delete the root folder directly.")

    # Prompt user to 'make sure' before executing deletion
    if not confirm_callback(target_node):
        logger.info("Deletion cancelled by user for: %s", target_node.path)
        return False

    if os.path.exists(target_node.path):
        if target_node.is_dir:
            shutil.rmtree(target_node.path)
        else:
            os.remove(target_node.path)

    parent = target_node.parent
    parent.children = [ch for ch in parent.children if ch is not target_node]
    recalculate_contributions(root_node, total_disk_bytes=total_disk_bytes)

    logger.info(
        "Deleted '%s' (%s) and updated parent folder '%s'.",
        target_node.path,
        format_size(target_node.size_bytes),
        parent.name,
    )
    return True
