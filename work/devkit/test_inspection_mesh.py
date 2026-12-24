"""Mesh displays use inverse transforms, with no edits to the observed actor."""
import base64
import struct
import unittest

if __package__:
    from . import inspection_mesh as im
else:
    import inspection_mesh as im


class Display(unittest.TestCase):
    def test_base_relative_bake_is_removed_once(self):
        # Local vertices (0,0,0), (1,0,0), (0,2,0), rotated 90 degrees with mirror.
        raw = b'\0'*8 + struct.pack('<9f3I',10,20,30, 10,18,30, 4,20,30, 0,2,1)
        meta = dict(offset=8,vertices=3,indices=3,groups=[[0,3,0]],
                    relative=[[10,20,30],[0,90,0],[-2,3,1]])
        bounds, n, xyz, idx, groups = im.prepare(raw,meta,False)
        self.assertEqual(n,3)
        self.assertEqual(bounds,[0,0,0,1,2,0])
        self.assertEqual(struct.unpack('<9H',base64.b64decode(xyz)),(0,0,0,65535,0,0,0,65535,0))
        self.assertEqual(struct.unpack('<3H',base64.b64decode(idx)),(0,1,2))
        self.assertEqual(groups,meta['groups'])

    def test_bad_mesh_index_is_not_a_fallback_geometry(self):
        raw = b'\0'*30+struct.pack('<3H',0,2,3)+b'\0'*9
        meta = dict(vertices=3,indices=3,bounds=[0,0,0,1,2,0],groups=[[0,3,0]])
        with self.assertRaises(ValueError):
            im.prepare(raw,meta,True)
        with self.assertRaises(ValueError):
            im.prepare(raw[:32],meta,True)
        emit = im.prepare(raw[:34]+b'\x01\0'+raw[36:],meta,True)
        self.assertEqual(struct.unpack('<3H',base64.b64decode(emit[3])),(0,2,1))
