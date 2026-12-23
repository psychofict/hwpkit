---
description: >-
  hwpkit reads, edits and extracts text from Korean HWP and HWPX (Hancom Office / 한글) files in pure Python. No Hancom install, no Windows, no COM automation.
hide:
  - navigation
  - toc
---

<!-- The home page is built from HTML blocks styled by docs/stylesheets/hwpkit.css.
     A literal <h1>, not "# ...": the toc extension would append a permalink pilcrow to a
     Markdown heading. Material only adds its own H1 when the page has none.
     The FAQ further down stays as <details class="faq-item question"> entries with one plain
     <p> each: hooks/geo.py reads them back for the FAQPage data. -->

<section class="hk-hero" aria-labelledby="hwpkit">
<div class="hk-hero__copy">
<h1 id="hwpkit"><span class="hk-hero__name">hwpkit<span class="hk-sr">: </span></span>Fill and stamp HWP/HWPX forms in server-side Python</h1>
<p class="hk-hero__sub">hwpkit powers HWP manuscript uploads for four Korean academic societies. Read and edit HWP and HWPX with no Hancom Office, no Windows, and no COM automation.</p>
<p class="hk-hero__proof hk-mark">hwpkit reads binary HWP manuscripts for Refcheck and makes bills from South Korea’s National Assembly searchable in 2026BCMD.</p>
<div class="hk-cta">
<div class="hk-actions">
<a class="hk-btn hk-btn--primary" href="quickstart/">Open Quickstart <span class="hk-btn__arrow" aria-hidden="true">→</span></a>
<a class="hk-btn" href="https://github.com/psychofict/hwpkit">View on GitHub <span class="hk-btn__arrow" aria-hidden="true">→</span></a>
</div>
<div class="hk-install hk-install--hero" translate="no"><span class="hk-install__prompt" aria-hidden="true">$</span><code>pip install hwpkit[full]</code><button type="button" aria-live="polite" data-hk-copy="pip install hwpkit[full]">Copy</button></div>
</div>
</div>

<figure class="hk-sheet">
<div class="hk-sheet__frame">
<div class="hk-sheet__paper">
<img src="assets/images/home/form-1213754-filled-1200.webp" srcset="assets/images/home/form-1213754-filled-760.webp 760w, assets/images/home/form-1213754-filled-1200.webp 1200w" sizes="(min-width: 1220px) 600px, (min-width: 960px) 48vw, 92vw" width="1200" height="1696" fetchpriority="high" alt="The fire-service form 별지 제11호서식, 소방시설등의 자체점검 결과 이행완료 보고서, with its fields filled in and a red seal stamped beside the signature, rendered from the file hwpkit saved">
<img class="hk-unsigned" src="assets/images/home/form-1213754-line-unsigned.webp" width="490" height="97" alt="" aria-hidden="true" style="--x:50.14%;--y:66.64%;--w:40.82%">
<span class="hk-cover" data-line="4" style="--x:37.85%;--y:15.19%;--w:6.80%;--h:1.47%"></span>
<span class="hk-cover" data-line="5" style="--x:26.01%;--y:20.67%;--w:5.10%;--h:1.56%"></span>
<span class="hk-cover" data-line="5" style="--x:45.91%;--y:20.67%;--w:13.66%;--h:1.56%"></span>
<span class="hk-cover" data-line="6" style="--x:78.27%;--y:20.67%;--w:5.10%;--h:1.47%"></span>
<span class="hk-cover" data-line="7" style="--x:29.03%;--y:25.97%;--w:23.74%;--h:1.47%"></span>
<span class="hk-cover" data-line="8" style="--x:33.63%;--y:29.58%;--w:10.20%;--h:1.43%"></span>
<span class="hk-cover" data-line="9" style="--x:26.07%;--y:35.01%;--w:5.23%;--h:1.47%"></span>
<span class="hk-cover" data-line="9" style="--x:45.91%;--y:35.01%;--w:13.66%;--h:1.56%"></span>
<span class="hk-cover" data-line="10" style="--x:29.03%;--y:36.70%;--w:17.76%;--h:1.47%"></span>
<span class="hk-cover" data-line="11" style="--x:20.65%;--y:45.97%;--w:38.48%;--h:1.56%"></span>
<span class="hk-cover" data-line="12" style="--x:75.57%;--y:44.90%;--w:12.53%;--h:1.20%"></span>
<span class="hk-cover" data-line="12" style="--x:76.83%;--y:47.31%;--w:10.20%;--h:1.20%"></span>
<span class="hk-cover" data-line="13" style="--x:20.65%;--y:49.84%;--w:35.14%;--h:1.56%"></span>
<span class="hk-cover" data-line="14" style="--x:75.57%;--y:48.82%;--w:12.53%;--h:1.20%"></span>
<span class="hk-cover" data-line="14" style="--x:76.83%;--y:51.18%;--w:10.20%;--h:1.20%"></span>
<span class="hk-cover" data-line="17" style="--x:55.30%;--y:70.20%;--w:6.60%;--h:1.95%"></span>
<img class="hk-seal" data-line="18" src="assets/images/home/seal-hong-gildong.webp" width="160" height="160" alt="" aria-hidden="true" style="--x:83.26%;--y:67.23%;--w:7.14%">
</div>
</div>
<figcaption class="hk-mark">hwpkit <a href="quickstart/">filled and stamped</a> 별지 제11호서식, a public Korean fire-service form under the Enforcement Rule of the Act on Installation and Management of Fire-Fighting Systems. The image was rendered from the saved file.</figcaption>
</figure>

