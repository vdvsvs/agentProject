# Template Fidelity Contract

## Reference and source

- Design reference: `C:\Users\王荣添\Desktop\论文\2.开题报告-王荣添-草稿.docx`
- Reference SHA-256: `C2AF352EF02AB9BAD1030F5D86539EBE8AA70BA004A9F9C4FB9CB1C14AA9C38B`
- Reference render: Word PDF export and PNGs in `%TEMP%\codex_proposal_qa_20261124`; five pages inspected at 125 DPI.
- Working content source: `C:\Users\王荣添\Desktop\论文\开题报告-王荣添-2023140034731-审阅稿.docx`
- Working-source SHA-256: `B98365B579ED90926D7A779601CD18CC69EA9091F73D1ED1B0BA15A7D9C97BB9`
- Working source renders to seven pages and matches the reference's A4 portrait geometry, single section, one bordered content table, and 12 pt body typography.

## Page and typography system

- A4 portrait: 595.3 x 841.9 pt; one section.
- Margins: top 72 pt, bottom 44.9 pt, left and right 90 pt.
- Main content uses one bordered table spanning the writing area; it flows across pages. No visible header or footer content.
- Title: 黑体, 18 pt, centered, regular weight.
- Body and subsection text: 宋体, 12 pt; body paragraphs use 18 pt line spacing with 0 pt before and after. Top-level headings are bold.
- Reference entries: Times New Roman for Latin text, 12 pt, regular weight, left aligned, using the existing reference paragraph formatting.

## Content flow and edit slots

The source contains the school title and student metadata, followed by ten report sections, the reference list, and a teacher signature/date line. Keep the filed title, student name, number, major, adviser, task-book schedule, scope, and signature area from the reviewed source. The unverified class and adviser credentials remain blank.

Edit only the literature-review paragraphs corresponding to source paragraphs 43, 45, 48, and 49, using the already reviewed additions in the current new draft. Correct the spelling in reference [8]. Add references [9] through [12] as four separate paragraphs after [8]. Do not alter the report's table, section geometry, typography, numbering, or other package content.

## Package preservation and fidelity gate

The reference DOCX contains one section and one table. Its package includes the main document, styles, settings, theme, font table and embedded fonts, relationships, content types, and document properties. The working source has the same non-document package parts and sizes as the reference; only `word/document.xml` differs in content and size.

The final must retain all working-source package parts byte-for-byte except the intentional edit to `word/document.xml`. Verify the source hashes are unchanged, compare all package-part hashes, confirm the reference list contains exactly one paragraph for each item [1]–[12], and render the final DOCX to PDF/PNG with Word. Inspect every final page for wrapping, pagination, table borders, and signature placement.
