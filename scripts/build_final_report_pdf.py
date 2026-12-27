"""Birleştirilmiş Final Teknik Raporu (12–18 sayfa) görsel hazırlayıcı ve PDF derleyici.

Saf Python standart kütüphanesi + Pillow + yerel Microsoft Edge (headless --print-to-pdf)
kullanarak `docs/Birlestirilmis_Final_Teknik_Raporu.md` belgesini depo kökündeki
`Birlestirilmis_Final_Teknik_Raporu.pdf` dosyasına yayın kalitesinde derler.
"""

from __future__ import annotations

import argparse
import base64
import html
import mimetypes
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = PROJECT_ROOT / "docs"
MD_SOURCE = DOCS_DIR / "Birlestirilmis_Final_Teknik_Raporu.md"
PDF_TARGET = PROJECT_ROOT / "Birlestirilmis_Final_Teknik_Raporu.pdf"
FINAL_FIG_DIR = DOCS_DIR / "gorseller_final"

EDGE_CANDIDATES = [
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
]


def prepare_final_figures(force: bool = False) -> list[Path]:
    """outputs/ içindeki 8 temel kanıt görselini hafifletilmiş biçimde docs/gorseller_final/ altına kopyalar."""
    FINAL_FIG_DIR.mkdir(parents=True, exist_ok=True)
    specs: list[tuple[Path, Path, int | None, bool]] = [
        (
            PROJECT_ROOT / "outputs/week5_mvp/mvp_green_theorem_verification.png",
            FINAL_FIG_DIR / "1_mvp_green_dogrulama.png",
            None,
            False,
        ),
        (
            PROJECT_ROOT / "outputs/week8_ablation_gui/week8_ablation_study_chart.png",
            FINAL_FIG_DIR / "2_tablo62_ablasyon_grafik.png",
            None,
            False,
        ),
        (
            PROJECT_ROOT / "outputs/week8_ablation_gui/week8_error_taxonomy_root_causes.png",
            FINAL_FIG_DIR / "3_tip1_4_hata_taksonomisi.jpg",
            1300,
            True,
        ),
        (
            PROJECT_ROOT / "outputs/week9_gui_acceptance/week9_pc_gui_v2_dressed_dashboard.png",
            FINAL_FIG_DIR / "4_pc_gui_v2_arayuz.png",
            None,
            False,
        ),
        (
            PROJECT_ROOT / "outputs/week9_gui_acceptance/week9_acceptance_and_latency_summary.png",
            FINAL_FIG_DIR / "5_f01_q02_kabul_ve_gecikme.png",
            None,
            False,
        ),
        (
            PROJECT_ROOT / "outputs/external_validation/external_quinoa_drought_visual_proof.png",
            FINAL_FIG_DIR / "6_harici_npec_kinoa_kanit.jpg",
            1400,
            True,
        ),
        (
            PROJECT_ROOT / "outputs/external_validation/external_fittonia_recovery_proof.png",
            FINAL_FIG_DIR / "7_harici_fittonia_canlanma_kanit.png",
            None,
            False,
        ),
        (
            PROJECT_ROOT / "outputs/week6_r03_drought/week6_drought_leadtime_and_sideview.png",
            FINAL_FIG_DIR / "8_komatsuna_f04_erken_tespit.png",
            None,
            False,
        ),
    ]

    produced: list[Path] = []
    for src, dst, max_w, as_jpeg in specs:
        if dst.exists() and not force:
            produced.append(dst)
            continue
        if not src.exists():
            raise FileNotFoundError(f"Kaynak görsel bulunamadı: {src}")
        if as_jpeg:
            with Image.open(src) as im:
                rgb = im.convert("RGB")
                if max_w is not None and rgb.width > max_w:
                    new_h = int(round(rgb.height * (max_w / float(rgb.width))))
                    rgb = rgb.resize((max_w, new_h), Image.Resampling.LANCZOS)
                rgb.save(dst, format="JPEG", quality=88, optimize=True)
        else:
            shutil.copy2(src, dst)
        produced.append(dst)
    return produced


def _render_inline(text: str) -> str:
    """Satır içi Markdown biçimlendirmelerini (kod, kalın, italik) güvenli HTML'e çevirir."""
    code_tokens: list[str] = []

    def _stash_code(m: re.Match[str]) -> str:
        idx = len(code_tokens)
        code_tokens.append(f"<code>{html.escape(m.group(1))}</code>")
        return f"\x00CODE{idx}\x00"

    s = re.sub(r"`([^`]+)`", _stash_code, text)
    s = html.escape(s)
    # Kalın+italik (**...*...***) ve iç içe italik (**... *...* ...**) destekle
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<!\*)\*([^*]+?)\*(?!\*)", r"<em>\1</em>", s)

    for idx, tok in enumerate(code_tokens):
        s = s.replace(f"\x00CODE{idx}\x00", tok)
    return s


