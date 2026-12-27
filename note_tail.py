"""Collect Pandoc EPUB 3 chapter notes into one final reading-order page."""
import argparse
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from zipfile import ZipFile, BadZipFile, ZIP_DEFLATED
from lxml import etree as xml

X = "{http://www.w3.org/1999/xhtml}"
E = "{http://www.idpf.org/2007/ops}type"
O = "{http://www.idpf.org/2007/opf}"
N = "{http://www.daisy.org/z3986/2005/ncx/}"
PAGE = "note-tail.xhtml"
TITLE = "Endnotes"


def parse(raw):
    root = xml.fromstring(raw, xml.XMLParser(resolve_entities=False, no_network=True))
    dtd = root.getroottree().docinfo.internalDTD
    if dtd is not None and dtd.entities():
        raise ValueError("Unsupported XML entities")
    return root


def one(nodes):
    if len(nodes) != 1:
        raise ValueError("Expected one matching Pandoc element")
    return nodes[0]


def convert(src, dest):
    with ZipFile(src) as book:
        names = book.namelist()
        if (len(set(names)) != len(names) or names[0:1] != ["mimetype"]
                or sum(i.file_size for i in book.infolist()) > 256*1024**2
                or book.read("mimetype") != b"application/epub+zip"
                or {"META-INF/encryption.xml","META-INF/signatures.xml","EPUB/text/"+PAGE} & set(names)):
            raise ValueError("Invalid, protected, oversized or previously converted EPUB")
        opf = parse(book.read("EPUB/content.opf"))
        if opf.get("version") != "3.0" or opf.xpath('//*[@id="note-tail"]'):
            raise ValueError("Expected a Pandoc EPUB 3 without note-tail IDs")
        manifest = opf.find(O+"manifest")
        spine = opf.find(O+"spine")
        items = {i.get("id"):i for i in manifest}
        changed = {"EPUB/content.opf":opf}
        count = 0
        page = None
        props = set()
        for ref in list(spine):
            item = items[ref.get("idref")]
            path = item.get("href")
            doc = parse(book.read("EPUB/"+path))
            sections = doc.findall('.//'+X+'section[@'+E+'="footnotes"]')
            if not sections:
                continue
            if not path.startswith("text/") or path.count("/") != 1:
                raise ValueError("Expected notes in EPUB/text/")
            section = one(sections)
            notes = section.findall(X+"aside")
            if (not notes or len({n.get("id") for n in notes}) != len(notes)
                    or any(el.tag not in (X+"hr",X+"aside") for el in section)):
                raise ValueError("Unsupported footnote structure")
            if page is None:
                page = deepcopy(doc)
                page.find(X+"head/"+X+"title").text = TITLE
                body = page.find(X+"body")
                body.clear()
                body.set(E,"backmatter")
                xml.SubElement(body,X+"h1").text = TITLE
            props.update(set(item.get("properties","").split()) & {"mathml","svg","remote-resources"})
            anchors = [a for a in doc.iter(X+"a") if section not in a.iterancestors()]
            for note in notes:
                old = note.get("id")
                if not old or note.get(E) != "footnote" or note.xpath('.//*[@id]'):
                    raise ValueError("Unsupported footnote or nested identifier")
                links = [a for a in anchors if a.get("href") == "#"+old]
                if not links or any(a.get(E)!="noteref" or len(a) for a in links):
                    raise ValueError("Missing or complex note reference")
                count += 1
                uid = "end-"+str(count)
                note.set("id",uid)
                note.set(E,"endnote")
                note.set("role","doc-endnote")
                for a in note.iter(X+"a"):
                    if a.get("href","").startswith("#"):
                        a.set("href",path[5:]+a.get("href"))
                label = xml.Element(X+"p")
                label.text = str(count)+". "
                note.insert(0,label)
                for index,a in enumerate(links,1):
                    anchor = a.get("id") or f"return-{count}-{index}"
                    a.set("id",anchor)
                    a.set("href",PAGE+"#"+uid)
                    a.text = str(count)
                    back = xml.SubElement(label,X+"a",href=path[5:]+"#"+anchor,role="doc-backlink")
                    back.text = "↩" if len(links)==1 else "↩"+str(index)
                    back.tail = " "
                body.append(note)
            section.getparent().remove(section)
            if any(a.get(E)=="noteref" and not a.get("href","").startswith(PAGE+"#") for a in anchors):
                raise ValueError("Unresolved chapter reference")
            ids = doc.xpath('//@id')
            if len(ids)!=len(set(ids)):
                raise ValueError("Duplicate chapter IDs")
            changed["EPUB/"+path] = doc
        if not count:
            raise ValueError("No Pandoc EPUB 3 footnotes found")
        target = "text/"+PAGE
        changed["EPUB/"+target] = page
        entry = xml.SubElement(manifest,O+"item",id="note-tail",href=target)
        entry.set("media-type","application/xhtml+xml")
        if props:
            entry.set("properties"," ".join(sorted(props)))
        xml.SubElement(spine,O+"itemref",idref="note-tail")
        modified = one(opf.xpath('//*[@property="dcterms:modified"]'))
        modified.text = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        nav = parse(book.read("EPUB/nav.xhtml"))
        toc = one(nav.findall('.//'+X+'nav[@'+E+'="toc"]/'+X+'ol'))
        xml.SubElement(xml.SubElement(toc,X+"li"),X+"a",href=target).text = TITLE
        changed["EPUB/nav.xhtml"] = nav
        if "EPUB/toc.ncx" in names:
            ncx = parse(book.read("EPUB/toc.ncx"))
            node = xml.SubElement(ncx.find(N+"navMap"),N+"navPoint",id="note-tail")
            xml.SubElement(xml.SubElement(node,N+"navLabel"),N+"text").text = TITLE
            xml.SubElement(node,N+"content",src=target)
            changed["EPUB/toc.ncx"] = ncx
        if book.testzip() is not None:
            raise ValueError("Corrupt EPUB archive")
        with ZipFile(dest,"x") as out:
            for name in names+["EPUB/"+target]:
                raw = (xml.tostring(changed[name],encoding="UTF-8",xml_declaration=True)
                       if name in changed else book.read(name))
                out.writestr(name,raw,compress_type=0 if name=="mimetype" else ZIP_DEFLATED)
        return count


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input",type=Path)
    p.add_argument("output",type=Path,help="new EPUB file")
    args = p.parse_args()
    try:
        print(convert(args.input,args.output),"notes moved")
    except (BadZipFile, OSError, ValueError, KeyError, AttributeError, xml.XMLSyntaxError) as err:
        p.error(str(err))
