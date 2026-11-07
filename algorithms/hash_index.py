"""Educational hash index: O(1) average equality lookup, no ordered range scan.
Used for algorithmic comparison; not claimed as OceanBase's native HASH index.
"""
class HashIndex:
    def __init__(self):
        self.buckets = {}
    def insert(self, key, value):
        self.buckets[key] = value
    def get(self, key):
        return self.buckets.get(key)
    def delete(self, key):
        return self.buckets.pop(key, None) is not None
    def __len__(self):
        return len(self.buckets)