<div class="hk-code" translate="no" role="group" aria-label="The script that filled the form">
<div class="hk-code__bar"><p class="hk-code__status" aria-live="polite" data-idle="Running fill_form.py" data-done="Saved 이행완료보고서.hwpx">Saved 이행완료보고서.hwpx</p><button class="hk-code__run" type="button">Run again</button></div>
<div class="hk-code__window"><div class="hk-code__view"><div class="hk-code__lines">
<span class="hk-line"><span class="k">from</span> hwpkit <span class="k">import</span> open_document</span>
<span class="hk-line"> </span>
<span class="hk-line">doc = open_document(<span class="s">"별지_제11호서식.hwpx"</span>)</span>
<span class="hk-line">doc.replace_text(8,  <span class="s">"대상물 명칭(상호)    새봄빌딩"</span>)</span>
<span class="hk-line">doc.replace_text(11, <span class="s">"(성명: 홍길동        전화번호: 010-1234-5678)"</span>)</span>
<span class="hk-line">doc.replace_text(13, <span class="s">"성명: 김영희"</span>)</span>
<span class="hk-line">doc.replace_text(15, <span class="s">"소재지    강원특별자치도 횡성군 횡성읍"</span>)</span>
<span class="hk-line">doc.replace_text(18, <span class="s">"업체명(상호)    새봄소방설비"</span>)</span>
<span class="hk-line">doc.replace_text(21, <span class="s">"(성명: 김철수        전화번호: 010-3456-7890)"</span>)</span>
<span class="hk-line">doc.replace_text(22, <span class="s">"소재지    강원특별자치도 원주시"</span>)</span>
<span class="hk-line">doc.replace_text(28, <span class="s">"소화펌프 압력스위치 교체, 동력제어반 결선 정비"</span>)</span>
<span class="hk-line">doc.replace_text(29, <span class="s">"2026. 12. 1. ∼ 2026. 12. 5."</span>)</span>
<span class="hk-line">doc.replace_text(30, <span class="s">"화재 수신기 회로 점검, 경종 연동 불량 수리"</span>)</span>
<span class="hk-line">doc.replace_text(31, <span class="s">"2026. 12. 8. ∼ 2026. 12. 9."</span>)</span>
<span class="hk-line">doc.replace_text(32, <span class="s">" "</span>)</span>
<span class="hk-line">doc.replace_text(34, <span class="s">" "</span>)</span>
<span class="hk-line">doc.swap_in_para_text(41, <span class="s">"관계인:         "</span>, <span class="s">"관계인:  홍길동    "</span>)</span>
<span class="hk-line">doc.place_image(41, <span class="s">"도장.png"</span>, width_mm=15)</span>
<span class="hk-line">doc.save(<span class="s">"이행완료보고서.hwpx"</span>)</span>
</div></div></div>
</div>
</section>

<section class="hk-section hk-section--stats hk-reveal" aria-label="Usage">
<dl class="hk-stats">
<div><dt>All-time PyPI downloads</dt><dd>60,312</dd><p class="hk-mark">Source: pepy.tech, through 21 December 2026, including automated CI downloads.</p></div>
<div><dt>Downloads from South Korea</dt><dd>75%</dd><p class="hk-mark">Source: ClickPy (ClickHouse’s public PyPI dataset), downloads made with pip and uv from 23 June to 20 December 2026.</p></div>
<div><dt>Consecutive South Korean download days</dt><dd>181</dd><p class="hk-mark">Source: ClickPy (ClickHouse’s public PyPI dataset), daily downloads made with pip and uv from 23 June to 20 December 2026.</p></div>
</dl>
</section>

