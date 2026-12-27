# EPUB Note Tail

Move chapter footnotes in a Pandoc EPUB 3 to one final **Endnotes** page. Keep the chapters, number notes across the book, and add a return link for each reference. The page is included in the reading order and both EPUB navigation and the optional NCX table of contents. Based on [Pandoc issue #1259](https://github.com/jgm/pandoc/issues/1259). Independent Python tool.

## Run

Use Python 3.11+ with [lxml](https://lxml.de/) 6.x. Extract the release ZIP and run in that folder. If needed, install the dependency in your Python environment with `python -m pip install "lxml>=6,<7"`. Pandoc is only needed to generate examples and run the tests.

```sh
python note_tail.py before.epub my-book.epub
```

Open my-book.epub and follow the note in Evening. It should take you to note 2. Use ↩ to return. Compare with the supplied after.epub. Always choose a new output name. To uninstall, remove the extracted directory.

## Reproduce and test

```sh
pandoc example.md -o original.epub
python note_tail.py original.epub result.epub
python -B -m unittest -v
```

Tests generate temporary books with Pandoc. They check repeated chapter IDs, multiple references to a note, Chinese text, image bytes, links, navigation, reading order, protected files and overwrite refusal. Tested with Pandoc 3.14, Python 3.11 and lxml 6.1 on Windows.

## Scope

- For trusted, unencrypted Pandoc EPUB 3.0 files using EPUB/content.opf, EPUB/nav.xhtml and chapters in EPUB/text/. One standard footnotes section per affected chapter, with local, plain numbered references. Notes are numbered in spine and section order.
- No DRM, signatures, EPUB 2, nested note IDs, custom cross-chapter references, scripts or custom layouts. The tool does not repair unrelated links. Keep the original. Check your reader before distribution. Popup behavior varies. Uncompressed archive limit 256 MiB.
- No network access. No bundled third-party executable. [lxml](https://github.com/lxml/lxml/blob/master/LICENSE.txt) and [Pandoc](https://github.com/jgm/pandoc) are external dependencies. Source and original example content are MIT licensed.

## 中文说明

把 Pandoc 导出的 EPUB 3 各章脚注集中到独立的书末注释页 Endnotes，保留原分章。正文注号全书连续，点击注号前往注释，点击 ↩ 返回对应引用位置。多次引用同一条注释时会显示多个返回链接。

解压后用 Python 3.11 或更高版本运行上方命令，需要 lxml 6.x。将 before.epub 替换为自己的书，输出文件名必须尚未使用。打开示例第二章 Evening，点击注号 2，再点 ↩ 返回。只转换已有书籍时无需 Pandoc。程序离线运行，删除解压目录即可卸载。

适用于可信的标准 Pandoc EPUB 3.0 文件，解压后总量上限 256 MiB。不支持加密、签名、复杂嵌套脚注、跨章自定义引用或特殊排版。保留原书，并在实际阅读器中检查跳转和弹窗。
