"""Local version storage must never replace the source or a previous project."""
import json, tempfile, unittest
from pathlib import Path
from project_history import archive

class ArchiveTests(unittest.TestCase):
    def test_dedup_restore_and_safe_names(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)/'snapshots'
            project=Path(folder)/'sample.arkwork'
            def write(n):
                t=dict(name='../unsafe<test>|x',dataVersion=1,entries=[{}]*n)
                data=json.dumps(dict(arkArchitect=1,templateText=json.dumps(t))).encode()
                project.write_bytes(data)
                return data
            old=write(4)
            first,new=archive(project,root)
            self.assertTrue(new)
            self.assertTrue(first.resolve().is_relative_to(root))
            self.assertEqual((first,False),archive(project,root))
            fresh=write(5)
            second,new=archive(project,root)
            self.assertTrue(new)
            self.assertNotEqual(first,second)
            self.assertEqual(old,first.read_bytes())
            self.assertEqual(fresh,second.read_bytes())
            self.assertEqual(fresh,project.read_bytes())
            self.assertEqual(2,len(list(root.rglob('*.arkwork'))))

    def test_no_import_for_unknown_files(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)/'snapshots'
            for name in ['test.json','test.arkwork']:
                p=Path(folder)/name
                p.write_text('{}')
                with self.assertRaises(ValueError):archive(p,root)
            self.assertFalse(root.exists())

if __name__=='__main__':unittest.main()