def _encode_image_data_uri(img_path: Path) -> str:
    mime, _ = mimetypes.guess_type(str(img_path))
    if not mime:
        mime = "image/jpeg" if img_path.suffix.lower() in {".jpg", ".jpeg"} else "image/png"
    b64 = base64.b64encode(img_path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _split_table_row(line: str) -> list[str]:
    stripped = line.strip().replace(r"\|", "\x00PIPE\x00")
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    return [c.replace("\x00PIPE\x00", "|").strip() for c in stripped.split("|")]


def markdown_to_html_body(md_text: str, base_dir: Path) -> tuple[str, str, str]:
    """Markdown metnini başlık, altbaşlık ve HTML gövdesine dönüştürür."""
    lines = md_text.splitlines()
    title = "Birleştirilmiş Final Teknik Raporu"
    subtitle = "Bilgisayar Mühendisliği Bitirme Projesi"
    out: list[str] = []
    i = 0
    n = len(lines)

    # İlk H1 başlığı ve hemen altındaki kalın alt başlığı kapak bloğuna al
    if i < n and lines[i].startswith("# "):
        title = lines[i][2:].strip()
        i += 1
        while i < n and not lines[i].strip():
            i += 1
        if i < n and lines[i].startswith("**") and lines[i].endswith("**"):
            subtitle = lines[i].strip("* ").strip()
            i += 1

    while i < n:
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        if stripped == "---":
            out.append("<hr/>")
            i += 1
            continue

        # Kod bloğu
        if stripped.startswith("```"):
            code_lines: list[str] = []
            i += 1
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1
            out.append(f"<pre><code>{html.escape(chr(10).join(code_lines))}</code></pre>")
            continue

        # Başlıklar
        m_head = re.match(r"^(#{2,4})\s+(.*)$", stripped)
        if m_head:
            level = len(m_head.group(1))
            text = m_head.group(2).strip()
            cls = "section-h2" if level == 2 else ""
            out.append(f'<h{level} class="{cls}">{_render_inline(text)}</h{level}>')
            i += 1
            continue

        # Yan yana ikili şekil satırı (<!-- fig-row-2 -->)
        if stripped == "<!-- fig-row-2 -->":
            j = i + 1
            pair_figs: list[tuple[str, str]] = []
            while j < n and len(pair_figs) < 2:
                s_j = lines[j].strip()
                if not s_j:
                    j += 1
                    continue
                m_p = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)$", s_j)
                if not m_p:
                    break
                pair_figs.append((m_p.group(1).strip(), m_p.group(2).strip()))
                j += 1
            if len(pair_figs) == 2:
                fig_html_parts: list[str] = ['<div class="fig-row-2">']
                for alt_text, rel_path in pair_figs:
                    img_path = (base_dir / rel_path).resolve()
                    if not img_path.exists():
                        raise FileNotFoundError(f"Markdown görseli bulunamadı: {img_path}")
                    data_uri = _encode_image_data_uri(img_path)
                    fig_html_parts.append(
                        f'<figure class="figure-pair">'
                        f'<img src="{data_uri}" alt="{html.escape(alt_text)}"/>'
                        f"<figcaption>{_render_inline(alt_text)}</figcaption>"
                        f"</figure>"
                    )
                fig_html_parts.append("</div>")
                out.append("".join(fig_html_parts))
                i = j
                continue
            i += 1
            continue

        # Diğer tek satırlık HTML yorumlarını atla
        if re.match(r"^<!--.*-->$", stripped):
            i += 1
            continue

        # Görsel satırı ![alt](path)
        m_img = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)$", stripped)
        if m_img:
            alt_text = m_img.group(1).strip()
            rel_path = m_img.group(2).strip()
            img_path = (base_dir / rel_path).resolve()
            if not img_path.exists():
                raise FileNotFoundError(f"Markdown görseli bulunamadı: {img_path}")
            data_uri = _encode_image_data_uri(img_path)
            is_tall = "tip1_4" in img_path.name.lower() or "kinoa" in img_path.name.lower()
            fig_cls = "figure-tall" if is_tall else "figure-std"
            out.append(
                f'<figure class="{fig_cls}">'
                f'<img src="{data_uri}" alt="{html.escape(alt_text)}"/>'
                f"<figcaption>{_render_inline(alt_text)}</figcaption>"
                f"</figure>"
            )
            i += 1
            continue

        # Alıntı / Callout bloğu (>)
        if stripped.startswith(">"):
            bq_lines: list[str] = []
            while i < n and lines[i].strip().startswith(">"):
                bq_lines.append(lines[i].strip()[1:].lstrip())
                i += 1
            bq_html = "<br/>".join(_render_inline(x) for x in bq_lines if x)
            out.append(f'<div class="callout">{bq_html}</div>')
            continue

        # Markdown Tablosu
        if stripped.startswith("|") and i + 1 < n and re.match(r"^\|[\s:\-|]+\|$", lines[i + 1].strip()):
            headers = _split_table_row(lines[i])
            i += 2
            rows: list[list[str]] = []
            while i < n and lines[i].strip().startswith("|"):
                rows.append(_split_table_row(lines[i]))
                i += 1
            ncols = len(headers)
            if ncols >= 10:
                tbl_cls = "tbl-ultra-wide"
            elif ncols >= 7:
                tbl_cls = "tbl-wide"
            elif ncols == 2 and headers[0] == "Proje Künyesi":
                tbl_cls = "tbl-meta"
            else:
                tbl_cls = "tbl-std"
            parts = [f'<table class="{tbl_cls}"><thead><tr>']
            for h in headers:
                parts.append(f"<th>{_render_inline(h)}</th>")
            parts.append("</tr></thead><tbody>")
            for row in rows:
                parts.append("<tr>")
                for col_idx in range(ncols):
                    cell = row[col_idx] if col_idx < len(row) else ""
                    parts.append(f"<td>{_render_inline(cell)}</td>")
                parts.append("</tr>")
            parts.append("</tbody></table>")
            out.append("".join(parts))
            continue

        # Sırasız liste (- ...), 2+ boşluk girintili alt listeleri destekler
        if re.match(r"^[-*]\s+", stripped):
            base_indent = len(lines[i]) - len(lines[i].lstrip(" "))
            items_html: list[str] = []
            while i < n and re.match(r"^\s*[-*]\s+", lines[i]):
                indent = len(lines[i]) - len(lines[i].lstrip(" "))
                item_txt = re.sub(r"^\s*[-*]\s+", "", lines[i]).strip()
                if indent >= base_indent + 2 and items_html:
                    sub_items: list[str] = []
                    while (
                        i < n
                        and re.match(r"^\s*[-*]\s+", lines[i])
                        and (len(lines[i]) - len(lines[i].lstrip(" "))) >= base_indent + 2
                    ):
                        sub_txt = re.sub(r"^\s*[-*]\s+", "", lines[i]).strip()
                        sub_items.append(f"<li>{_render_inline(sub_txt)}</li>")
                        i += 1
                    items_html[-1] = items_html[-1][:-5] + "<ul>" + "".join(sub_items) + "</ul></li>"
                    continue
                items_html.append(f"<li>{_render_inline(item_txt)}</li>")
                i += 1
            out.append("<ul>" + "".join(items_html) + "</ul>")
            continue

        # Sıralı liste (1. ...) — girintili devam satırlarını aynı madde içinde tutar
        m_ol_start = re.match(r"^(\d+)\.\s+", stripped)
        if m_ol_start:
            start_num = int(m_ol_start.group(1))
            items = []
            while i < n and re.match(r"^\s*\d+\.\s+", lines[i]):
                item_lines = [re.sub(r"^\s*\d+\.\s+", "", lines[i]).strip()]
                i += 1
                while i < n and lines[i].startswith("   ") and lines[i].strip():
                    if re.match(r"^\s*[-*]\s+", lines[i]) or re.match(r"^\s*\d+\.\s+", lines[i]):
                        break
                    item_lines.append(lines[i].strip())
                    i += 1
                items.append("<li>" + "<br/>".join(_render_inline(x) for x in item_lines) + "</li>")
            ol_tag = f'<ol start="{start_num}">' if start_num > 1 else "<ol>"
            out.append(ol_tag + "".join(items) + "</ol>")
            continue

        # Paragraf
        para_lines: list[str] = [stripped]
        i += 1
        while i < n:
            nxt = lines[i].strip()
            if (
                not nxt
                or nxt == "---"
                or nxt.startswith("#")
                or nxt.startswith("|")
                or nxt.startswith(">")
                or nxt.startswith("```")
                or nxt.startswith("![")
                or nxt.startswith("<!--")
                or re.match(r"^[-*]\s+", nxt)
                or re.match(r"^\d+\.\s+", nxt)
            ):
                break
            para_lines.append(nxt)
            i += 1
        out.append(f"<p>{_render_inline(' '.join(para_lines))}</p>")

    return title, subtitle, "\n".join(out)