<section class="hk-section hk-reveal" aria-labelledby="two-matches">
<h2 id="two-matches">Two matches in the HWP original</h2>
<p class="hk-lead">A literal search for 제16조의2 in <a href="https://opinion.lawmaking.go.kr/gcom/nsmLmSts/out/2214887/detailRP">bill 2214887</a> finds 2 matches in the extracted HWP text and 0 in raw pypdf output for the PDF copy. A page break and a line break split the PDF mentions; cleanup restores both matches.</p>
<div class="hk-proof" translate="no">
<div class="hk-out">
<p class="hk-out__tool">bill 2214887 .hwp · extracted text</p>
<p class="hk-out__count"><b>2</b><span>matches for 제16조의2</span></p>
<pre class="hk-out__text">② 제1항제2호의 투자중개업자의 그 인가업무에 대해서는 <mark>제16조의2</mark>, 제40조, 제51조부터 제53조까지 및 제72조를 적용하지 아니한다.</pre>
</div>
<div class="hk-out hk-out--pdf">
<p class="hk-out__tool">bill 2214887 .pdf · pypdf 7.4.2</p>
<p class="hk-out__count"><b>0</b><span>matches for 제16조의2</span></p>
<pre class="hk-out__text">의 그 인가업무에 대해서는 <span class="hk-out__split">제<span class="hk-break" title="line break">↵</span>16조의2</span>, 제40조, 제51조부터</pre>
<pre class="hk-out__text">그 인가업무에 대해서는 <span class="hk-out__split">제16조의<span class="hk-break" title="line break">↵</span>- 6 -<span class="hk-break" title="line break">↵</span>2</span>, 제40조, 제51조부터 제53조까지</pre>
</div>
</div>
<p class="hk-note">Across ten bills (899 PDF pages), the extractor recovered every title and bill number and matched the cleaned PDFs’ per-bill article-number counts: 3,202 occurrences.</p>
</section>

<section class="hk-section hk-reveal" aria-labelledby="one-api">
<div class="hk-api">
<div class="hk-api__copy">
<h2 id="one-api">One API: .hwp and .hwpx</h2>
<p class="hk-lead"><a href="api/#hwpkit.hwp.open_document"><code>open_document()</code></a> returns an <a href="api/#hwpkit.hwp.HwpFile"><code>HwpFile</code></a> or <a href="api/#hwpkit.hwpx.HwpxFile"><code>HwpxFile</code></a> with identical methods, so code never branches on format. Use Python 3.9–3.15 on Linux, macOS, Windows, or in containers.</p>
</div>
<div class="hk-api__code" translate="no" markdown>

```python
from hwpkit import (
    extract_text_from_file,
    open_document,
)

# One line per paragraph, cells included
text = extract_text_from_file("bill.hwp")

# .hwp or .hwpx: the same methods
doc = open_document("form.hwp")
print(doc.describe())  # field indices
doc.inject_text(24, "홍길동")
doc.save("filled.hwp")
```

</div>
</div>
<ul class="hk-cells">
<li><h3>Text for RAG and LLMs</h3><p>Extraction strips inline controls and returns one line per paragraph, including table-cell text. The MIT-licensed pure Python base needs only olefile.</p></li>
<li><h3>Save forms that reopen</h3><p>Edited .hwp files open in Hancom Office: resized streams trigger directory-preserving container rewrites. Two other HWP readers, kordoc and rhwp, read them in full.</p></li>
<li><h3>Seals and signatures</h3><p><code>place_image</code> puts a seal (도장, 직인) or signature image into a form cell in either format, sized in millimetres.</p></li>
</ul>
</section>

