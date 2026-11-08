"""Integer-key hash index using separate chaining and load-factor resizing.

This teaching implementation is independent of OceanBase's storage engine.
"""
class HashIndex:
    def __init__(self, capacity=8):
        if capacity < 1 or capacity & (capacity - 1):
            raise ValueError('capacity must be a positive power of two')
        self.buckets = [[] for _ in range(capacity)]
        self.size = 0

    def _slot(self, key):
        if not isinstance(key, int):
            raise TypeError('integer keys required')
        return (key * 2654435761) % len(self.buckets)

    def insert(self, key, value):
        bucket = self.buckets[self._slot(key)]
        for i, (stored, _) in enumerate(bucket):
            if stored == key:
                bucket[i] = (key, value)
                return
        bucket.append((key, value))
        self.size += 1
        if self.size > len(self.buckets) * 0.75:
            old = self.buckets
            self.buckets = [[] for _ in range(len(old) * 2)]
            self.size = 0
            for chain in old:
                for stored, item in chain:
                    self.insert(stored, item)

    def get(self, key):
        for stored, value in self.buckets[self._slot(key)]:
            if stored == key:
                return value
        return None

    def delete(self, key):
        bucket = self.buckets[self._slot(key)]
        for i, (stored, _) in enumerate(bucket):
            if stored == key:
                bucket.pop(i)
                self.size -= 1
                return True
        return False

    def __len__(self):
        return self.size
