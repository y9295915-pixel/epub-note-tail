import base64
import posixpath
import subprocess
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from note_tail import convert, parse, X, N, O, E, PAGE


class Tests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)
        self.src = self.dir/"原书.epub"
        self.out = self.dir/"out.epub"
        self.build("# Alpha\n\nHello^[中文注释]\n\n# Beta\n\nAgain^[Second]")

    def build(self, text):
        subprocess.run(["pandoc","-M","title=Test","-M","lang=en","-o",self.src],
                       input=text.encode(),cwd=self.dir,check=True)

    def rewrite(self, edits):
        with ZipFile(self.src) as z:
            files = {n:z.read(n) for n in z.namelist()}
        files.update(edits)
        with ZipFile(self.src,"w") as z:
            for n,b in files.items():
                z.writestr(n,b)

    def test_navigation(self):
        original = self.src.read_bytes()
        self.assertEqual(convert(self.src,self.out),2)
        self.assertEqual(self.src.read_bytes(),original)
        with ZipFile(self.out) as z:
            self.assertEqual(z.infolist()[0].compress_type,0)
            self.assertEqual(z.namelist()[0],"mimetype")
            opf = parse(z.read("EPUB/content.opf"))
            self.assertEqual(opf.find(O+"spine")[-1].get("idref"),"note-tail")
            self.assertEqual(opf.find(O+"manifest")[-1].get("href"),"text/"+PAGE)
            nav = parse(z.read("EPUB/nav.xhtml"))
            self.assertIn("text/"+PAGE,nav.xpath("//@href"))
            ncx = parse(z.read("EPUB/toc.ncx"))
            self.assertEqual(ncx.find(N+"navMap")[-1].find(N+"content").get("src"),"text/"+PAGE)
            page = parse(z.read("EPUB/text/"+PAGE))
            self.assertIn("中文注释","".join(page.itertext()))
            for i in (1,2):
                path = f"ch{i:03}.xhtml"
                ch = parse(z.read("EPUB/text/"+path))
                self.assertFalse(ch.findall(".//"+X+"aside"))
                link = ch.find(".//"+X+"a")
                self.assertEqual(link.get("href"),PAGE+f"#end-{i}")
                note = page.find(f'.//*[@id="end-{i}"]')
                self.assertEqual(note.get(E),"endnote")
                self.assertNotIn("role",note.attrib)
                self.assertEqual(note.find(".//"+X+"a").get("href"),path+"#"+link.get("id"))

    def test_multiple_references(self):
        name = "EPUB/text/ch001.xhtml"
        with ZipFile(self.src) as z:
            data = z.read(name)
        self.rewrite({name:data.replace(b"Hello",b'<a epub:type="noteref" href="#fn1">1</a> Hello')})
        convert(self.src,self.out)
        with ZipFile(self.out) as z:
            links = parse(z.read("EPUB/text/"+PAGE)).xpath('//*[@role="doc-backlink"]/@href')
            self.assertEqual(len(set(links)),3)
            self.assertIn("ch001.xhtml#return-1-1",links)

    def test_image(self):
        png = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")
        (self.dir/"dot.png").write_bytes(png)
        self.build("# Chapter\n\nSee^[Here ![dot](dot.png) and [chapter](#chapter)]")
        convert(self.src,self.out)
        with ZipFile(self.out) as z:
            page = parse(z.read("EPUB/text/"+PAGE))
            src = page.find(".//"+X+"img").get("src")
            self.assertEqual(z.read(posixpath.normpath("EPUB/text/"+src)),png)
            self.assertIn("ch001.xhtml#chapter",page.xpath("//@href"))

    def test_no_notes(self):
        self.build("# Chapter\n\nPlain")
        with self.assertRaises(ValueError):
            convert(self.src,self.out)
        self.assertFalse(self.out.exists())

    def test_protected(self):
        self.rewrite({"META-INF/encryption.xml":b"<x/>"})
        with self.assertRaises(ValueError):
            convert(self.src,self.out)
        self.assertFalse(self.out.exists())

    def test_overwrite(self):
        with self.assertRaises(FileExistsError):
            convert(self.src,self.src)
        convert(self.src,self.out)
        with self.assertRaises(ValueError):
            convert(self.out,self.dir/"twice.epub")


if __name__ == "__main__":
    unittest.main()