<section class="hk-section hk-reveal" aria-labelledby="who-uses-this">
<h2 id="who-uses-this">Who uses this</h2>
<ol class="hk-register">
<li><h3>Refcheck</h3><p>Refcheck extracts HWP manuscript text to check references for four Korean academic societies: 한국도서관·정보학회, 한국문헌정보학회, 한국비블리아학회 and 한국정보관리학회.</p><a class="hk-src" href="https://github.com/parkjuhyun-jnu/refcheck/commit/5cad3a95d01dfb548a79eedec44973a892641bfc">Upload support commit ↗</a></li>
<li><h3>2026BCMD</h3><p>Reads ten National Assembly HWP originals for keyword and semantic search over Korean legal and financial documents.</p><a class="hk-src" href="https://github.com/fistline/2026BCMD/blob/bdbd85a5d18c079bd6ecf67e8a4cef24f9fee93c/data-platform/pipeline/extract.py#L174-L193">Reader code ↗</a></li>
<li><h3>Local-RAG</h3><p>Local-RAG uses the extractor to load both formats for local retrieval.</p><a class="hk-src" href="https://github.com/konor123/Local-RAG/blob/bb5e8c1f92321833fbc169baef69c21ce3c87fce/ingest.py#L383-L401">Ingestion code ↗</a></li>
<li><h3>Document_Analyser</h3><p>Fills Korean research-note templates and saves them as editable HWP files.</p><a class="hk-src" href="https://github.com/eunbijoel/Document_Analyser/blob/48c47e3f173300a56e26787ec594e1bce4e5ebae/services/text_hwpx_builder.py#L266-L353">Template builder ↗</a></li>
<li><h3>ADHD</h3><p>ADHD supervises coding agents locally. It edits binary HWP files and reopens each saved file to verify the change.</p><a class="hk-src" href="https://github.com/jsk1004ha/ADHD/blob/1ef9fcecf1c4221fd83715db912d81daa7ff4bd4/adhd/documents.py#L319-L353">Document adapter ↗</a></li>
</ol>
</section>

<section class="hk-section hk-faq hk-reveal" aria-labelledby="frequently-asked-questions">
<h2 id="frequently-asked-questions">Frequently asked questions</h2>

<details class="faq-item question">
<summary>Who uses the library?</summary>
<p>Refcheck extracts HWP manuscript text to check references for four Korean academic societies: 한국도서관·정보학회, 한국문헌정보학회, 한국비블리아학회 and 한국정보관리학회.</p>
</details>

<details class="faq-item question">
<summary>Can I use the same Python API for HWP and HWPX?</summary>
<p>open_document() returns an HwpFile or HwpxFile with identical methods, so code never branches on format.</p>
</details>

<details class="faq-item question">
<summary>What does the extractor return for RAG?</summary>
<p>Extraction strips inline controls and returns one line per paragraph, including table-cell text. Local-RAG uses the extractor to load both formats for local retrieval.</p>
</details>

<details class="faq-item question">
<summary>What keeps an edited binary HWP file readable?</summary>
<p>Edited .hwp files open in Hancom Office: resized streams trigger directory-preserving container rewrites. Two other HWP readers, kordoc and rhwp, read them in full.</p>
</details>

<details class="faq-item question">
<summary>Can I add a seal or signature image to a form?</summary>
<p>place_image puts a seal (도장, 직인) or signature image into a form cell in either format, sized in millimetres.</p>
</details>

<details class="faq-item question">
<summary>What does the base install require?</summary>
<p>The MIT-licensed pure Python base needs only olefile.</p>
</details>

<details class="faq-item question">
<summary>Which Python versions and platforms are supported?</summary>
<p>Use Python 3.9–3.15 on Linux, macOS, Windows, or in containers.</p>
</details>

<details class="faq-item question">
<summary>Do I need to convert an HWP file to PDF before extracting text?</summary>
<p>No PDF conversion is needed.</p>
</details>

</section>

<section class="hk-section hk-close hk-reveal" aria-labelledby="start">
<div class="hk-close__copy">
<h2 id="start">Start with one Korean document</h2>
<p class="hk-lead">No PDF conversion is needed. <a href="quickstart/">Open the quickstart</a> to extract text in one call or fill and stamp a form.</p>
</div>
<ul class="hk-next">
<li><a href="quickstart/"><b>Quickstart</b><span>Extract text in one call or fill and stamp a form</span></a></li>
<li><a href="comparison/"><b>Compared with alternatives</b><span>How it compares to pyhwp, pyhwpx and olefile</span></a></li>
<li><a href="api/"><b>API reference</b><span>Every public function and class</span></a></li>
<li><a href="https://pypi.org/project/hwpkit/"><b>PyPI</b><span>Release history and install files</span></a></li>
<li><a href="OBJECT_MODEL/"><b>Internals</b><span>How both formats map onto one model</span></a></li>
</ul>
</section>
