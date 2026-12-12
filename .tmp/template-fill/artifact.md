# Template Execution Contract

## Reference

- File: `C:/Users/王荣添/Desktop/课题申报表-2023140034731-王荣添.docx`
- SHA-256: `4602AE8CE3BFB50DD5D7FD33872833E4674D742261A8DFB30275CAAA90FB4A58`
- Render: `E:/agentProject/.tmp/template-source-render/source.pdf`, two pages rendered from a read-only Word session; page images are `page-1.png` and `page-2.png`.
- The required `render_docx.py` attempt failed because packaged LibreOffice `soffice.exe` is not installed. Word PDF export and bundled Poppler were used for visual evidence; Poppler emitted missing nameToUnicode mapping warnings, while both page PNGs were produced.

## Page and Typography System

- One portrait A4 section, 8.27 x 11.69 in; margins L/R 1.25 in, T 1.00 in, B 0.78 in.
- No distinct first-page header or footer. The page title is centered above one full-width bordered form table. The first page contains the form title, metadata rows, and the beginning of the large narrative cell. The second page continues that cell and ends with two side-by-side approval cells.
- Chinese type is Songti (`宋体`); the template uses direct formatting extensively. Narrative body is 12 pt with 18 pt automatic line spacing and justified alignment. Section labels and numbered paragraphs retain their original paragraph and run formatting. The main form title is centered and larger than body text. Metadata uses 12 pt Songti.
- The topic-name sample is yellow highlighted. This is treated as example-entry emphasis and will be cleared for the completed topic; all other template styling remains intact.

## Content Flow and Slots

1. The document title `郑州西亚斯学院毕业论文（设计）课题申报表` is preserve-only.
2. In the metadata table, the topic-name cell is editable. Topic source choices are editable check symbols; set `自选课题` checked and leave other source choices unchecked. Topic-type choice `工程实践` is already checked and remains so.
3. `指导教师` (`王艳华`) and `职称/学位` (`教授/硕士`) are preserve-only because the user did not ask to alter institutional information.
4. The large merged narrative cell contains the editable description prompt and four ordered sections: `一、选题背景` (one paragraph), `二、主要内容` (five numbered paragraphs), `三、预期成果` (four numbered paragraphs), and `四、表现形式` (four numbered paragraphs). Replace only paragraph text and preserve numbering, indents, and paragraph formatting.
5. The two final approval/signature/date cells are preserve-only and remain blank for the department and college.

## Package Preservation

The DOCX has 12 file parts. Only `word/document.xml` may change; all other package parts and relationships are preserve-only.

| Part | Bytes | SHA-256 |
| --- | ---: | --- |
| `[Content_Types].xml` | 1433 | `D47DA9184AB4E0B46DBA92700BCE38C2E13847DD7B8968A649F3F6A0D55AE139` |
| `_rels/.rels` | 737 | `514E1846381CB6BCFFF105A4B0A17D666CF0ED1F0C120BFF73B82226AB7ED977` |
| `docProps/app.xml` | 592 | `C89DB82043C3A2A622122D43EF1A333A7C6DBA9C16096EED9EBB1B463E1186DD` |
| `docProps/core.xml` | 604 | `0B9002AF5EF723FB92505BBC234525320C20F0475181A49EFA7F539A5479A0F3` |
| `docProps/custom.xml` | 922 | `2548FF8C1C7E7170A550DE41C6A6B2EC6AD95355BCF967D7EC7B93D9924D30B1` |
| `word/_rels/document.xml.rels` | 813 | `09D690DFE4089251401691FB640F55C70669587CA157904CF260C7D30F6DC92F` |
| `word/document.xml` | 51168 | `8B7E7A1ACCB000CEC3A01860507B184FD90ADDF830EF892D1DD84B4D20A9F43B` |
| `word/fontTable.xml` | 4597 | `EC0F552E92F1778D7235B42FADE467652889BD67BB94C0BD09A3E5C93BDD5C1A` |
| `word/numbering.xml` | 2911 | `9D45DD87767EC9D8B8B0A03A1D294BE2C4715464B19D7AD6CCDAA84D70D9EEC7` |
| `word/settings.xml` | 3671 | `B9ABD2BD476C2BB124E445516B2A5ADA4F4B521AD7BB7EACC0879CE36DBF605C` |
| `word/styles.xml` | 27484 | `0F886C1AC512908C4D72283DC9919FA7067B7015048A03EE9AC5A299A147421E` |
| `word/theme/theme1.xml` | 6436 | `2157EBAA401AF49C0C9B80AD88CCBAD4DBE486136A0B3F4BDDC77DE976340C33` |

## Fidelity Gates

- Save a new output DOCX; never overwrite the retained reference.
- Preserve section count, table layout, numbering, approvals, styles, theme, and every package part except `word/document.xml`.
- Re-render the output to PDF/PNG, inspect every page, and verify all topic-specific sample text is gone and the source hash is unchanged.
