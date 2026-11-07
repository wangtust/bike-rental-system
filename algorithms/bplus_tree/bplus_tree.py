"""Educational in-memory B+ tree with insert/search/delete/splitting/borrowing/merging.

order = maximum children per internal node; maximum leaf keys = order-1.
For readability keys are unique integers, values are arbitrary objects.
"""
from bisect import bisect_left, bisect_right
from dataclasses import dataclass, field
from math import ceil

@dataclass
class Node:
    leaf: bool
    keys: list[int] = field(default_factory=list)
    values: list[object] = field(default_factory=list)
    children: list['Node'] = field(default_factory=list)
    next: 'Node | None' = None

class BPlusTree:
    def __init__(self, order: int = 4):
        if order < 3:
            raise ValueError('order must be >= 3')
        self.order = order
        self.root = Node(leaf=True)

    @staticmethod
    def _min_key(node: Node) -> int:
        while not node.leaf:
            node = node.children[0]
        return node.keys[0]

    def _refresh(self, node: Node):
        if not node.leaf:
            node.keys = [self._min_key(child) for child in node.children[1:]]

    def _leaf(self, key: int) -> Node:
        node = self.root
        while not node.leaf:
            node = node.children[bisect_right(node.keys, key)]
        return node

    def get(self, key: int):
        leaf = self._leaf(key)
        i = bisect_left(leaf.keys, key)
        return leaf.values[i] if i < len(leaf.keys) and leaf.keys[i] == key else None

    def insert(self, key: int, value):
        right = self._insert(self.root, key, value)
        if right:
            self.root = Node(leaf=False, children=[self.root, right])
            self._refresh(self.root)

    def _insert(self, node: Node, key: int, value):
        if node.leaf:
            i = bisect_left(node.keys, key)
            if i < len(node.keys) and node.keys[i] == key:
                node.values[i] = value
                return None
            node.keys.insert(i, key)
            node.values.insert(i, value)
            if len(node.keys) <= self.order - 1: return None
            mid = (len(node.keys) + 1) // 2
            right = Node(True, keys=node.keys[mid:], values=node.values[mid:], next=node.next)
            node.keys, node.values, node.next = node.keys[:mid], node.values[:mid], right
            return right
        index = bisect_right(node.keys, key)
        right = self._insert(node.children[index], key, value)
        if right: node.children.insert(index + 1, right)
        self._refresh(node)
        if len(node.children) <= self.order: return None
        mid = (len(node.children) + 1) // 2
        sibling = Node(False, children=node.children[mid:])
        node.children = node.children[:mid]
        self._refresh(node)
        self._refresh(sibling)
        return sibling

    def delete(self, key: int) -> bool:
        removed = self._delete(self.root, key)
        if not self.root.leaf and len(self.root.children) == 1:
            self.root = self.root.children[0]
        return removed

    def _underflow(self, node: Node) -> bool:
        if node.leaf:
            return len(node.keys) < ceil((self.order - 1) / 2)
        return len(node.children) < ceil(self.order / 2)

    def _can_lend(self, node: Node) -> bool:
        if node.leaf:
            return len(node.keys) > ceil((self.order - 1) / 2)
        return len(node.children) > ceil(self.order / 2)

    def _delete(self, node: Node, key: int) -> bool:
        if node.leaf:
            i = bisect_left(node.keys, key)
            if i >= len(node.keys) or node.keys[i] != key: return False
            node.keys.pop(i)
            node.values.pop(i)
            return True
        i = bisect_right(node.keys, key)
        deleted = self._delete(node.children[i], key)
        if not deleted: return False
        child = node.children[i]
        if self._underflow(child):
            left = node.children[i-1] if i > 0 else None
            right = node.children[i+1] if i+1 < len(node.children) else None
            if left and self._can_lend(left):
                if child.leaf:
                    child.keys.insert(0, left.keys.pop())
                    child.values.insert(0, left.values.pop())
                else:
                    child.children.insert(0, left.children.pop())
                    self._refresh(left)
                    self._refresh(child)
            elif right and self._can_lend(right):
                if child.leaf:
                    child.keys.append(right.keys.pop(0))
                    child.values.append(right.values.pop(0))
                else:
                    child.children.append(right.children.pop(0))
                    self._refresh(right)
                    self._refresh(child)
            elif left:
                if child.leaf:
                    left.keys.extend(child.keys)
                    left.values.extend(child.values)
                    left.next = child.next
                else:
                    left.children.extend(child.children)
                    self._refresh(left)
                node.children.pop(i)
            elif right:
                if child.leaf:
                    child.keys.extend(right.keys)
                    child.values.extend(right.values)
                    child.next = right.next
                else:
                    child.children.extend(right.children)
                    self._refresh(child)
                node.children.pop(i+1)
        self._refresh(node)
        return True

    def range_query(self, low: int, high: int) -> list[tuple[int, object]]:
        node = self._leaf(low)
        results = []
        while node:
            for key, value in zip(node.keys, node.values):
                if key > high: return results
                if key >= low: results.append((key, value))
            node = node.next
        return results

    def check(self) -> bool:
        """Verify ordering, occupancies, parent separators and leaf chain."""
        leaves = []
        def walk(node, root=False):
            if node.leaf:
                assert node.keys == sorted(node.keys)
                assert len(node.keys) == len(node.values)
                if not root: assert ceil((self.order - 1) / 2) <= len(node.keys) <= self.order - 1
                leaves.append(node)
                return
            assert len(node.children) == len(node.keys) + 1
            if not root: assert ceil(self.order/2) <= len(node.children) <= self.order
            assert node.keys == [self._min_key(c) for c in node.children[1:]]
            for child in node.children: walk(child)
        walk(self.root, True)
        keys = [k for leaf in leaves for k in leaf.keys]
        assert keys == sorted(keys) and len(keys) == len(set(keys))
        assert all(leaves[i].next is leaves[i+1] for i in range(len(leaves)-1))
        assert not leaves or leaves[-1].next is None
        return True

if __name__ == '__main__':
    tree = BPlusTree(4)
    for x in [8,2,7,1,3,15,12,9,5,6,4,11,10,13,14]: tree.insert(x, str(x))
    print('查找 9:', tree.get(9))
    print('范围 4..10:', tree.range_query(4,10))
    for x in [1,8,9,4,12,15]: tree.delete(x)
    print('删除后:', tree.range_query(-100,100), '结构正确:', tree.check())