def build_full_html(title: str, subtitle: str, body_html: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="utf-8"/>
<title>{html.escape(title)}</title>
<style>
@page {{
  size: A4 portrait;
  margin: 12.5mm 12mm 14mm 12mm;
  @top-left {{
    content: "Bilgisayar Mühendisliği Bitirme Projesi — Birleştirilmiş Final Teknik Raporu";
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 7.4pt;
    color: #5b6b7c;
  }}
  @bottom-left {{
    content: "Ahmed Taha Özpınar · Ahmet Eren Aktaş · Sinan Kabak";
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 7.4pt;
    color: #5b6b7c;
  }}
  @bottom-right {{
    content: "Sayfa " counter(page) " / " counter(pages);
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 7.4pt;
    color: #5b6b7c;
  }}
}}
@page :first {{
  @top-left {{ content: none; }}
}}
* {{ box-sizing: border-box; }}
body {{
  font-family: "Segoe UI", "Calibri", Arial, sans-serif;
  font-size: 9.05pt;
  line-height: 1.41;
  color: #1c242b;
  margin: 0;
  padding: 0;
}}
.cover-header {{
  border-bottom: 2.5px solid #1b6b4a;
  padding-bottom: 8px;
  margin-bottom: 10px;
}}
.cover-kicker {{
  font-size: 8.2pt;
  font-weight: 700;
  letter-spacing: 0.9px;
  text-transform: uppercase;
  color: #1b6b4a;
  margin-bottom: 3px;
}}
.cover-title {{
  font-size: 16.5pt;
  font-weight: 800;
  line-height: 1.18;
  color: #122033;
  margin: 0 0 5px 0;
}}
.cover-sub {{
  font-size: 9.3pt;
  color: #4a5968;
  font-weight: 600;
}}
h2 {{
  font-size: 11.8pt;
  font-weight: 700;
  color: #122033;
  border-bottom: 1.5px solid #1b6b4a;
  padding-bottom: 2.5px;
  margin: 13px 0 6px 0;
  break-after: avoid;
  page-break-after: avoid;
}}
h3 {{
  font-size: 10.1pt;
  font-weight: 700;
  color: #1b6b4a;
  margin: 9px 0 4px 0;
  break-after: avoid;
  page-break-after: avoid;
}}
h4 {{
  font-size: 9.2pt;
  font-weight: 700;
  color: #263849;
  margin: 7px 0 3px 0;
  break-after: avoid;
  page-break-after: avoid;
}}
p {{
  margin: 0 0 5.5px 0;
  text-align: justify;
}}
ul, ol {{
  margin: 3px 0 6.5px 0;
  padding-left: 18px;
}}
ul ul {{
  margin: 2px 0 3px 0;
  padding-left: 16px;
}}
li {{
  margin-bottom: 2.6px;
}}
hr {{
  border: none;
  border-top: 1px solid #d5dee5;
  margin: 9px 0;
}}
code {{
  font-family: "Consolas", "Cascadia Mono", monospace;
  font-size: 8.0pt;
  background: #eff4f7;
  color: #122033;
  padding: 0.8px 3px;
  border-radius: 3px;
}}
pre {{
  background: #f4f7f9;
  border: 1px solid #d4dfe8;
  border-left: 3.5px solid #122033;
  border-radius: 4px;
  padding: 6.5px 9px;
  margin: 6px 0 8px 0;
  overflow-x: hidden;
  white-space: pre-wrap;
  break-inside: avoid;
}}
pre code {{
  background: transparent;
  padding: 0;
  font-size: 7.7pt;
  line-height: 1.34;
}}
.callout {{
  background: #f1f8f4;
  border: 1px solid #c4e1d2;
  border-left: 4px solid #1b6b4a;
  border-radius: 4px;
  padding: 6.5px 10px;
  margin: 7px 0 8px 0;
  font-size: 8.75pt;
  break-inside: avoid;
}}
table {{
  width: 100%;
  border-collapse: collapse;
  margin: 5px 0 9px 0;
  font-size: 8.0pt;
  line-height: 1.30;
}}
table.tbl-meta {{
  font-size: 8.3pt;
  margin-top: 2px;
  margin-bottom: 9px;
}}
table.tbl-wide {{
  font-size: 7.3pt;
  line-height: 1.25;
}}
table.tbl-ultra-wide {{
  font-size: 6.45pt;
  line-height: 1.22;
  table-layout: auto;
}}
thead {{
  display: table-header-group;
}}
tr {{
  break-inside: avoid;
  page-break-inside: avoid;
}}
th {{
  background: #122033;
  color: #ffffff;
  font-weight: 600;
  text-align: left;
  padding: 4px 5px;
  border: 1px solid #122033;
}}
th code {{
  background: rgba(255, 255, 255, 0.16);
  color: #ffffff;
}}
td {{
  padding: 3.8px 5px;
  border: 1px solid #d5dfe6;
  vertical-align: top;
}}
table.tbl-ultra-wide th, table.tbl-ultra-wide td {{
  padding: 3px 2.8px;
}}
table.tbl-ultra-wide td code {{
  font-size: 6.2pt;
  padding: 0.5px 2px;
  white-space: nowrap;
}}
tbody tr:nth-child(even) td {{
  background: #f7fafb;
}}
figure {{
  margin: 7px 0 9px 0;
  padding: 5px;
  border: 1px solid #d9e3ea;
  border-radius: 4px;
  background: #ffffff;
  text-align: center;
  break-inside: avoid;
  page-break-inside: avoid;
}}
figure.figure-std img {{
  max-width: 100%;
  max-height: 80mm;
  width: auto;
  height: auto;
  display: block;
  margin: 0 auto;
}}
figure.figure-tall img {{
  max-width: 100%;
  max-height: 118mm;
  width: auto;
  height: auto;
  display: block;
  margin: 0 auto;
}}
.fig-row-2 {{
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
  margin: 7px 0 10px 0;
  break-inside: avoid;
  page-break-inside: avoid;
}}
.fig-row-2 figure {{
  margin: 0;
  padding: 5px;
}}
.fig-row-2 img {{
  max-width: 100%;
  max-height: 64mm;
  width: auto;
  height: auto;
  display: block;
  margin: 0 auto;
}}
figcaption {{
  margin-top: 4px;
  font-size: 7.9pt;
  color: #465564;
  font-style: italic;
}}
</style>
</head>
<body>
  <div class="cover-header">
    <div class="cover-kicker">Bilgisayar Mühendisliği Bitirme Projesi</div>
    <h1 class="cover-title">{html.escape(title)}</h1>
    <div class="cover-sub">{html.escape(subtitle)}</div>
  </div>
  {body_html}
</body>
</html>
"""


def find_browser_binary() -> Path:
    for cand in EDGE_CANDIDATES:
        if cand.exists():
            return cand
    raise FileNotFoundError("Headless PDF üretimi için Microsoft Edge veya Chrome bulunamadı.")


def count_pdf_pages(pdf_path: Path) -> int:
    data = pdf_path.read_bytes()
    return len(re.findall(rb"/Type\s*/Page\b(?!s)", data))


def build_pdf(refresh_images: bool = False) -> tuple[Path, int]:
    prepare_final_figures(force=refresh_images)
    md_text = MD_SOURCE.read_text(encoding="utf-8")
    title, subtitle, body_html = markdown_to_html_body(md_text, DOCS_DIR)
    full_html = build_full_html(title, subtitle, body_html)

    browser = find_browser_binary()
    tmp_dir = Path(tempfile.mkdtemp(prefix="final_pdf_"))
    try:
        html_file = tmp_dir / "report.html"
        pdf_file = tmp_dir / "report.pdf"
        profile_dir = tmp_dir / "edge_profile"
        html_file.write_text(full_html, encoding="utf-8")

        cmd = [
            str(browser),
            "--headless",
            "--disable-gpu",
            "--no-pdf-header-footer",
            f"--user-data-dir={profile_dir}",
            f"--print-to-pdf={pdf_file}",
            html_file.as_uri(),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
        if res.returncode != 0 or not pdf_file.exists() or pdf_file.stat().st_size < 10_000:
            raise RuntimeError(
                f"Edge headless PDF üretimi başarısız (code={res.returncode}):\n"
                f"STDOUT: {res.stdout}\nSTDERR: {res.stderr}"
            )
        shutil.copy2(pdf_file, PDF_TARGET)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    pages = count_pdf_pages(PDF_TARGET)
    return PDF_TARGET, pages


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Birleştirilmiş Final Teknik Raporunu PDF olarak derler.")
    parser.add_argument("--refresh-images", action="store_true", help="docs/gorseller_final/ görsellerini yeniden üretir.")
    args = parser.parse_args()

    pdf_path, pages = build_pdf(refresh_images=args.refresh_images)
    size_kb = pdf_path.stat().st_size / 1024.0
    print(f"PDF başarıyla oluşturuldu: {pdf_path}")
    print(f"Sayfa sayısı: {pages} (Hedef: 12–18 sayfa) | Boyut: {size_kb:.1f} KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
